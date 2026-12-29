"""Find LinkedIn URLs on agency websites with Scrapfly. Never fetches linkedin.com.

Usage:
  python -I find_linkedin_links.py <in.csv|in.xlsx> <out.csv> [--max-pages N] [--render-js] [--unblocker]

Input: rows in the target-agencies format (a results CSV, or the 'Target Agencies'
sheet of the workbook). For each row whose "LinkedIn profile" or "Agency LinkedIn"
is "Not found" or empty and that has a Website, the script scrapes the agency's home
page plus its about/team pages (up to --max-pages in total, default 4) and collects
every linkedin.com/in/ and linkedin.com/company/ link on them.

A cell is filled only when exactly one link matches:
  - person: the profile slug contains the first and last name, or (if no slug matches)
    the full name appears right next to the link on the page
  - agency: the only company link on the home page, or the only one whose slug
    matches the agency name or domain
Existing values are never overwritten. Each filled row gets a note in Source.

Output: every input row, filled where possible, written to <out.csv>. Pass it to
save_to_excel.py, which updates matching rows (Full name + Agency) in place.

Options:
  --max-pages N   pages per site, home page included (default 4)
  --render-js     render every page in a browser (+credits); otherwise only pages
                  with almost no links are re-fetched with rendering
  --unblocker     use the anti-bot bypass with residential proxies (+credits); use
                  it for sites the report lists as blocked
"""
import argparse, csv, html, logging, os, re, sys, unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse, unquote

from scrapfly import ScrapflyClient, ScrapeConfig
from scrapfly.errors import ScrapflyError

NOT_FOUND = {"", "not found", "not confirmed", "none", "n/a"}
PAGE_WORDS = ("about", "team", "leadership", "founder", "who-we-are", "people",
              "our-story", "meet", "management", "company")
FALLBACK_PATHS = ("/about", "/about-us", "/team", "/our-team")
SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|svg|webp|zip|mp4|css|js)$", re.I)
LI_RE = re.compile(r"https?:(?:\\?/){2}(?:[a-z]{2,3}\.)?linkedin\.com(?:\\?/)(in|company)(?:\\?/)([^/?#\"'\s<>\\&]+)", re.I)
HREF_RE = re.compile(r"""href\s*=\s*["']([^"'#]+)""", re.I)
TITLES = {"dr", "mr", "mrs", "ms", "jr", "sr", "phd", "mba"}


def fold(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def toks(s):
    return re.findall(r"[a-z0-9]+", fold(s))


def is_missing(v):
    return (v or "").strip().lower() in NOT_FOUND


def site_url(cell):
    m = re.search(r"https?://[^\s;,)]+", cell or "")
    if m:
        return m.group(0)
    m = re.search(r"\b[a-z0-9-]+(\.[a-z0-9-]+)+\b", (cell or "").lower())
    return "https://" + m.group(0) if m else None


def host(u):
    h = urlparse(u).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def strip_tags(s):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def fetch(url, render, unblocker):
    cfg = dict(url=url, render_js=render, raise_on_upstream_error=False)
    if unblocker:
        cfg.update(unblocker=True, proxy_pool="public_residential_pool")
    try:
        r = ScrapflyClient(key=os.environ["SCRAPFLY_API_KEY"]).scrape(ScrapeConfig(**cfg))
    except ScrapflyError as e:
        return None, str(e).splitlines()[0][:120]
    status = r.scrape_result.get("status_code") or 0
    if status >= 400:
        return None, f"HTTP {status}"
    return r.content or "", None


def links_on(page_url, body):
    """Return [(kind, url, slug, nearby_text)] for every LinkedIn link in the HTML."""
    out = []
    for m in LI_RE.finditer(body):
        kind, slug = m.group(1).lower(), m.group(2)
        if fold(unquote(slug)) in {"", "linkedin", "company", "in"}:
            continue
        url = f"https://www.linkedin.com/{kind}/{slug}/"
        near = strip_tags(body[max(0, m.start() - 1500): m.end() + 300])
        out.append((kind, url, unquote(slug), page_url, near))
    return out


def crawl(site, max_pages, render, unblocker):
    """Scrape the home page and its about/team pages. Returns (links, pages, problems)."""
    pages, problems, found = [], [], []
    body, err = fetch(site, render, unblocker)
    if err is None and not render and body.lower().count("<a ") < 5:
        body2, err2 = fetch(site, True, unblocker)  # likely a JavaScript-only site
        if err2 is None:
            body = body2
    if err:
        return [], [], [f"{site}: {err}"]
    pages.append(site)
    found += links_on(site, body)

    candidates = []
    for href in HREF_RE.findall(body):
        u = urljoin(site, html.unescape(href.strip())).split("#")[0]
        if host(u) != host(site) or SKIP_EXT.search(urlparse(u).path) or u in candidates:
            continue
        if any(w in urlparse(u).path.lower() for w in PAGE_WORDS):
            candidates.append(u)
    if not candidates:
        candidates = [urljoin(site, p) for p in FALLBACK_PATHS]
    candidates.sort(key=lambda u: (len(urlparse(u).path), u))  # /about before /about/x/y

    for u in candidates[: max_pages - 1]:
        b, e = fetch(u, render, unblocker)
        if e:
            problems.append(f"{u}: {e}")
            continue
        pages.append(u)
        found += links_on(u, b)
    return found, pages, problems


def name_parts(full):
    t = [x for x in toks(full) if len(x) > 1 and x not in TITLES]
    return (t[0], t[-1]) if len(t) >= 2 else None


def match_person(full, links):
    parts = name_parts(full)
    if not parts:
        return None, "name too short to match"
    first, last = parts
    by_slug, by_text = {}, {}
    for kind, url, slug, page, near in links:
        if kind != "in":
            continue
        st = toks(slug)
        if (first in st and last in st) or (first + last) in "".join(st):
            by_slug.setdefault(url, page)
            continue
        nt = toks(near)
        if any(nt[i] == first and last in nt[i + 1:i + 4] for i in range(len(nt))):
            by_text.setdefault(url, page)
    for pool in (by_slug, by_text):
        if len(pool) == 1:
            return next(iter(pool.items())), None
        if len(pool) > 1:
            return None, f"{len(pool)} possible profiles, left empty: " + ", ".join(pool)
    return None, None


def match_company(agency, site, links):
    company = [(url, slug, page) for kind, url, slug, page, near in links if kind == "company"]
    if not company:
        return None, None
    home = {url: page for url, slug, page in company if page == site}
    if len(home) == 1:
        return next(iter(home.items())), None
    keys = {"".join(toks(agency)), "".join(toks(host(site).split(".")[0]))} - {""}
    named = {}
    for url, slug, page in company:
        s = "".join(toks(slug))
        if any(k in s or s in k for k in keys if len(s) >= 3):
            named.setdefault(url, page)
    if len(named) == 1:
        return next(iter(named.items())), None
    if len(named) > 1 or len({u for u, _, _ in company}) > 1:
        return None, "several company pages linked, left empty: " + ", ".join(sorted({u for u, _, _ in company}))
    return None, None


def read_rows(path):
    if path.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        ws = load_workbook(path, read_only=True)["Target Agencies"]
        data = [["" if v is None else str(v) for v in r] for r in ws.iter_rows(values_only=True)]
    else:
        data = list(csv.reader(open(path, encoding="utf-8-sig")))
    data = [r for r in data if any(c.strip() for c in r)]
    return data[0], data[1:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--max-pages", type=int, default=4)
    ap.add_argument("--render-js", action="store_true")
    ap.add_argument("--unblocker", action="store_true")
    a = ap.parse_args()
    logging.disable(logging.WARNING)  # the SDK logs a harmless warning per request
    max_pages, render, unblocker = max(1, a.max_pages), a.render_js, a.unblocker
    if not os.environ.get("SCRAPFLY_API_KEY"):
        sys.exit("SCRAPFLY_API_KEY is not set")

    header, rows = read_rows(a.input)
    col = {h: i for i, h in enumerate(header)}
    for need in ("Full name", "Agency", "Website", "LinkedIn profile", "Agency LinkedIn", "Source"):
        if need not in col:
            sys.exit(f"Missing column: {need}")
    rows = [r + [""] * (len(header) - len(r)) for r in rows]

    sites = {}
    for r in rows:
        if is_missing(r[col["LinkedIn profile"]]) or is_missing(r[col["Agency LinkedIn"]]):
            s = site_url(r[col["Website"]])
            if s and not is_missing(r[col["Website"]]):
                sites.setdefault(s.rstrip("/") + "/", []).append(r)
    print(f"{len(sites)} websites to check for {sum(map(len, sites.values()))} rows with missing LinkedIn links")

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = dict(zip(sites, pool.map(lambda s: crawl(s, max_pages, render, unblocker), sites)))

    people = companies = 0
    for site, site_rows in sites.items():
        links, pages, problems = results[site]
        print(f"\n{site}  ({len(pages)} pages, {len({l[1] for l in links})} LinkedIn links)")
        for p in problems:
            print(f"  ! could not fetch {p}")
        for r in site_rows:
            notes = []
            name = r[col["Full name"]]
            if is_missing(r[col["LinkedIn profile"]]) and not is_missing(name):
                hit, why = match_person(name, links)
                if hit:
                    r[col["LinkedIn profile"]] = hit[0]
                    notes.append(f"LinkedIn profile linked from {hit[1]}")
                    people += 1
                    print(f"  + {name}: {hit[0]}")
                elif why:
                    print(f"  ? {name}: {why}")
            if is_missing(r[col["Agency LinkedIn"]]):
                hit, why = match_company(r[col["Agency"]], site, links)
                if hit:
                    r[col["Agency LinkedIn"]] = hit[0]
                    notes.append(f"Agency LinkedIn linked from {hit[1]}")
                    companies += 1
                    print(f"  + {r[col['Agency']]} company page: {hit[0]}")
                elif why:
                    print(f"  ? {r[col['Agency']]}: {why}")
            if notes:
                src = r[col["Source"]]
                r[col["Source"]] = "; ".join(([src] if not is_missing(src) else []) + notes)

    with open(a.output, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    blocked = [s for s, (_, pages, _) in results.items() if not pages]
    print(f"\nFilled {people} person profiles and {companies} agency pages. Wrote {len(rows)} rows to {a.output}")
    if blocked:
        print(f"{len(blocked)} sites could not be fetched; try again with --unblocker: " + ", ".join(blocked))


if __name__ == "__main__":
    main()
