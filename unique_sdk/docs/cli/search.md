# Search Guide

!!! warning "Experimental"
    The CLI is experimental and its interface may change in future releases.

The `search` command uses the Unique platform's **combined search** (vector + full-text) to find relevant content across the knowledge base. It is the one command that goes beyond typical filesystem operations, providing semantic search capabilities.

## Basic Usage

```
search <query>
```

By default, search looks in the current directory (and its scope) with a limit of 200 results:

```
/Reports> search "quarterly revenue analysis"
Found 15 result(s):

    1. annual-report.pdf (p.12-13)  [cont_abc123]
       ...the quarterly revenue analysis shows a 15% increase...
    2. Q1/financials.xlsx (p.1)  [cont_def456]
       ...revenue breakdown by quarter indicates strong growth...
```

## Restricting by Folder

Use `--folder` (or `-f`) to search within a specific folder. The folder can be specified as a path, a relative name, or a scope ID:

```
# By absolute path
search "growth" --folder /Company/Reports/Q1

# By relative name (resolved from current directory)
search "growth" --folder Q1

# By scope ID
search "growth" --folder scope_abc123
```

Spaces around slashes and a trailing slash are ignored, so `Company / Reports / Q1` reads as `Company/Reports/Q1`. A relative name that is not under the current directory, or is there but outside the `scopeIds` folders, is looked up under each folder of the search scope (the `scopeIds` folders, or the folders a per-message filter lets you browse). One match is used. When several folders match, the error lists their paths; when none does, the error names the accepted forms and the folders in scope. A folder found this way must still lie inside the scope.

When no `--folder` is given and you are inside a folder (not at root), the search is scoped to the current directory.

When at root `/`, no folder filter is applied and the search spans the entire knowledge base.

## Filtering by Metadata

Use `--metadata` (or `-m`) to add metadata filters. Each filter is a `key=value` pair. Multiple filters are combined with AND logic:

```
# Single filter
search "compliance" --metadata department=Legal

# Multiple filters (AND)
search "audit" --metadata department=Legal --metadata year=2025
```

Under the hood, each `--metadata key=value` creates a UniqueQL `EQUALS` filter on the metadata field `key`.

### How Folder Filtering Works Internally

When you specify a folder, the CLI builds a metadata filter on the `folderIdPath` field using the `uniquepathid://` scheme:

```python
{
    "path": ["folderIdPath"],
    "operator": "contains",
    "value": "uniquepathid://scope_abc123"
}
```

If you also supply `--metadata` filters, they are combined with the folder filter using AND:

```python
{
    "and": [
        {"path": ["folderIdPath"], "operator": "contains", "value": "uniquepathid://scope_abc123"},
        {"path": ["department"], "operator": "equals", "value": "Legal"},
        {"path": ["year"], "operator": "equals", "value": "2025"}
    ]
}
```

## Controlling Result Count

The default limit is 200 results. Use `--limit` (or `-l`) to change this:

```
search "strategy" --limit 50
search "all documents" --limit 500
```

## Output Format

Each result shows:

1. **Index** -- numbered position in the result list
2. **Title** -- file name or document title
3. **Pages** -- the page range where the match was found (e.g., `p.5-6`)
4. **Content ID** -- the unique identifier in brackets
5. **Snippet** -- a text excerpt from the matching chunk (first 120 characters)

```
    1. annual-report.pdf (p.5-6)  [cont_abc123]
       ...revenue growth exceeded expectations across all business segments...
    2. Q1/summary.docx (p.2)  [cont_def456]
       ...growth metrics indicate strong revenue trajectory for the year...
```

## One-Shot Examples

```bash
# Search everything
unique-cli search "AI roadmap"

# Search in a specific folder
unique-cli search "budget" --folder /Finance/2025

# Search with metadata filter and custom limit
unique-cli search "regulatory changes" -f /Legal -m year=2025 -l 50

# Combine multiple metadata filters
unique-cli search "quarterly" -m department=Finance -m status=published
```

## From Python

A library caller that can pass on only so much text calls `search_knowledge_base` instead of `cmd_search`. The SDK picks the results that fit, numbers them, writes their manifest rows and renders the text, and returns what it shows as typed values:

```python
from unique_sdk.cli.commands.search import (
    SearchFailure,
    SearchResults,
    search_knowledge_base,
)
from unique_sdk.cli.config import load_config
from unique_sdk.cli.state import ShellState

found = search_knowledge_base(
    ShellState(load_config()),
    ["revenue growth", "operating margin"],
    max_output_size=20_000,
    limit=10,
)
match found:
    case SearchFailure(text=text):
        print("search failed:", text)
    case SearchResults(text=text):
        print(text)
        for source in found.sources:
            print(source.number, source.title, source.content_id)
```

The other arguments are those of `unique-cli search`: up to 8 queries, `folder`, `metadata` as `(key, value)` pairs, `limit` per query, and `refs_log_path` for the manifest. One query renders like `cmd_search` (no query header); several render like `cmd_search_many` (one headed block per query, a chunk found by several queries shown once). `UNIQUE_CLI_SEARCH_TOKEN_BUDGET` does not apply.

- `max_output_size`: the most the whole text may measure.
- `output_size`: how the caller's consumer measures a text; by default its UTF-8 byte length. Pass the consumer's own measure when it counts another form of the text, for example the length of the text as an escaped JSON string when the consumer sends it that way and cuts that. The measure must add up over a join, as any per-character measure does: `output_size(a + b) == output_size(a) + output_size(b) - output_size("")`.
- `read_rest`: when set, it is called with the `ShownSource` of a cut result and returns a sentence the cut note ends with, for example how to read the rest when the consumer has a shell. The sentence counts toward the budget.

`output_size` and `read_rest` run while the manifest lock is held, before any row is written: keep them pure and quick, and never search from inside them.

| Case | Result |
|---|---|
| Everything fits | `SearchResults` whose text is what `unique-cli search` prints for those results, with the previews below. |
| Over the budget | Results are taken round-robin by rank, every query's best result first, up to the first one whose text does not fit; a result and the other queries' matches of the same chunk at the same rank, which refer to it, are taken together. The text starts with `Output budget reached: N lower-ranked result(s) left out.` and advice; when a query that has results shows none of them, with `Output budget reached: N result(s) left out, none shown for K query(s).` A query that shows none says `Results left out: output budget reached.` Every result a query leaves out ranks below every result it shows. |
| The top result alone is over the budget | It is shown with its document, page and info lines and its closing tag. Its text is cut between characters to the longest start that fits, followed by `[The rest of this result's Y bytes is not shown: output budget reached.]`, where Y is the chunk's size, and the `read_rest` sentence. The note is the same whatever the cut's length, so under any measure that adds up over a join a longer cut never measures less, and the cut is the longest start that fits. Another query that found the same chunk at the same rank refers to it with `Also matched, shown in another block: [sourceN]`. Its manifest row holds the whole chunk. |
| No result fits, not even a cut of the top one | No result is shown and no manifest row is written. The text starts with `No result fits in the output budget: N result(s) left out.` |
| Some queries fail | The text starts with `F of M queries failed.`; each failed query is a `QueryFailed` and its block shows `ERROR: search: …`. |
| The search cannot run | `SearchFailure` with the text `unique-cli search` prints: no queries or too many, a folder outside the task scope, a full rate window, every query failed, or an unsafe manifest path or a failed manifest write. No manifest row is written, unless a failed write could not be cut back (below). |
| `max_output_size < 1` | `ValueError`. |

The whole text, a `SearchFailure`'s included, never measures more than `max_output_size`. Echoed queries, errors and document titles longer than 200 characters are previewed (their start and `...`). A lone surrogate in a result, which JSON can carry but no Unicode encoding can, is shown, measured and recorded as U+FFFD. A text that still does not fit keeps its leading whole paragraphs that fit, its summary line first, else its leading whole lines, else its leading characters.

The shown results' manifest rows are appended in one write under the manifest lock, numbered on from the rows already there; a failed write is cut back to where it started. When even that fails, rows of that write may remain, and the failure text says the manifest may need repair (within `max_output_size`, like every failure text). A later call, or a concurrent `unique-cli search`, continues the numbering.

`SearchResults` holds:

- `text`: what to pass on.
- `queries`: one `QueryFound(query, shown, left_out)` or `QueryFailed(query, message)` per query, in the order asked.
- `sources`: each shown `ShownSource(number, title, content_id)` once, in text order; `number` is the `N` of `<sourceN>` and `[sourceN]`, and the source's manifest row.
- `left_out`: how many results the budget left out, over all queries.

## Technical Details

- **Search type**: Always `COMBINED` (vector similarity + full-text keyword matching, results merged and ranked)
- **Scope filtering**: When a folder is specified, its scope ID is passed as `scopeIds` to the Search API
- **Metadata filtering**: Built using [UniqueQL](../uniqueql.md) operators (`EQUALS` for `--metadata`, `CONTAINS` for folder path)
- **Default limit**: 200 results
