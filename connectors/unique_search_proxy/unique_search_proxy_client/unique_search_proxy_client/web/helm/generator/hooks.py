"""Helm wiring of the ``hooks`` values block.

Hook services are a map the operator fills in, so this is written as templates
that loop over ``.Values.hooks.services`` instead of being derived field by
field like the other settings groups. Only what the chart must agree on with
the code is filled in here: the hook contracts this release sends, the hook
points and the auth types.
"""

from __future__ import annotations

from typing import Any, get_args

from unique_search_proxy_core.hooks import HookPoint
from unique_search_proxy_core.hooks.contract import supported_contracts

from unique_search_proxy_client.web.settings.hooks import (
    HOOK_AUTH_MODELS,
    HOOKS_ENV_PREFIX,
)

HOOKS_GUARD_TEMPLATE = "searchProxy.hooks.guard"
_ENABLED_SERVICES = 'include "searchProxy.hooks.enabledServices" {root} | fromJson'

HOOKS_HAS_SERVICES_CHECK = f"({_ENABLED_SERVICES.format(root='.')})"
"""Truthy in a template when at least one hook service is enabled."""


def hook_auth_types() -> list[str]:
    """List the ``auth.type`` values the proxy accepts.

    Returns:
        (list[str]): The discriminator of each auth settings model, in order.
    """
    return [
        str(get_args(model.model_fields["type"].annotation)[0])
        for model in HOOK_AUTH_MODELS
    ]


def _hook_points() -> list[str]:
    return [point.value for point in HookPoint]


def _go_list(values: list[str]) -> str:
    return "list " + " ".join(f'"{value}"' for value in values)


def emit_hooks_env(*, hooks: bool) -> list[str]:
    """Emit the env vars of the hook settings.

    Args:
        hooks (bool): True for the Helm-hook (job) env block, whose root context
            is ``.ctx``; False for the deployment env block.

    Returns:
        (list[str]): Template lines setting ``HOOKS_REQUIRE``, ``HOOKS_SERVICES``
            and one ``HOOKS_API_KEY_<NAME>`` per service with an API key. They
            render nothing when no hook is configured.
    """
    root = ".ctx" if hooks else "."
    values = ".ctx.Values" if hooks else ".Values"
    return [
        f"{{{{- $hookServices := {_ENABLED_SERVICES.format(root=root)} }}}}",
        f"{{{{- $hooksRequire := ({values}.hooks | default dict).require "
        "| default list }}",
        "{{- if or $hookServices $hooksRequire }}",
        f"- name: {HOOKS_ENV_PREFIX}REQUIRE",
        "  value: {{ $hooksRequire | toJson | quote }}",
        f"- name: {HOOKS_ENV_PREFIX}SERVICES",
        f'  value: {{{{ include "searchProxy.hooks.servicesEnv" {root} | quote }}}}',
        "{{- range $name, $service := $hookServices }}",
        '{{- if eq (dig "auth" "type" "" $service) "apiKey" }}',
        '{{ include "base.valueSource.env" (dict "name" '
        f'(printf "{HOOKS_ENV_PREFIX}API_KEY_%s" ($name | upper | replace "-" "_")) '
        f'"src" $service.auth.apiKey "ctx" {"$.ctx" if hooks else "$"}) }}}}',
        "{{- end }}",
        "{{- end }}",
        "{{- end }}",
    ]


def emit_hooks_egress() -> list[str]:
    """Emit the egress rules of the hook services.

    Returns:
        (list[str]): Template lines rendering one Cilium rule per enabled
            service, for the host and port of its ``apiUrl``.
    """
    return [
        f"{{{{- range $name, $service := ({_ENABLED_SERVICES.format(root='.')}) }}}}",
        '{{- $parsed := urlParse (required (printf "hooks.services.%s.apiUrl is '
        'required." $name) $service.apiUrl) }}',
        '{{- $hostParts := $parsed.host | splitList ":" }}',
        "{{- $host := first $hostParts }}",
        '{{- $port := "443" }}',
        '{{- if eq (lower $parsed.scheme) "http" }}{{- $port = "80" }}{{- end }}',
        "{{- if gt (len $hostParts) 1 }}{{- $port = last $hostParts }}{{- end }}",
        "- toFQDNs:",
        "  - matchName: {{ $host | quote }}",
        "  toPorts:",
        "  - ports:",
        "    - port: {{ $port | quote }}",
        "      protocol: TCP",
        "{{- end }}",
    ]


def emit_hooks_secret_provider() -> list[str]:
    """Emit the secret-provider collection of the hook services' API keys.

    Returns:
        (list[str]): Template lines registering the ``auth.apiKey`` reference of
            each enabled service that has one.
    """
    return [
        "{{- range $name, $service := "
        f"({_ENABLED_SERVICES.format(root='.ctx')}) -}}}}",
        '{{- if eq (dig "auth" "type" "" $service) "apiKey" -}}',
        '{{ include "base.conn.secretProvider.fields" (dict "extByVault" '
        '$.extByVault "fields" (list $service.auth.apiKey)) }}',
        "{{- end -}}",
        "{{- end -}}",
    ]


_HELPERS = r"""{{- /* Enabled hook services by name, as JSON. */ -}}
{{- define "searchProxy.hooks.enabledServices" -}}
{{- $out := dict -}}
{{- range $name, $service := ((.Values.hooks | default dict).services | default dict) -}}
{{- if and $service (ne (toString (get $service "enabled")) "false") -}}
{{- $_ := set $out $name $service -}}
{{- end -}}
{{- end -}}
{{- $out | toJson -}}
{{- end -}}

{{- /* HOOKS_SERVICES: the enabled services without their secret references. */ -}}
{{- define "searchProxy.hooks.servicesEnv" -}}
{{- $out := dict -}}
{{- range $name, $service := (include "searchProxy.hooks.enabledServices" . | fromJson) -}}
{{- $clean := omit $service "enabled" -}}
{{- if $service.auth -}}{{- $_ := set $clean "auth" (omit $service.auth "apiKey") -}}{{- end -}}
{{- $_ := set $out $name $clean -}}
{{- end -}}
{{- $out | toJson -}}
{{- end -}}

{{- /*
Render guard, included from templates/guards.yaml. Fails unless every enabled
hook service is complete and pins the hook contract this release sends, and
every hook point in hooks.require is covered by an enabled service.
*/ -}}
{{- define "searchProxy.hooks.guard" -}}
{{- $supported := dict @@SUPPORTED@@ -}}
{{- $current := "@@CURRENT@@" -}}
{{- $hookPoints := @@HOOK_POINTS@@ -}}
{{- $authTypes := @@AUTH_TYPES@@ -}}
{{- $covered := dict -}}
{{- range $name, $service := (include "searchProxy.hooks.enabledServices" . | fromJson) -}}
{{- $at := printf "hooks.services.%s" $name -}}
{{- if not (regexMatch "^[a-z][a-z0-9]*(-[a-z0-9]+)*$" $name) -}}
{{- fail (printf "search-proxy: %s: a hook service name must be lowercase words joined by '-'." $at) -}}
{{- end -}}
{{- if not $service.apiUrl -}}
{{- fail (printf "search-proxy: %s.apiUrl is required." $at) -}}
{{- end -}}
{{- $url := urlParse (toString $service.apiUrl) -}}
{{- $scheme := lower (toString $url.scheme) -}}
{{- if or (not (has $scheme (list "http" "https"))) (not $url.hostname) -}}
{{- fail (printf "search-proxy: %s.apiUrl must be an http(s) URL with a host." $at) -}}
{{- end -}}
{{- if $url.userinfo -}}
{{- fail (printf "search-proxy: %s.apiUrl must not contain credentials; use %s.auth." $at $at) -}}
{{- end -}}
{{- if not $service.hookPoints -}}
{{- fail (printf "search-proxy: %s.hookPoints must list at least one hook point (%s)." $at (join ", " $hookPoints)) -}}
{{- end -}}
{{- range $point := $service.hookPoints -}}
{{- if not (has $point $hookPoints) -}}
{{- fail (printf "search-proxy: %s.hookPoints has the unknown hook point '%s' (known: %s)." $at $point (join ", " $hookPoints)) -}}
{{- end -}}
{{- $_ := set $covered $point true -}}
{{- end -}}
{{- $authType := dig "auth" "type" "" $service -}}
{{- if not (has $authType $authTypes) -}}
{{- fail (printf "search-proxy: %s.auth.type must be one of: %s. Use 'none' to send no credentials." $at (join ", " $authTypes)) -}}
{{- end -}}
{{- if and (eq $authType "apiKey") (not $service.auth.apiKey) -}}
{{- fail (printf "search-proxy: %s.auth.apiKey is required when auth.type is apiKey (fromSecret or fromSecretProvider)." $at) -}}
{{- end -}}
{{- if and (eq $authType "azureWorkloadIdentity") (not $service.auth.scope) -}}
{{- fail (printf "search-proxy: %s.auth.scope is required when auth.type is azureWorkloadIdentity." $at) -}}
{{- end -}}
{{- if and (eq $authType "gcpWorkloadIdentity") (not $service.auth.audience) -}}
{{- fail (printf "search-proxy: %s.auth.audience is required when auth.type is gcpWorkloadIdentity." $at) -}}
{{- end -}}
{{- if and (ne $authType "none") (ne $scheme "https") (ne (toString (get $service "allowInsecureHttp")) "true") -}}
{{- fail (printf "search-proxy: %s.apiUrl must use https when the service is sent credentials (auth.type %s). Set %s.allowInsecureHttp to true to send them over http on a trusted network." $at $authType $at) -}}
{{- end -}}
{{- if not $service.contract -}}
{{- fail (printf "search-proxy: %s.contract is required: pin the hook contract the service was built against, such as '%s'." $at $current) -}}
{{- end -}}
{{- $pinned := toString $service.contract -}}
{{- if not (regexMatch "^[0-9]+\\.[0-9]+$" $pinned) -}}
{{- fail (printf "search-proxy: %s.contract must be a quoted <version>.<revision> such as '%s', got '%s'." $at $current $pinned) -}}
{{- end -}}
{{- $version := index (splitList "." $pinned) 0 -}}
{{- if not (hasKey $supported $version) -}}
{{- fail (printf "search-proxy: %s.contract is '%s', but this release no longer sends hook contract version %s (supported: %s). Upgrade the hook service to a supported contract, then pin it." $at $pinned $version (keys $supported | sortAlpha | join ", ")) -}}
{{- end -}}
{{- $sent := printf "%s.%v" $version (get $supported $version) -}}
{{- if ne $pinned $sent -}}
{{- fail (printf "search-proxy: %s.contract is '%s', but this release sends hook contract '%s'. The hook service may be incompatible and need an upgrade: check it against contract %s, then set %s.contract to '%s'." $at $pinned $sent $sent $at $sent) -}}
{{- end -}}
{{- end -}}
{{- range $point := ((.Values.hooks | default dict).require | default list) -}}
{{- if not (has $point $hookPoints) -}}
{{- fail (printf "search-proxy: hooks.require has the unknown hook point '%s' (known: %s)." $point (join ", " $hookPoints)) -}}
{{- end -}}
{{- if not (hasKey $covered $point) -}}
{{- fail (printf "search-proxy: hooks.require lists '%s' but no enabled hook service covers it. Add it to a service's hookPoints, or remove it from hooks.require to serve it without a hook." $point) -}}
{{- end -}}
{{- end -}}
{{- end -}}
"""


def emit_hooks_defines() -> list[str]:
    """Emit the helper templates and the render guard of the hooks block.

    Returns:
        (list[str]): Template lines with the supported contracts, hook points
            and auth types of this release filled in.
    """
    contracts = supported_contracts()
    supported = " ".join(
        f'"{version}" {contract.revision}'
        for version, contract in sorted(contracts.items())
    )
    return (
        _HELPERS.replace("@@SUPPORTED@@", supported)
        .replace("@@CURRENT@@", contracts[max(contracts)].id)
        .replace("@@HOOK_POINTS@@", _go_list(_hook_points()))
        .replace("@@AUTH_TYPES@@", _go_list(hook_auth_types()))
        .rstrip("\n")
        .split("\n")
    )


# Fields each auth type takes besides ``type``. The proxy rejects any other
# field, so the schema must too, or a value file could pass Helm and then stop
# the pod from starting.
_AUTH_FIELDS: dict[str, dict[str, dict[str, Any]]] = {
    "none": {},
    "apiKey": {
        "apiKey": {
            "$ref": "#/$defs/valueSourceSensitive",
            "description": "The key, as a secret reference. Required.",
        },
        "header": {
            "type": "string",
            "description": (
                "Header the key is sent in, as is. Unset sends "
                "'Authorization: Bearer <key>'."
            ),
        },
    },
    "azureWorkloadIdentity": {
        "scope": {
            "type": "string",
            "description": "Scope the token is requested for. Required.",
        },
    },
    "gcpWorkloadIdentity": {
        "audience": {
            "type": "string",
            "description": "Audience the ID token is issued for. Required.",
        },
    },
}


def _auth_schema() -> dict[str, Any]:
    auth_types = hook_auth_types()
    if set(auth_types) != set(_AUTH_FIELDS):
        msg = f"_AUTH_FIELDS must describe exactly the auth types {auth_types}"
        raise ValueError(msg)
    return {
        "type": "object",
        "required": ["type"],
        "properties": {"type": {"type": "string", "enum": auth_types}},
        "oneOf": [
            {
                "additionalProperties": False,
                "properties": {"type": {"const": auth_type}, **_AUTH_FIELDS[auth_type]},
            }
            for auth_type in auth_types
        ],
    }


def hooks_schema() -> dict[str, Any]:
    """Build the JSON Schema of the chart's ``hooks`` values block.

    Returns:
        (dict[str, Any]): The schema, allowing per auth type only the fields the
            proxy accepts for it.
    """
    hook_point = {"type": "string", "enum": _hook_points()}
    service = {
        "type": "object",
        "additionalProperties": False,
        "required": ["apiUrl", "contract", "auth", "hookPoints"],
        "properties": {
            "enabled": {"type": "boolean", "default": True},
            "apiUrl": {
                "type": "string",
                "format": "uri",
                "description": "Full URL the proxy POSTs hook requests to.",
            },
            "contract": {
                "type": "string",
                "pattern": "^[0-9]+\\.[0-9]+$",
                "description": (
                    "Hook contract the service was built against, quoted, "
                    'e.g. "1.1". Must equal the contract this release sends.'
                ),
            },
            "auth": _auth_schema(),
            "hookPoints": {"type": "array", "minItems": 1, "items": hook_point},
            "stage": {"type": "integer", "minimum": 1, "default": 1},
            "timeoutSeconds": {"type": "number", "exclusiveMinimum": 0, "default": 5},
            "verifyContract": {"type": "boolean", "default": True},
            "allowInsecureHttp": {
                "type": "boolean",
                "default": False,
                "description": (
                    "Allow an http:// apiUrl for a service that is sent "
                    "credentials. Only for a trusted network."
                ),
            },
        },
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "description": (
            "Hook services asked before a request is served. Maps to the "
            f"{HOOKS_ENV_PREFIX}* env vars."
        ),
        "properties": {
            "require": {
                "type": "array",
                "items": hook_point,
                "description": (
                    "Hook points that must be covered by an enabled service."
                ),
            },
            "services": {
                "type": "object",
                "description": "Hook services by name.",
                "additionalProperties": service,
            },
        },
    }
