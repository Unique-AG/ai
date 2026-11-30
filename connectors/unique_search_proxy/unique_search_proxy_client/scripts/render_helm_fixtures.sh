#!/usr/bin/env bash
# render_helm_fixtures.sh — render helm-chart fixtures with helm template.
#
# Usage (from unique_search_proxy_client/):
#   scripts/render_helm_fixtures.sh
#   scripts/render_helm_fixtures.sh --check   # fail if render errors
#
# Prerequisites: helm (logged in to ghcr.io for base chart dependency)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLIENT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
CHART_DIR="${CLIENT_ROOT}/deploy/helm-chart"
FIXTURES_DIR="${CHART_DIR}/fixtures"
OUT_DIR="${CLIENT_ROOT}/.helm-render"

CHECK=false
if [[ "${1:-}" == "--check" ]]; then
  CHECK=true
fi

if ! command -v helm >/dev/null 2>&1; then
  echo "Error: helm is required (brew install helm)." >&2
  exit 1
fi

helm dependency build "${CHART_DIR}" >/dev/null

mkdir -p "${OUT_DIR}"
failed=0

shopt -s nullglob
for fixture in "${FIXTURES_DIR}"/values-*.yaml; do
  name="$(basename "${fixture}" .yaml)"
  out="${OUT_DIR}/${name}.yaml"
  echo "Rendering ${name}..."
  if helm template search-proxy "${CHART_DIR}" \
    -f "${CHART_DIR}/values.yaml" \
    -f "${fixture}" \
    --namespace search-proxy \
    --api-versions cilium.io/v2 \
    --api-versions cilium.io/v2/CiliumNetworkPolicy \
    --api-versions cilium.io/v2/CiliumClusterwideNetworkPolicy \
    > "${out}"; then
    echo "  -> ${out}"
  else
    echo "  FAILED: ${fixture}" >&2
    failed=$((failed + 1))
  fi
done

if [[ ${failed} -gt 0 ]]; then
  echo "Error: ${failed} fixture(s) failed to render." >&2
  exit 1
fi

# Safe defaults: the policy renders from values.yaml alone, and the guard blocks disabling it.
render_defaults() {
  helm template search-proxy "${CHART_DIR}" \
    -f "${CHART_DIR}/values.yaml" \
    --namespace search-proxy \
    --api-versions cilium.io/v2 \
    "$@"
}
policy="$(render_defaults)"
for expected in "k8s:app.kubernetes.io/name: assistants-core" "k8s:io.kubernetes.pod.namespace: chat" "k8s:io.kubernetes.pod.namespace: system"; do
  if ! grep -qF "${expected}" <<<"${policy}"; then
    echo "Error: default policy is missing '${expected}'." >&2
    exit 1
  fi
done
err="$(render_defaults --set networkPolicy.enabled=false 2>&1 >/dev/null || true)"
if ! grep -qF "networkPolicy is off" <<<"${err}"; then
  echo "Error: networkPolicy.enabled=false did not trip the guard." >&2
  exit 1
fi
if render_defaults --set networkPolicy.enabled=false --set-string networkPolicy.allowDisabled=true >/dev/null 2>&1; then
  echo "Error: a string allowDisabled passed the schema." >&2
  exit 1
fi
render_defaults --set networkPolicy.enabled=false --set networkPolicy.allowDisabled=true >/dev/null

# Strict mode drops the world egress rule but keeps the proxy rule; it needs a proxy.
if grep -qF "toEntities" "${OUT_DIR}/values-proxy-strict.yaml" || ! grep -qF 'matchName: "proxy.corp.example"' "${OUT_DIR}/values-proxy-strict.yaml"; then
  echo "Error: strict fixture must drop world egress and keep the proxy rule." >&2
  exit 1
fi
if ! grep -qF "toEntities" <<<"${policy}"; then
  echo "Error: default policy is missing the world egress rule." >&2
  exit 1
fi
err="$(render_defaults --set networkPolicy.baseline.egress.worldHttp.enabled=false 2>&1 >/dev/null || true)"
if ! grep -qF "worldHttp.enabled=false needs" <<<"${err}"; then
  echo "Error: worldHttp.enabled=false without a proxy did not trip the guard." >&2
  exit 1
fi

# A configured proxy gets its own egress rule: FQDN from the fixture, /32 CIDR for an IPv4 host.
if ! grep -qF 'matchName: "proxy.corp.example"' "${OUT_DIR}/values-proxy-enabled.yaml" \
  || ! grep -qF 'port: "3128"' "${OUT_DIR}/values-proxy-enabled.yaml"; then
  echo "Error: proxy fixture is missing its egress rule." >&2
  exit 1
fi
for bad in "999.1.1.1" "fd00::1" "http://proxy.corp:3128" "10.0.0.0/8"; do
  if render_defaults --set-string "httpClient.connection.proxyHost=${bad}" --set httpClient.connection.proxyPort=3128 >/dev/null 2>&1; then
    echo "Error: proxyHost '${bad}' rendered instead of failing." >&2
    exit 1
  fi
done
if render_defaults --set httpClient.connection.proxyHost=proxy.corp --set httpClient.connection.proxyPort=70000 >/dev/null 2>&1; then
  echo "Error: proxyPort 70000 rendered instead of failing." >&2
  exit 1
fi
if ! render_defaults --set httpClient.connection.proxyHost=10.1.2.3 --set httpClient.connection.proxyPort=3128 | grep -qF '"10.1.2.3/32"'; then
  echo "Error: an IPv4 proxy host did not render a /32 toCIDR rule." >&2
  exit 1
fi

# Hooks: each enabled service gets its env, egress rule and secret; the chart
# refuses to render when a service is incomplete, pins a contract this release
# does not send, or a required hook point is not covered.
single="${OUT_DIR}/values-hooks-single.yaml"
multiple="${OUT_DIR}/values-hooks-multiple.yaml"
for expected in 'matchName: "guard.corp.example"' 'name: HOOKS_REQUIRE' 'name: HOOKS_SERVICES' 'name: HOOKS_API_KEY_GUARD'; do
  if ! grep -qF "${expected}" "${single}"; then
    echo "Error: single hook fixture is missing '${expected}'." >&2
    exit 1
  fi
done
for expected in 'matchName: "denylist.corp.example"' 'port: "8080"' 'matchName: "policy.corp.example"' 'name: HOOKS_API_KEY_CRAWL_POLICY'; do
  if ! grep -qF "${expected}" "${multiple}"; then
    echo "Error: multiple hooks fixture is missing '${expected}'." >&2
    exit 1
  fi
done
# A disabled service is left out entirely, and no secret reference reaches HOOKS_SERVICES.
if grep -qF "retired" "${multiple}" || grep -qF "HOOKS_API_KEY_GUARD" "${multiple}"; then
  echo "Error: multiple hooks fixture rendered a disabled service or an unneeded key." >&2
  exit 1
fi
if grep -F -A1 "name: HOOKS_SERVICES" "${multiple}" | grep -qF "fromSecret"; then
  echo "Error: HOOKS_SERVICES carries a secret reference." >&2
  exit 1
fi
if grep -qF "HOOKS_" <<<"${policy}"; then
  echo "Error: default render sets hook env vars without any hook configured." >&2
  exit 1
fi
hook_fixture="${FIXTURES_DIR}/values-hooks-single.yaml"
expect_hook_failure() {
  local expected="$1"
  shift
  local err
  err="$(render_defaults -f "${hook_fixture}" "$@" 2>&1 >/dev/null || true)"
  if ! grep -qF "${expected}" <<<"${err}"; then
    echo "Error: hooks guard did not fail with '${expected}' for: $*" >&2
    echo "${err}" | tail -3 >&2
    exit 1
  fi
}
expect_hook_failure "may be incompatible and need an upgrade" --set-string hooks.services.guard.contract=1.0
expect_hook_failure "may be incompatible and need an upgrade" --set-string hooks.services.guard.contract=1.999
expect_hook_failure "no longer sends hook contract version 0" --set-string hooks.services.guard.contract=0.1
expect_hook_failure "contract" --set-string hooks.services.guard.contract=latest
expect_hook_failure "no enabled hook service covers it" --set hooks.services.guard.enabled=false
expect_hook_failure "no enabled hook service covers it" --set 'hooks.require={search.before_request,crawl.before_request}'
expect_hook_failure "no enabled hook service covers it" --set 'hooks.services.guard.hookPoints={agent_search.before_request}'
expect_hook_failure "auth" --set hooks.services.guard.auth=null
expect_hook_failure "auth.apiKey is required" --set-json 'hooks.services.guard.auth={"type":"apiKey"}'
expect_hook_failure "auth.scope is required" --set-json 'hooks.services.guard.auth={"type":"azureWorkloadIdentity"}'
expect_hook_failure "auth.audience is required" --set-json 'hooks.services.guard.auth={"type":"gcpWorkloadIdentity"}'
expect_hook_failure "hookPoints" --set 'hooks.services.guard.hookPoints={search.after_response}'
# A field of another auth type is refused, as the proxy would refuse it at startup.
expect_hook_failure "auth" --set-json 'hooks.services.guard.auth={"type":"none","scope":"api://x/.default"}'
expect_hook_failure "auth" --set-json 'hooks.services.guard.auth={"type":"azureWorkloadIdentity","scope":"api://x/.default","header":"X-Api-Key"}'
# Credentials are not sent over http unless the service opts in.
expect_hook_failure "must use https when the service is sent credentials" --set-string hooks.services.guard.apiUrl=http://guard.corp.example/hooks
render_defaults -f "${hook_fixture}" --set-string hooks.services.guard.apiUrl=http://guard.corp.example/hooks --set hooks.services.guard.allowInsecureHttp=true >/dev/null
expect_hook_failure "apiUrl" --set-string hooks.services.guard.apiUrl=guard.corp.example/hooks
expect_hook_failure "must be an http(s) URL with a host" --set-string hooks.services.guard.apiUrl=https://:443/hooks
expect_hook_failure "must not contain credentials" --set-string hooks.services.guard.apiUrl=https://user:secret@guard.corp.example/hooks
# The scheme is not case-sensitive, as in the proxy.
render_defaults -f "${hook_fixture}" --set-string hooks.services.guard.apiUrl=HTTPS://guard.corp.example/hooks >/dev/null
# Requiring a hook point without any service refuses the render too.
err="$(render_defaults --set 'hooks.require={search.before_request}' 2>&1 >/dev/null || true)"
if ! grep -qF "no enabled hook service covers it" <<<"${err}"; then
  echo "Error: hooks.require without services did not trip the guard." >&2
  exit 1
fi

if [[ "${CHECK}" == "true" ]]; then
  echo "All fixtures rendered successfully."
fi
