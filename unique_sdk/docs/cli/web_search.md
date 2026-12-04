# Web Search Guide

`unique-cli web-search search` queries the configured search engine through the public API and prints, for each result, its title, its `[websourceN]` citation, its URL and its snippet (the first 200 characters). Every result with a URL gets a row in the turn's web manifest, `.unique/web-refs.jsonl`; a URL keeps its number for the whole turn. See `unique-cli web-search search --help` for the options and for query review.

## Crawl Errors in the Manifest

With `--include-content`, a page the crawler could not fetch comes back in-band as its content: `Error: <message>`, or `URL: <url>` followed by `Error: <message>`. The manifest row of such a result holds the message under `error` and no `content`, so a correctly cited result is never checked against an error text. Only content of exactly that shape counts: after an optional first line starting `URL:`, the rest is one line starting `Error:`. A page whose text starts with `Error:` and goes on is page text. The printed result is unchanged.

## From Python

A library caller that can pass on only so much text calls `search_web` instead of `cmd_web_search`. The SDK picks the results that fit, numbers them, writes their manifest rows and renders the text, and returns what it shows as typed values:

```python
from unique_sdk.cli.commands.web_search import (
    SearchFailure,
    SearchResults,
    WebSearchPending,
    search_web,
)
from unique_sdk.cli.config import load_config
from unique_sdk.cli.state import ShellState

found = search_web(
    ShellState(load_config()),
    ["EU AI act timeline", "EU AI act fines"],
    max_output_size=20_000,
    chat_id=chat_id,
)
match found:
    case WebSearchPending(review_id=review_id, chat_id=chat_id):
        print("waiting for the user to approve the queries:", review_id)
    case SearchFailure(text=text):
        print("search failed:", text)
    case SearchResults(text=text):
        print(text)
        for source in found.sources:
            print(source.number, source.title, source.url)
```

The other arguments are those of `unique-cli web-search search`: up to 8 queries, `fetch_size`, `include_content`, `engine_config_raw` and `crawler_config_raw` as JSON strings, `config_path` (with the same fallbacks), `chat_id`, `message_id`, `review_id`, and `refs_log_path` for the manifest. `chat_id` is not read from the environment. One query renders like `cmd_web_search` (no query header); several render like `cmd_web_search_many` (one headed block per query).

`max_output_size` and `output_size` work as for [`search_knowledge_base`](search.md#from-python): the whole text measures at most `max_output_size` by `output_size`, by default its UTF-8 byte length.

`snippet_chars` is how much of each snippet the text shows: by default 200 characters, the CLI's preview (a longer snippet shows its start and `...`); `None` shows the whole snippet. A longer snippet counts toward the budget like the rest of the text, so fewer results may fit.

| Case | Result |
|---|---|
| Everything fits | `SearchResults` whose text is what `unique-cli web-search search` prints for those results, with the previews below and snippets as long as `snippet_chars`, except that a result without a URL is left out: it is not a source. |
| Over the budget | Results are taken round-robin by rank, every query's best result first, up to the first one whose text does not fit. The text starts with `Output budget reached: N lower-ranked result(s) left out.` and advice; when a query that has results shows none of them, with `Output budget reached: N result(s) left out, none shown for K query(s).` A query that shows none says `Results left out: output budget reached.` under its engine and query line. Every result a query leaves out ranks below every result it shows. |
| The top result alone is over the budget | It is shown with its title, citation and URL. Its snippet, as `snippet_chars` shows it, is cut between characters to the longest start that fits, followed by `[The rest of this result's Y bytes is not shown: output budget reached.]`, where Y is the size of that shown snippet. |
| No result fits, not even a cut of the top one | No result is shown and no manifest row is written. The text starts with `No result fits in the output budget: N result(s) left out.` |
| Some queries fail | Each failed query is a `QueryFailed`; its block shows `ERROR: web-search: …`, and the text ends with `F of M queries failed.` |
| The user must approve the queries | `WebSearchPending(review_id, chat_id)`: nothing was searched and no manifest row was written. The review is the elicitation `review_id`. Once the user has approved it, `search_web(state, [], max_output_size=…, chat_id=chat_id, review_id=review_id)` searches the approved queries. |
| The search cannot run | `SearchFailure` with the text `unique-cli web-search search` prints: no queries or too many, an invalid engine, crawler or config file, a review the user declined or let expire, every query failed, or an unsafe manifest path or a failed manifest write. No manifest row is written, unless a failed write could not be cut back (below). |
| `max_output_size < 1`, or `snippet_chars` of 3 or less (no room for a character before `...`) | `ValueError`. |

When the review answers at once with approved queries, which may differ from those asked, the text starts with `These are the user-approved queries.`

The whole text, a `SearchFailure`'s included, never measures more than `max_output_size`. Echoed queries, engine names, errors and titles longer than 200 characters are previewed (their start and `...`). A lone surrogate in a result, which JSON can carry but no Unicode encoding can, is shown, measured and recorded as U+FFFD. A URL longer than 2,048 characters, the sitemaps protocol's limit, is previewed in the text; `ShownWebSource.url` and the manifest row keep it whole. A text that still does not fit keeps its leading whole paragraphs that fit, else its leading whole lines, else its leading characters.

Each shown result gets one manifest row, and a URL two queries show gets a row in each. The rows are appended in one write under the manifest lock; a failed write is cut back to where it started. When even that fails, rows of that write may remain, and the failure text says the manifest may need repair (within `max_output_size`, like every failure text). A URL already in the manifest keeps its number; a new URL is numbered on from the highest number there, in text order, so the numbers stay contiguous. A later call, a crawl, or a concurrent `unique-cli web-search` continues the numbering.

`SearchResults` holds:

- `text`: what to pass on.
- `queries`: one `QueryFound(query, shown, left_out)` or `QueryFailed(query, message)` per query, in the order asked.
- `sources`: each shown `ShownWebSource(number, title, url)` once, in text order; `number` is the `N` of `[websourceN]` and the number on the source's manifest rows.
- `left_out`: how many results the budget left out, over all queries.

### Crawling pages

A library caller that shows only some of the pages it crawls calls `crawl_web` instead of `cmd_web_crawl`. The caller decides what to show; the SDK numbers the pages and writes manifest rows only for the pages the caller says it shows:

```python
from unique_sdk.cli.commands.web_search import (
    CrawledPage,
    SearchFailure,
    ShownPages,
    crawl_web,
)
from unique_sdk.cli.config import load_config
from unique_sdk.cli.state import ShellState


def show(pages: tuple[CrawledPage, ...]) -> ShownPages[str]:
    kept = pages[:3]
    text = "\n\n".join(f"[websource{page.number}] {page.url}\n{page.content or page.error}" for page in kept)
    return ShownPages(value=text, urls=frozenset(page.url for page in kept))


crawled = crawl_web(ShellState(load_config()), urls, show=show, chat_id=chat_id)
match crawled:
    case SearchFailure(text=text):
        print("crawl failed:", text)
    case text:
        print(text)
```

`show` gets one `CrawledPage(url, number, title, content, error)` per crawled URL, the first result for it, in crawl order. `number` is the `N` of `[websourceN]`: the number the URL already has this turn, from a search or an earlier crawl, else the next free one; a URL crawled twice in one call has one number. A page whose fetch failed has `content=None` and the failure in `error`, by the rule in [Crawl Errors in the Manifest](#crawl-errors-in-the-manifest). `show` returns `ShownPages(value, urls)`: `crawl_web` returns `value`, and each page whose URL is in `urls` gets the manifest row `unique-cli web-search crawl` writes for it, a URL a search already recorded included. A page not shown gets no row. If its URL was recorded before, it keeps that number. If its number is new, the number is unrecorded: the next number is one above the highest recorded number, so it is given out again when it is above every recorded number, and otherwise stays a gap.

`show` runs under the manifest lock, after the crawl request and before the rows are written, so a concurrent search or crawl in the same turn numbers after the pages it shows. It must return without waiting on other work: every search and crawl of the turn waits for that lock, so it should not search or crawl itself, nor wait for a task that does. Its numbers hold only once `crawl_web` returns `value`: `show` builds the value and must not publish or store the numbers itself, since a failed write gives them out again.

The other arguments are those of `unique-cli web-search crawl`: `parallel`, `crawler_config_raw` as a JSON string, `config_path` (with the same fallbacks), `chat_id`, `message_id`, and `refs_log_path` for the manifest. When the crawl cannot run, `crawl_web` returns `SearchFailure` with the text `unique-cli web-search crawl` prints (no URLs, `parallel` below 1, an invalid crawler or config file, a failed request, or an unsafe manifest path), does not call `show`, and writes no row. A manifest write that fails after `show` also returns `SearchFailure` with that text; the write is cut back to where it started. When even that fails, rows of that write may remain, and the text says the manifest may need repair. A lone surrogate in a page is passed to `show` and recorded as U+FFFD.
