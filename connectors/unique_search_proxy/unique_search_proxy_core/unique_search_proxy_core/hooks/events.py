"""Where in a request's life a hook can run."""

from __future__ import annotations

from enum import StrEnum


class HookPoint(StrEnum):
    """A place in an endpoint where registered hooks are called."""

    SEARCH_BEFORE_REQUEST = "search.before_request"
    AGENT_SEARCH_BEFORE_REQUEST = "agent_search.before_request"
    CRAWL_BEFORE_REQUEST = "crawl.before_request"
