"""What a hook receives and what it must answer.

These models are the wire format between the proxy and a remote hook service,
so every change here is a change to a public contract. ``contract.py`` snapshots
their JSON Schema and the tests fail when a model drifts from its snapshot.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from pydantic.alias_generators import to_camel

from unique_search_proxy_core.context import RequestContext
from unique_search_proxy_core.hooks.events import HookPoint

# Unknown fields are ignored on both sides, so adding an optional field never
# breaks a hook service or a proxy built against an older revision.
_wire_config = ConfigDict(
    alias_generator=to_camel,
    populate_by_name=True,
    extra="ignore",
)


class HookContext(BaseModel):
    """Who the request is made for."""

    model_config = _wire_config

    company_id: str
    user_id: str
    chat_id: str

    @classmethod
    def from_request_context(cls, context: RequestContext) -> HookContext:
        return cls(
            company_id=context.company_id,
            user_id=context.user_id,
            chat_id=context.chat_id,
        )


class SearchHookPayload(BaseModel):
    """A search about to be sent to a search engine."""

    model_config = _wire_config

    query: str
    engine: str


class AgentSearchHookPayload(BaseModel):
    """A grounded search about to be sent to an agent engine."""

    model_config = _wire_config

    query: str
    engine: str


class CrawlHookPayload(BaseModel):
    """URLs about to be fetched by a crawler."""

    model_config = _wire_config

    urls: list[str]
    crawler: str


class _HookRequestBase(BaseModel):
    model_config = _wire_config

    contract_version: str = Field(
        description='Contract the request follows, as "<version>.<revision>".',
    )
    context: HookContext


class SearchBeforeRequest(_HookRequestBase):
    event: Literal[HookPoint.SEARCH_BEFORE_REQUEST]
    payload: SearchHookPayload


class AgentSearchBeforeRequest(_HookRequestBase):
    event: Literal[HookPoint.AGENT_SEARCH_BEFORE_REQUEST]
    payload: AgentSearchHookPayload


class CrawlBeforeRequest(_HookRequestBase):
    event: Literal[HookPoint.CRAWL_BEFORE_REQUEST]
    payload: CrawlHookPayload


HookRequest = SearchBeforeRequest | AgentSearchBeforeRequest | CrawlBeforeRequest
"""Any request a hook can receive; ``event`` tells which one it is."""

HookPayload = SearchHookPayload | AgentSearchHookPayload | CrawlHookPayload

HOOK_REQUEST_ADAPTER: TypeAdapter[HookRequest] = TypeAdapter(
    Annotated[HookRequest, Field(discriminator="event")],
)

_REQUEST_MODEL_BY_POINT: dict[HookPoint, type[_HookRequestBase]] = {
    HookPoint.SEARCH_BEFORE_REQUEST: SearchBeforeRequest,
    HookPoint.AGENT_SEARCH_BEFORE_REQUEST: AgentSearchBeforeRequest,
    HookPoint.CRAWL_BEFORE_REQUEST: CrawlBeforeRequest,
}


def build_hook_request(
    point: HookPoint,
    payload: HookPayload,
    *,
    context: RequestContext,
    contract_version: str,
) -> HookRequest:
    """Build the request for ``point``; the payload must be the one it expects."""
    model = _REQUEST_MODEL_BY_POINT[point]
    return model.model_validate(  # type: ignore[return-value]
        {
            "contract_version": contract_version,
            "event": point,
            "context": HookContext.from_request_context(context),
            "payload": payload,
        },
    )


class HookAction(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"


class HookResponse(BaseModel):
    """A hook's decision on one request."""

    model_config = _wire_config

    action: HookAction
    reason: str | None = Field(
        default=None,
        description=(
            "Why the request was blocked. Returned to the caller, never logged "
            "by the proxy."
        ),
    )
    categories: list[str] = Field(
        default_factory=list,
        description=(
            "Hook-defined labels for the kind of rule that matched, e.g. "
            "'prompt_injection'. Logged by the proxy, so never put request "
            "content in them."
        ),
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Free-form data about the decision. Not logged by the proxy.",
    )

    @classmethod
    def allow(cls) -> HookResponse:
        return cls(action=HookAction.ALLOW)

    @classmethod
    def block(
        cls,
        reason: str | None = None,
        *,
        categories: list[str] | None = None,
    ) -> HookResponse:
        return cls(
            action=HookAction.BLOCK,
            reason=reason,
            categories=categories or [],
        )

    @property
    def allowed(self) -> bool:
        return self.action is HookAction.ALLOW


class HookContractInfo(BaseModel):
    """What a hook service implements; served by its ``GET .../contract`` route."""

    model_config = _wire_config

    contracts: list[str] = Field(
        description='Contracts the service implements, each as "<version>.<revision>".',
    )
    hook_points: list[str] = Field(
        default_factory=list,
        description="Hook points the service handles.",
    )
