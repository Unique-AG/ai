"""Default prompt texts of the ProjectChatSearch tool."""

TOOL_DESCRIPTION = (
    "Search and read the user's earlier chats in this project. Use it when the "
    "user refers to something discussed before, asks what they worked on, or "
    "when earlier chats in this project could hold the answer.\n"
    "Pick a `mode`:\n"
    '- search: find passages. Example: {"mode": "search", "query": "Q3 budget decision"}\n'
    "  Search matches words, not meaning: use concrete words the chat likely "
    "contains (names, places, products, figures). If a broad topic finds "
    "nothing, search again with specific words or list the recent chats.\n"
    '- read: read one earlier chat in order. Example: {"mode": "read", "chat_id": "chat_abc"}\n'
    '- recent: list the earlier chats, newest first. Example: {"mode": "recent"}\n'
    "Optional: `after` / `before` (YYYY-MM-DD) for search and recent, "
    "`chat_id` with search to stay inside one chat, `page` for read and recent."
)

SYSTEM_PROMPT = (
    "ProjectChatSearch gives access to the user's own earlier chats in this "
    "project. The current chat is never part of its results.\n"
    "- When the user refers to an earlier discussion, decision or result, "
    "search the earlier chats before answering.\n"
    "- Results are sources like any other: cite them with [sourceX] and say "
    "which chat the information comes from.\n"
    "- A 'recent' listing only shows chat titles and dates. Read a chat "
    "(mode=read) before quoting what was said in it.\n"
    "- Some earlier chats only recap other chats (for example an earlier "
    "summary). When a result just mentions another chat, find that original "
    "chat (search for its topic, or list recent chats and read it) and cite "
    "the original, not the recap."
)

FORMAT_INFORMATION = (
    "Every fact taken from a ProjectChatSearch result must be cited right after "
    "the fact, with the `source_number` of that result, as [sourceX].\n"
    "- Example: You decided on Lisbon for the offsite [source0] and picked Acme "
    "for the CRM [source2].\n"
    "- Use only source numbers from the current ProjectChatSearch tool response; "
    "numbers in earlier assistant messages are no longer valid.\n"
    "- Write `source` in singular with the number in digits, e.g. [source1]; "
    "never make up a source number.\n"
    "- A 'recent' listing may be cited only for the chat's existence, title or "
    "dates (e.g. 'you asked about tiramisu [source1]'), not for what was said."
)
