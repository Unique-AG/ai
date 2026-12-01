"""Settings of hook services: services the proxy asks before it serves a request.

Operators declare any number of hook services by name; nothing here is specific
to one hook. ``HOOKS_SERVICES`` is a JSON object, ``HOOKS_REQUIRE`` a JSON list,
and each service's API key comes from its own ``HOOKS_API_KEY_<NAME>`` variable
so that no secret sits inside the JSON.
"""

from __future__ import annotations

import re
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel
from pydantic_settings import BaseSettings, SettingsConfigDict
from unique_search_proxy_core.hooks import HookPoint

from unique_search_proxy_client.web.helm.metadata import helm_settings
from unique_search_proxy_client.web.settings.base import get_settings

HOOKS_ENV_PREFIX = "HOOKS_"

_SERVICE_NAME_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")

# Unknown keys are rejected, so a typo cannot silently switch a setting off.
_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class NoHookAuth(BaseModel):
    """The proxy sends no credentials; the network restricts who reaches the hook."""

    model_config = _config

    type: Literal["none"]


class ApiKeyHookAuth(BaseModel):
    """A static key, read from ``HOOKS_API_KEY_<NAME>``."""

    model_config = _config

    type: Literal["apiKey"]
    header: str | None = Field(
        default=None,
        description=(
            "Header the key is sent in, as is. Unset sends "
            "'Authorization: Bearer <key>'."
        ),
    )


class AzureWorkloadIdentityHookAuth(BaseModel):
    """A token of the proxy pod's Azure identity, sent as a bearer token."""

    model_config = _config

    type: Literal["azureWorkloadIdentity"]
    scope: str = Field(
        min_length=1,
        description="Scope the token is requested for, e.g. api://<app-id>/.default.",
    )


class GcpWorkloadIdentityHookAuth(BaseModel):
    """An ID token of the proxy pod's Google identity, sent as a bearer token."""

    model_config = _config

    type: Literal["gcpWorkloadIdentity"]
    audience: str = Field(
        min_length=1,
        description="Audience the ID token is issued for, usually the hook's URL.",
    )


HookAuth = Annotated[
    NoHookAuth
    | ApiKeyHookAuth
    | AzureWorkloadIdentityHookAuth
    | GcpWorkloadIdentityHookAuth,
    Field(discriminator="type"),
]


HOOK_AUTH_MODELS: tuple[type[BaseModel], ...] = (
    NoHookAuth,
    ApiKeyHookAuth,
    AzureWorkloadIdentityHookAuth,
    GcpWorkloadIdentityHookAuth,
)


class HookServiceSettings(BaseModel):
    """One hook service: where it is, how to authenticate, when it is asked."""

    model_config = _config

    api_url: str = Field(
        min_length=1,
        description="Full URL the proxy POSTs hook requests to.",
    )
    contract: str = Field(
        description=(
            "Hook contract the service was built against, as "
            '"<version>.<revision>". Must equal the contract this release sends.'
        ),
    )
    auth: HookAuth = Field(
        description="How the proxy authenticates to the service. Always explicit.",
    )
    hook_points: list[HookPoint] = Field(
        min_length=1,
        description="Hook points the service is asked at.",
    )
    stage: int = Field(
        default=1,
        ge=1,
        description=(
            "When the service runs among the hooks of a hook point: services of "
            "the same stage run together, stages run in ascending order."
        ),
    )
    timeout_seconds: float = Field(
        default=5.0,
        gt=0,
        description="How long to wait for the service's decision on one request.",
    )
    verify_contract: bool = Field(
        default=True,
        description=(
            "Ask the service which contracts it implements (GET <apiUrl>/contract) "
            "at startup and periodically, and flag a mismatch."
        ),
    )
    enabled: bool = Field(
        default=True,
        description="Set false to switch the service off without removing it.",
    )
    allow_insecure_http: bool = Field(
        default=False,
        description=(
            "Allow an http:// URL for a service that is sent credentials. The "
            "credentials and the request then travel unencrypted; use it only "
            "on a trusted network, such as localhost or inside the cluster."
        ),
    )

    @model_validator(mode="after")
    def _check_api_url(self) -> HookServiceSettings:
        try:
            url = httpx.URL(self.api_url)
        except httpx.InvalidURL as exc:
            msg = "apiUrl is not a valid URL"
            raise ValueError(msg) from exc
        if url.scheme not in {"http", "https"} or not url.host:
            msg = "apiUrl must be an http(s) URL with a host"
            raise ValueError(msg)
        if url.userinfo:
            # httpx would send them as Basic auth, outside the auth settings and
            # the https rule below, and the URL is shown in the startup log.
            msg = "apiUrl must not contain credentials; use the auth setting"
            raise ValueError(msg)
        if (
            url.scheme != "https"
            and self.auth.type != "none"
            and not self.allow_insecure_http
        ):
            msg = (
                "apiUrl must use https when the service is sent credentials; "
                "set allowInsecureHttp to true to send them over http"
            )
            raise ValueError(msg)
        return self


@helm_settings(
    title="Hooks",
    # The chart's ``hooks`` block is a map of services, written by hand in
    # helm/generator/hooks.py instead of derived field by field.
    helm_key=None,
    kind="internal",
    egress=None,
    env_prefix=HOOKS_ENV_PREFIX,
)
class HooksSettings(BaseSettings):
    """The hook services of this deployment and the hook points they must cover."""

    model_config = SettingsConfigDict(env_prefix=HOOKS_ENV_PREFIX, extra="ignore")

    require: list[HookPoint] = Field(
        default_factory=list,
        description=(
            "Hook points that must be covered by an enabled service. The proxy "
            "refuses to start otherwise."
        ),
    )
    services: dict[str, HookServiceSettings] = Field(
        default_factory=dict,
        description="Hook services by name (lowercase words joined by '-').",
    )


def is_valid_service_name(name: str) -> bool:
    """Check a hook service name.

    Args:
        name (str): The key of the service under ``hooks.services``.

    Returns:
        (bool): Whether it is lowercase words joined by ``-``, which is what the
            API key env var name is derived from.
    """
    return _SERVICE_NAME_RE.match(name) is not None


def api_key_env_var(service_name: str) -> str:
    """Name the env var that holds a service's API key.

    Args:
        service_name (str): The key of the service under ``hooks.services``.

    Returns:
        (str): ``HOOKS_API_KEY_<NAME>``, e.g. ``HOOKS_API_KEY_CRAWL_POLICY`` for
            ``crawl-policy``.
    """
    return f"{HOOKS_ENV_PREFIX}API_KEY_{service_name.upper().replace('-', '_')}"


def get_hooks_settings() -> HooksSettings:
    """Load the hook settings from ``HOOKS_*`` env vars.

    Returns:
        (HooksSettings): The required hook points and the hook services.

    Raises:
        pydantic.ValidationError: A service is incomplete or has unknown keys.
    """
    return get_settings(HooksSettings, env_prefix=HOOKS_ENV_PREFIX)


hooks_settings: HooksSettings = get_hooks_settings()

__all__ = [
    "HOOK_AUTH_MODELS",
    "HOOKS_ENV_PREFIX",
    "ApiKeyHookAuth",
    "AzureWorkloadIdentityHookAuth",
    "GcpWorkloadIdentityHookAuth",
    "HookAuth",
    "HookServiceSettings",
    "HooksSettings",
    "NoHookAuth",
    "api_key_env_var",
    "get_hooks_settings",
    "hooks_settings",
    "is_valid_service_name",
]
