---
name: scrapfly-scraper
description: Web scraping using the Scrapfly Scraper API with the Python SDK
---

# Scrapfly Scraper

Use the Scrapfly Scraper API to collect web page data with proxy rotation, anti-bot bypass, JavaScript rendering, and JavaScript scenarios for browser control.

## When to use

- Scraping web pages (HTML, JSON, text, markdown)
- Bypassing anti-bot protections (Cloudflare, DataDome, PerimeterX, Kasada, and more)
- Collecting data through rotating proxies with geo-targeting
- Rendering JavaScript-heavy pages with headless browsers
- Control the browser using JavaScript scenario for common actions (waiting for selectors, clicking, filling elements, etc.)
- Session-reuse for session-presited scraping
- Capturing browser XHR call data

## Setup

```bash
pip install scrapfly-sdk
```

The API key must be provided via environment variable `SCRAPFLY_API_KEY` or passed directly to the client.

## API Reference

**Endpoint:** `https://api.scrapfly.io/scrape`
The HTTP method is forwarded to the upstream URL.
To retrieve data from a web page or an API, use the GET method, which is the default method.
If the API resource like an API requries other methods, like POST. You can use it via the `method` parameter of the `ScrapeConfig`

### ScrapflyClient

```python
from scrapfly import ScrapflyClient, ScrapeConfig, ScrapeApiResponse
import os

client = ScrapflyClient(key=os.environ["SCRAPFLY_API_KEY"])
```

### ScrapeConfig Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `url` | str | **required** | Target URL to scrape |
| `method` | str | `"GET"` | HTTP method: GET, POST, PUT, PATCH, HEAD, OPTIONS |
| `headers` | dict | None | Custom HTTP headers |
| `cookies` | dict | None | Custom cookies (merged into `headers["cookie"]`) |
| `body` | str | None | Raw request body for POST/PUT/PATCH; used when you pre-encode payload |
| `data` | dict | None | Form/JSON data for POST/PUT/PATCH; encoded according to `Content-Type` when `body` is not provided |
| `timeout` | int | None | Request timeout in ms (default ~150,000ms) |
| `retry` | bool | True | Auto-retry on network failures |
| `country` | str | None | Proxy country: an ISO 3166-1 alpha-2 code (`"us"`), a comma-separated list (`"us,ca"`) or exclusions (`"-us"`: any country of the pool but those) |
| `proxy_pool` | str | `"public_datacenter_pool"` | Proxy pool: `"public_datacenter_pool"` or `"public_residential_pool"` |
| `session` | str | None | Session ID to persist cookies/fingerprint across requests |
| `session_sticky_proxy` | bool | None (API default `true` when `session` is set) | Keep the same proxy IP for a given `session`. The SDK omits the parameter unless explicitly set |
| `unblocker` | bool | False | Enable the Unblocker anti-bot bypass. `asp` is the permanently supported deprecated alias; when both are supplied, `asp` wins |
| `render_js` | bool | False | Enable headless browser JavaScript rendering (+5 credits) |
| `rendering_wait` | int | None | Wait time in ms after page load (requires `render_js=True`) |
| `rendering_stage` | str | `"complete"` | Browser readiness stage: `"complete"` or `"domcontentloaded"` (requires `render_js=True`) |
| `wait_for_selector` | str | None | CSS/XPath selector to wait for (requires `render_js=True`) |
| `js` | str | None | JavaScript code to execute in the browser (auto-encoded) |
| `js_scenario` | list | None | List of browser actions (click, fill, scroll, wait, etc.) |
| `auto_scroll` | bool | None | Automatically scroll page during rendering for lazy-loaded content (requires `render_js=True`) |
| `screenshots` | dict | None | Capture screenshots: `{"fullpage": "png"}` or `{"selector": ".element"}` (requires `render_js=True`) |
| `screenshot_flags` | list[str] | None | Screenshot options: `"load_images"`, `"dark_mode"`, `"block_banners"`, `"high_quality"`, `"print_media_format"` |
| `format` | str | `"raw"` | Output format: `"raw"`, `"clean_html"`, `"json"`, `"markdown"`, `"axtree"`, `"text"` |
| `format_options` | list[str] | None | Format modifiers (`markdown`, `axtree`, `text`): `"no_images"`, `"no_links"`, `"only_content"` |
| `extract` | dict | None | Raw extraction spec to apply on the response (encoded and sent as `extract`) |
| `extraction_template` | str | None | Name of a saved server-side extraction template |
| `extraction_ephemeral_template` | dict | None | Inline JSON extraction template used once (`ephemeral:`) |
| `extraction_prompt` | str | None | Natural language instructions for Extraction API |
| `extraction_model` | str | None | LLM model name to use for Extraction API |
| `cache` | bool | False | Enable response caching |
| `cache_ttl` | int | None | Cache time-to-live in seconds |
| `cache_clear` | bool | False | Clear any existing cached response when `cache=True` |
| `dns` | bool | False | Collect DNS records and timings in `result.dns` (slower) |
| `ssl` | bool | False | Collect SSL certificate details in `result.ssl` (slower) |
| `debug` | bool | False | Enable debug recording and extra metadata |
| `raise_on_upstream_error` | bool | True | Raise exceptions for upstream 4xx/5xx HTTP responses |
| `correlation_id` | str | None | Custom ID for request tracking across systems |
| `tags` | list[str] | None | Custom tags for request organization and analytics |
| `lang` | list[str] | None | Accept-Language values, e.g. `["en-US", "en"]` |
| `os` | str | None | Choose a browser operating system such as `"win"`, `"mac"`, or `"linux"` |
| `webhook` | str | None | Named webhook for async scrape completion callbacks |
| `cost_budget` | int | None | Max credits to spend on unblocker retries and extra features |

### ScrapeApiResponse

```python
response = client.scrape(ScrapeConfig(url="https://httpbin.dev"))

response.content                      # Page content (HTML/JSON/text)
response.scrape_result                # Full result dict
response.status_code                  # Scrapfly API HTTP status code
response.scrape_result["status_code"] # Upsteam HTTP status code
response.headers                      # Response headers
response.context                      # Metadata about features used
```

## Examples

### Basic scrape

```python
from scrapfly import ScrapflyClient, ScrapeConfig
import os

client = ScrapflyClient(key=os.environ["SCRAPFLY_API_KEY"])

result = client.scrape(ScrapeConfig(
    url="https://httpbin.dev",
))
print(result.content)
```

### Scrape with anti-bot bypass and geo-targeting

```python
result = client.scrape(ScrapeConfig(
    url="https://httpbin.dev",
    unblocker=True, # enable the unblocker to bypass antibots
    country="us", # match the proxy with the domain country
    proxy_pool="public_residential_pool", # use the residential proxy pool to match real ISP IPs
))
```

### Scrape with JavaScript rendering

```python
result = client.scrape(ScrapeConfig(
    url="https://web-scraping.dev/products",
    render_js=True, # enable JavaScript rendering using a cloud browser
    rendering_wait=5000, # rendering wait for wait for
    wait_for_selector="div.product", # wait a for a selector to be present on the page
))
```

### Scrape as markdown

```python
result = client.scrape(ScrapeConfig(
    url="https://web-scraping.dev/products",
    format="markdown", # other supported formats are: axtree, json, text, clean_html
))
print(result.content)
```

### POST request with body

```python
result = client.scrape(ScrapeConfig(
    url="https://httpbin.dev/anything",
    method="POST",
    headers={"Content-Type": "application/json"},
    body='{"query": "search term"}',
))
print(result.content)
```

### JavaScript scenario (browser actions)

```python
result = client.scrape(ScrapeConfig(
    url="https://web-scraping.dev/login",
    render_js=True,
    # browser control
    js_scenario=[
        {
            "fill":{
                "selector":"input[name='username']","clear":True,"value":"user123"
                }
            },{
            "fill":{
                "selector":"input[name='password']","clear":True,"value":"password"
                }
            },{
            "click":{
                "selector":"form > button[type='submit']"
                }
            },{
            "wait_for_navigation":{
                "timeout":5000
                }
            }
    ],
    # request headers
    headers={
        "cookie":"cookiesAccepted=true"
    }
))

# access the element under login
print(result.selector.css("div#secret-message::text").get())
```

# Built-in Parsel selector
```python
result = client.scrape(ScrapeConfig(
    url="https://web-scraping.dev/products",
    render_js=True
))

# access the built-in Parsel selector
selector = result.selector
for product in selector.css("div.product"):
    print("product name:", product.xpath(".//a/text()").get()) # using xpath
    print("product price:", product.css("div.price::text").get()) # using css
```

### Concurrent scraping

```python
import asyncio
from scrapfly import ScrapflyClient, ScrapeConfig

client = ScrapflyClient(key=os.environ["SCRAPFLY_API_KEY"])

urls = [
    "https://web-scraping.dev/products",
    "https://web-scraping.dev/products?page=2",
    "https://web-scraping.dev/products?page=3",
]

configs = [ScrapeConfig(url=url) for url in urls]

async def concurrent_scraping():
    results = []
    async for result in client.concurrent_scrape(configs):
        results.append(result)

    for result in results:
        print(result.content[:100])
        print("===========")

asyncio.run(concurrent_scraping())
```

### Using sessions for stateful scraping

```python
# First request: login
result = client.scrape(ScrapeConfig(
    url="https://web-scraping.dev/login",
    render_js=True,
    # browser control
    js_scenario=[
        {
            "fill":{
                "selector":"input[name='username']","clear":True,"value":"user123"
                }
            },{
            "fill":{
                "selector":"input[name='password']","clear":True,"value":"password"
                }
            },{
            "click":{
                "selector":"form > button[type='submit']"
                }
            },{
            "wait_for_navigation":{
                "timeout":5000
                }
            }
    ],
    # request headers
    headers={
        "cookie":"cookiesAccepted=true"
    },
    session="logged-in-session"
))

# Second request: access protected page with same session
result = client.scrape(ScrapeConfig(
    url="https://web-scraping.dev/login",
    session="logged-in-session"
))

# access the built-in selector
print(result.selector.css("div#secret-message::text").get())
```

### Caching responses

```python
result = client.scrape(ScrapeConfig(
    url="https://web-scraping.dev",
    cache=True,
    cache_ttl=3600,  # Cache for 1 hour
))
```

## Error Handling

```python
from scrapfly import ScrapflyClient, ScrapeConfig
from scrapfly.errors import (
    ScrapflyError,
    UpstreamHttpClientError,
    UpstreamHttpServerError,
    ScrapflyProxyError,
    ScrapflyThrottleError,
)

try:
    result = client.scrape(ScrapeConfig(url="https://httpbin.dev", unblocker=True))
except ScrapflyThrottleError as e:
    print(f"Rate limited, retry after {e.retry_delay}s")
except UpstreamHttpClientError as e:
    print(f"Target returned 4xx: {e.message}")
except UpstreamHttpServerError as e:
    print(f"Target returned 5xx: {e.message}")
except ScrapflyProxyError as e:
    print(f"Proxy error: {e.message}")
except ScrapflyError as e:
    print(f"Scrapfly error: {e.message}")
```

## Important Notes
- `render_js=True` is required for `rendering_wait`, `wait_for_selector`, `js`, `js_scenario`, and `screenshots`
- `proxy_pool="public_residential_pool"` is recommended when using `unblocker=True`
- `unblocker` is the current name for the anti-bot bypass; `asp` is the deprecated alias and keeps working forever. Only the name changed; the SDK sends `asp` on the wire either way. Do not pass both
- Use `format="markdown"` for clean content accessible for LLMs
- Use `session` parameter to maintain state across multiple requests
- The `concurrent_scrape` method handles rate limiting automatically

## Finding LinkedIn URLs (no LinkedIn account needed)

Never open, log in to or scrape linkedin.com, not even through Scrapfly. Find LinkedIn URLs in two steps instead, and only after the people have been found.

**Step 1: the agency's own website.** Most agencies link their LinkedIn company page in the footer, and many link the founders' profiles on their About or Team page. Run `scripts/find_linkedin_links.py` on the results CSV (or on the workbook itself):

```bash
python -I "<this skill's folder>/scripts/find_linkedin_links.py" results.csv results_linkedin.csv
python -I "<this skill's folder>/scripts/find_linkedin_links.py" "<workbook path>" results_linkedin.csv
```

- It only checks rows where `LinkedIn profile` or `Agency LinkedIn` is `Not found`, and it never overwrites a filled cell.
- It scrapes the home page plus up to 3 About/Team pages per site (`--max-pages N` changes this).
- A cell is filled only when exactly one link matches: the profile URL contains the person's first and last name, or the full name sits right next to the link. Multiple matches are reported and left empty.
- Each filled row gets a note in `Source`, such as `LinkedIn profile linked from https://agency.com/team`.
- Sites listed as blocked can be retried with `--unblocker`; JavaScript-only sites with `--render-js`. Both cost more credits.

**Step 2: search results, for the rows still missing.** For each remaining person, run a web search, in parallel:

- `site:linkedin.com/in "Full Name" "Agency"`; if nothing comes back, `"Full Name" "Agency" LinkedIn`
- `site:linkedin.com/company "Agency"` for agencies still missing a company page

Use a URL only if it appears in the results and the result title or snippet shows the same full name **and** the same agency as the current employer. If the snippet shows a different employer, or several people match, write `Not found`. Add `LinkedIn profile from search result` to `Source`.

Then save the CSV with `save_to_excel.py` as below. Rows with the same `Full name` + `Agency` are updated in place.

## Saving extracted data to Excel

Always save the data you extract to an Excel workbook, the **workbook path**:

- the path the user gives, if they name one;
- otherwise `target agencies.xlsx` in the current working folder (the project Claude is running in). It is created on the first save.

Always pass the workbook path to the scripts explicitly; don't rely on a script's built-in default.

1. Collect the results in a CSV with exactly these columns, one row per person (or per agency when no leader was found):

   `Full name, Job title, Agency, Country, Website, LinkedIn profile, Agency LinkedIn, Type, Verification, Source, Confidence, Date checked`

   - `Confidence` is one of `High`, `Medium`, `Low`, `Not confirmed`.
   - Write `Not found` for anything you couldn't find. Never guess names, titles or URLs.
   - `Date checked` uses `YYYY-MM-DD`.

2. Run the save script, `scripts/save_to_excel.py` in this skill's folder:

   ```bash
   python -I "<this skill's folder>/scripts/save_to_excel.py" results.csv "<workbook path>"
   ```


   - **Rows are added, never replaced wholesale.** Existing rows in the `Target Agencies` sheet are kept, and a row with the same `Full name` + `Agency` is updated in place.
   - It sorts by confidence, colour-codes the `Confidence` column, makes links clickable, and keeps a `Notes` sheet that explains the columns.
   - If it says it can't write the file, ask the user to close it in Excel and run it again.

3. Tell the user how many rows were new and how many were updated, and give the file path.
