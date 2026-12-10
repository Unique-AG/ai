# unique_chat_history_search

The `ChatHistorySearch` tool lets Unique AI search and read the user's earlier chats in the current project.

Today it covers the chats of the current project, because the platform's chat search API (`/search/project-chats`, wrapped by `unique_sdk.ProjectChat` and the toolkit's `ProjectChats`) is scoped to a project. The tool, its package and its settings are named generically so that it can grow to other chats (for example all of the user's chats) when the API does, without a rename.

It needs a chat event that carries a `project_id` (a project chat while Projects is enabled). It is meant to be added by the orchestrator only for such events, not configured per space, so it does not appear in the UI; that wiring lands in a follow-up PR.

## Input

One flat schema; `mode` picks what the tool does:

| `mode` | Needs | Does |
|---|---|---|
| `search` | `query` (and optionally `chat_id`) | Best-matching excerpts across the project's other chats, or inside one chat |
| `read` | `chat_id` | That chat from the start, in order, one `page` at a time |
| `recent` | nothing | The project's other chats, most recently active first |

`after` / `before` (`YYYY-MM-DD`) limit search and recent to activity in that window. `page` (from 1) pages read and recent.

## Output

The same sources as InternalSearch and WebSearch: one `ContentChunk` per excerpt (or per listed chat), in the knowledge-base chunk layout (`<|document|>` and `<|info|>` sections, then the text). The model cites them as `[sourceX]` (the tool adds these citation rules to the system prompt once it is used); each reference shows the chat title and links to the chat as `unique://chat/<chat_id>`, which the chat app opens like `unique://content/<content_id>` (the model reads `Chat: "<title>"` in the source text).

A `page` of read and recent holds as many results as fit in `max_tokens` (at most `chunks_per_page` / `recent_limit`), so the next page continues exactly where it stopped. The next-page hint, and for search the number of excerpts left out for the token budget, come back in the response's `system_reminder`.

## Using it outside the orchestrator

`ChatHistorySearchEngine` (in `engine.py`) holds everything the tool does: routing by `mode`, paging, the token budget, excluding the current chat and the corrective messages. `ChatHistorySearchTool` is only the orchestrator's wrapper around it. Another agent runtime (for example Conduct) offers the same tool by wrapping the engine too:

```python
engine = ChatHistorySearchEngine(
    config=ChatHistorySearchConfig(),
    project_chats=ProjectChats.from_event(event),  # needs event.payload.project_id
    current_chat_ids=current_chat_ids(event),
)
result = await engine.run(arguments)  # never raises
```

- **Input:** advertise `ChatHistorySearchInput.model_json_schema()` with `config.tool_description`.
- **Result:** `result.sources` are `ContentChunk`s; `result.reminder` holds paging hints; `result.correction` is a message the model can act on; `result.error` is a failure it cannot fix.
- **Citations:** number the sources as `[sourceN]` and keep each one as `source.model_dump(by_alias=True)`; `ContentChunk.model_validate` restores it unchanged, which is what a per-turn citation manifest needs. Add `config.tool_format_information_for_system_prompt` to the agent's instructions.
