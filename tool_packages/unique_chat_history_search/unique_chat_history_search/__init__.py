"""ChatHistorySearch: search and read the user's earlier chats (today: those of the current project)."""

from unique_chat_history_search.config import ChatHistorySearchConfig
from unique_chat_history_search.engine import (
    ChatHistorySearchEngine,
    ChatHistorySearchResult,
    current_chat_ids,
)
from unique_chat_history_search.schemas import ChatHistorySearchInput
from unique_chat_history_search.service import (
    CHAT_HISTORY_SEARCH_TOOL_NAME,
    ChatHistorySearchTool,
)
from unique_chat_history_search.sources import CHAT_URL_SCHEME, chat_reference_url

__all__ = [
    "CHAT_HISTORY_SEARCH_TOOL_NAME",
    "CHAT_URL_SCHEME",
    "ChatHistorySearchConfig",
    "ChatHistorySearchEngine",
    "ChatHistorySearchInput",
    "ChatHistorySearchResult",
    "ChatHistorySearchTool",
    "chat_reference_url",
    "current_chat_ids",
]
