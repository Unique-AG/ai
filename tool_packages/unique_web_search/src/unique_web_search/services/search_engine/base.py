from __future__ import annotations

from abc import ABC, abstractmethod
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from pydantic import BaseModel
from unique_search_proxy_core.agent_engines.base import AgentEngineType
from unique_search_proxy_core.agent_engines.config_types import ENGINE_NAME_TO_CONFIG
from unique_search_proxy_core.context import LOCAL_REQUEST_CONTEXT, RequestContext
from unique_search_proxy_core.param_policy.exposable_config import (
    ExposableParamsConfig,
)
from unique_search_proxy_core.param_policy.exposable_param import (
    resolve_exposable_value,
)
from unique_search_proxy_core.param_policy.exposed_params import ExposedParams
from unique_search_proxy_core.search_engines.base import SearchEngineType

from unique_web_search import activity_record, search_report
from unique_web_search.services.httpx_logging import hide_httpx_request_logs
from unique_web_search.services.proxy.bridge import (
    open_search_proxy_client,
    search_proxy_client_enabled,
)
from unique_web_search.services.proxy.mappers import (
    agent_answer_text,
    agent_citations,
    map_agent_answer,
    map_search_response,
)
from unique_web_search.services.search_engine.domain_policy import DomainPolicy
from unique_web_search.services.search_engine.schema import (
    WebSearchResult,
)
from unique_web_search.settings import env_settings

if TYPE_CHECKING:
    from collections.abc import Sequence

    from unique_search_proxy_core.schema import AnswerSpanCitation

    from unique_web_search.services.search_engine.utils.grounding.response_parsing import (
        ResponseParser,
    )


class SearchEngineMode(StrEnum):
    STANDARD = "standard"
    AGENT = "agent"


class LocalSearchEngineType(StrEnum):
    CUSTOM_API = "custom_api"


# Engine ids that the search proxy can serve.
ProxyEngineType = SearchEngineType | AgentEngineType

# Fields present on agent-engine configs that are not accepted as proxy call kwargs.
_AGENT_PROXY_EXCLUDED_FIELDS = frozenset({"engine", "output_schema"})

# Standard proxy client timeout (seconds); agent engines use ``config.timeout``.
_STANDARD_PROXY_TIMEOUT = 30.0

SearchEngineConfig = TypeVar(
    "SearchEngineConfig",
    bound=BaseModel,
)


class SearchEngine(ABC, Generic[SearchEngineConfig]):
    """Base class for the search engine.

    The search-proxy path (both standard engines like Google/Brave/Perplexity and
    agent engines like Bing/VertexAI) is implemented entirely here. Subclasses only
    provide the direct ``_legacy_search`` implementation.

    ``search`` uses the proxy whenever it is enabled and the engine is supported by
    it, otherwise it reroutes to the local legacy implementation.
    """

    # Set by agent engines that use the default ``_parse_agent_answer``.
    response_parsers: list[ResponseParser]

    def __init__(
        self,
        config: SearchEngineConfig,
        *,
        request_context: RequestContext = LOCAL_REQUEST_CONTEXT,
    ):
        self.config = config
        self._request_context = request_context

    @property
    def requires_scraping(self) -> bool:
        """Whether the search engine requires scraping."""
        return False

    @property
    def repeated_snippet_max_chars(self) -> int | None:
        """Longest snippet to keep on a result whose page was read; ``None`` for no limit.

        A read page is split into chunks that each repeat the snippet, so engines
        whose snippets can be very long set a limit.
        """
        return None

    @property
    def endpoint(self) -> str | None:
        """Direct (non-proxy) host this engine calls, when known without an SDK."""
        return None

    def domain_policy(self) -> DomainPolicy:
        """Domains configured on the space, applied to pages the model reads."""
        return DomainPolicy()

    async def _proxy_routing_enabled(self) -> bool:
        """Whether this engine may use Search Proxy for the current request."""
        return True

    @property
    def _standard_proxy_client_timeout(self) -> float:
        return _STANDARD_PROXY_TIMEOUT

    @property
    def _proxy_engine(self) -> ProxyEngineType | None:
        """The proxy engine id for this config, or ``None`` if not proxy-supported."""
        engine = getattr(self.config, "engine", None)
        if isinstance(engine, (SearchEngineType, AgentEngineType)):
            return engine
        return None

    async def search(
        self,
        query: str,
        params: ExposedParams | None = None,
    ) -> list[WebSearchResult]:
        """Search the web for the given query using the search engine."""
        with hide_httpx_request_logs():
            proxy_engine = (
                self._proxy_engine
                if search_proxy_client_enabled
                and self._proxy_engine is not None
                and await self._proxy_routing_enabled()
                else None
            )
            via_proxy = proxy_engine is not None
            endpoint = (
                env_settings.search_proxy_base_url if via_proxy else self.endpoint
            )
            with (
                search_report.report_search(self._request_context),
                activity_record.search_request(
                    query,
                    params=params,
                    via_search_proxy=via_proxy,
                    endpoint=endpoint,
                    destination=self.endpoint if via_proxy else None,
                ),
            ):
                if proxy_engine is not None:
                    return await self._proxy_search(query, params, proxy_engine)
                return await self._legacy_search(query=query, params=params)

    async def _proxy_search(
        self,
        query: str,
        params: ExposedParams | None,
        engine: ProxyEngineType,
    ) -> list[WebSearchResult]:
        """Dispatch to the appropriate proxy path for the given engine."""
        if isinstance(engine, AgentEngineType):
            return await self._agent_proxy_search(query, params, engine)
        return await self._standard_proxy_search(query, params, engine)

    async def _standard_proxy_search(
        self,
        query: str,
        params: ExposedParams | None,
        engine: SearchEngineType,
    ) -> list[WebSearchResult]:
        """Merge deployment config with per-call params and dispatch via the proxy SDK."""
        if not isinstance(self.config, ExposableParamsConfig):
            raise TypeError(
                f"Standard proxy search requires ExposableParamsConfig, "
                f"got {type(self.config).__name__}"
            )
        overrides = (
            params.model_dump(by_alias=True, exclude_none=True) if params else {}
        )
        request = self.config.merge(overrides, query=query)
        invocation = request.model_dump(by_alias=False, exclude_none=True)
        invocation.pop("engine", None)
        invocation.pop("query", None)
        async with open_search_proxy_client(
            timeout=self._standard_proxy_client_timeout,
            context=self._request_context,
        ) as client:
            response = await client.search.search(
                query=query,
                engine=engine.value,
                **invocation,
            )
        activity_record.note_response_received()
        results = map_search_response(response)
        return await self._postprocess_results(results)

    async def _agent_proxy_search(
        self,
        query: str,
        params: ExposedParams | None,
        engine: AgentEngineType,
    ) -> list[WebSearchResult]:
        """Dispatch a grounded agent search via the proxy SDK and parse the answer."""
        invocation = self._agent_proxy_invocation(engine, params)
        async with open_search_proxy_client(
            timeout=float(self.config.timeout),
            context=self._request_context,
        ) as client:
            response = await client.agent_search.search(
                query=query,
                engine=engine.value,
                **invocation,
            )
        activity_record.note_response_received()
        results = await self._parse_agent_answer(
            agent_answer_text(response),
            agent_citations(response),
        )
        return await self._postprocess_results(results)

    async def _parse_agent_answer(
        self,
        answer: str,
        citations: Sequence[AnswerSpanCitation],
    ) -> list[WebSearchResult]:
        """Turn an agent answer into results.

        Parses only the answer text. Engines whose provider cites its sources
        alongside the answer override this, as Bing does.
        """
        return await map_agent_answer(answer, self.response_parsers)

    def _agent_proxy_invocation(
        self,
        engine: AgentEngineType,
        params: ExposedParams | None,
    ) -> dict[str, Any]:
        """Collect the config fields accepted by the agent proxy call for ``engine``.

        Exposable knobs contribute their admin ``value``; per-call ``params``
        chosen by the LLM win over the deployment defaults.
        """
        core_config_cls = ENGINE_NAME_TO_CONFIG[engine.value]
        invocation: dict[str, Any] = {}
        for field_name in core_config_cls.model_fields:
            if field_name in _AGENT_PROXY_EXCLUDED_FIELDS:
                continue
            if not hasattr(self.config, field_name):
                continue
            value = resolve_exposable_value(getattr(self.config, field_name))
            # Empty values fall through to the SDK/server defaults.
            if value is None or value == "":
                continue
            invocation[field_name] = value
        if params is not None:
            invocation.update(params.model_dump(exclude_none=True))
        return invocation

    async def _postprocess_results(
        self,
        results: list[WebSearchResult],
    ) -> list[WebSearchResult]:
        """Hook for engine-specific result shaping shared by proxy and legacy paths."""
        return results

    @abstractmethod
    async def _legacy_search(
        self,
        query: str,
        params: ExposedParams | None,
    ) -> list[WebSearchResult]:
        """Search the web directly without the search proxy."""
