{{/*
GENERATED — do not edit. Regenerate with:
  uv run python scripts/generate_helm_config.py

Generated Helm wiring for every @helm_settings group (search providers plus
internal config such as httpClient and urlSafety): env injection, Cilium egress
rules and secret-provider collection. Implemented as overrides of the shared base
library extension hooks (base.externalService.*.ext).
*/}}
{{- define "base.externalService.env.ext" -}}
{{- if and .Values.googleSearch .Values.googleSearch.enabled }}
{{- if not .Values.googleSearch.connection.apiKey }}
{{- fail "googleSearch.connection.apiKey is required when googleSearch.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "GOOGLE_SEARCH_API_KEY" "src" .Values.googleSearch.connection.apiKey "ctx" .) }}
- name: GOOGLE_SEARCH_API_ENDPOINT
  value: {{ .Values.googleSearch.connection.apiEndpoint | quote }}
- name: GOOGLE_SEARCH_ENGINE_ID
  value: {{ required "googleSearch.connection.engineId is required when googleSearch.enabled is true. Set it in your environment overlay." .Values.googleSearch.connection.engineId | quote }}
{{- end }}
{{- if and .Values.braveSearch .Values.braveSearch.enabled }}
{{- if not .Values.braveSearch.connection.apiKey }}
{{- fail "braveSearch.connection.apiKey is required when braveSearch.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BRAVE_SEARCH_API_KEY" "src" .Values.braveSearch.connection.apiKey "ctx" .) }}
- name: BRAVE_SEARCH_API_ENDPOINT
  value: {{ .Values.braveSearch.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .Values.perplexitySearch .Values.perplexitySearch.enabled }}
{{- if not .Values.perplexitySearch.connection.apiKey }}
{{- fail "perplexitySearch.connection.apiKey is required when perplexitySearch.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "PERPLEXITY_SEARCH_API_KEY" "src" .Values.perplexitySearch.connection.apiKey "ctx" .) }}
- name: PERPLEXITY_SEARCH_API_ENDPOINT
  value: {{ .Values.perplexitySearch.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .Values.awsSearch .Values.awsSearch.enabled }}
- name: AWS_SEARCH_REGION
  value: {{ required "awsSearch.connection.region is required when awsSearch.enabled is true. Set it in your environment overlay." .Values.awsSearch.connection.region | quote }}
- name: AWS_SEARCH_API_ENDPOINT
  value: {{ required "awsSearch.connection.apiEndpoint is required when awsSearch.enabled is true. Set it in your environment overlay." .Values.awsSearch.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .Values.bingAgent .Values.bingAgent.enabled }}
{{- if not .Values.bingAgent.connection.endpoint }}
{{- fail "bingAgent.connection.endpoint is required when bingAgent.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BING_AGENT_ENDPOINT" "src" .Values.bingAgent.connection.endpoint "ctx" .) }}
{{- if not .Values.bingAgent.connection.bingResourceConnectionString }}
{{- fail "bingAgent.connection.bingResourceConnectionString is required when bingAgent.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BING_AGENT_BING_RESOURCE_CONNECTION_STRING" "src" .Values.bingAgent.connection.bingResourceConnectionString "ctx" .) }}
{{- if not .Values.bingAgent.connection.bingAgentModel }}
{{- fail "bingAgent.connection.bingAgentModel is required when bingAgent.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BING_AGENT_BING_AGENT_MODEL" "src" .Values.bingAgent.connection.bingAgentModel "ctx" .) }}
- name: BING_AGENT_AZURE_IDENTITY_CREDENTIAL_TYPE
  value: {{ .Values.bingAgent.connection.azureIdentityCredentialType | quote }}
- name: BING_AGENT_AZURE_IDENTITY_VALIDATE_TOKEN_URL
  value: {{ .Values.bingAgent.connection.azureIdentityValidateTokenUrl | quote }}
- name: BING_AGENT_USE_PRIVATE_ENDPOINT_TRANSPORT
  value: {{ .Values.bingAgent.connection.usePrivateEndpointTransport | quote }}
- name: BING_AGENT_CLEANUP_ON_START
  value: {{ .Values.bingAgent.connection.cleanupOnStart | quote }}
{{- end }}
{{- if and .Values.vertexaiAgent .Values.vertexaiAgent.enabled }}
- name: VERTEXAI_AGENT_CREDENTIAL_TYPE
  value: {{ .Values.vertexaiAgent.connection.credentialType | quote }}
{{- if .Values.vertexaiAgent.connection.serviceAccountCredentials }}
{{ include "base.valueSource.env" (dict "name" "VERTEXAI_AGENT_SERVICE_ACCOUNT_CREDENTIALS" "src" .Values.vertexaiAgent.connection.serviceAccountCredentials "ctx" .) }}
{{- end }}
- name: VERTEXAI_AGENT_SERVICE_ACCOUNT_SCOPES
  value: {{ .Values.vertexaiAgent.connection.serviceAccountScopes | toJson | quote }}
{{- end }}
{{- if and .Values.tavily .Values.tavily.enabled }}
{{- if not .Values.tavily.connection.apiKey }}
{{- fail "tavily.connection.apiKey is required when tavily.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "TAVILY_API_KEY" "src" .Values.tavily.connection.apiKey "ctx" .) }}
- name: TAVILY_API_ENDPOINT
  value: {{ .Values.tavily.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .Values.jina .Values.jina.enabled }}
{{- if not .Values.jina.connection.apiKey }}
{{- fail "jina.connection.apiKey is required when jina.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "JINA_API_KEY" "src" .Values.jina.connection.apiKey "ctx" .) }}
- name: JINA_DEPLOYMENT
  value: {{ .Values.jina.connection.deployment | quote }}
- name: JINA_API_DOMAIN
  value: {{ .Values.jina.connection.apiDomain | quote }}
{{- end }}
{{- if and .Values.firecrawl .Values.firecrawl.enabled }}
{{- if not .Values.firecrawl.connection.apiKey }}
{{- fail "firecrawl.connection.apiKey is required when firecrawl.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "FIRECRAWL_API_KEY" "src" .Values.firecrawl.connection.apiKey "ctx" .) }}
- name: FIRECRAWL_API_ENDPOINT
  value: {{ .Values.firecrawl.connection.apiEndpoint | quote }}
- name: FIRECRAWL_API_VERSION
  value: {{ .Values.firecrawl.connection.apiVersion | quote }}
- name: FIRECRAWL_ZERO_DATA_RETENTION
  value: {{ .Values.firecrawl.connection.zeroDataRetention | quote }}
{{- end }}
- name: HTTP_CLIENT_PROXY_AUTH_MODE
  value: {{ .Values.httpClient.connection.proxyAuthMode | quote }}
- name: HTTP_CLIENT_PROXY_PROTOCOL
  value: {{ .Values.httpClient.connection.proxyProtocol | quote }}
{{- if .Values.httpClient.connection.proxyHost }}
- name: HTTP_CLIENT_PROXY_HOST
  value: {{ .Values.httpClient.connection.proxyHost | quote }}
{{- end }}
{{- if .Values.httpClient.connection.proxyPort }}
- name: HTTP_CLIENT_PROXY_PORT
  value: {{ .Values.httpClient.connection.proxyPort | quote }}
{{- end }}
{{- if .Values.httpClient.connection.proxySslCaBundlePath }}
- name: HTTP_CLIENT_PROXY_SSL_CA_BUNDLE_PATH
  value: {{ .Values.httpClient.connection.proxySslCaBundlePath | quote }}
{{- end }}
{{- if .Values.httpClient.connection.proxyUsername }}
{{ include "base.valueSource.env" (dict "name" "HTTP_CLIENT_PROXY_USERNAME" "src" .Values.httpClient.connection.proxyUsername "ctx" .) }}
{{- end }}
{{- if .Values.httpClient.connection.proxyPassword }}
{{ include "base.valueSource.env" (dict "name" "HTTP_CLIENT_PROXY_PASSWORD" "src" .Values.httpClient.connection.proxyPassword "ctx" .) }}
{{- end }}
{{- if .Values.httpClient.connection.proxySslCertPath }}
- name: HTTP_CLIENT_PROXY_SSL_CERT_PATH
  value: {{ .Values.httpClient.connection.proxySslCertPath | quote }}
{{- end }}
{{- if .Values.httpClient.connection.proxySslKeyPath }}
- name: HTTP_CLIENT_PROXY_SSL_KEY_PATH
  value: {{ .Values.httpClient.connection.proxySslKeyPath | quote }}
{{- end }}
- name: HTTP_CLIENT_PROXY_USERNAME_SOURCE
  value: {{ .Values.httpClient.connection.proxyUsernameSource | quote }}
- name: HTTP_CLIENT_PROXY_USERNAME_METADATA_FIELD
  value: {{ .Values.httpClient.connection.proxyUsernameMetadataField | quote }}
- name: HTTP_CLIENT_PER_USER_PROXY_COMPANY_IDS
  value: {{ .Values.httpClient.connection.perUserProxyCompanyIds | toJson | quote }}
- name: HTTP_CLIENT_HTTP_CLIENT_CACHE_SIZE
  value: {{ .Values.httpClient.tuning.httpClientCacheSize | quote }}
- name: HTTP_CLIENT_POOL_TIMEOUT_SECONDS
  value: {{ .Values.httpClient.tuning.poolTimeoutSeconds | quote }}
- name: HTTP_CLIENT_MAX_CONNECTIONS
  value: {{ .Values.httpClient.tuning.maxConnections | quote }}
- name: HTTP_CLIENT_MAX_KEEPALIVE_CONNECTIONS
  value: {{ .Values.httpClient.tuning.maxKeepaliveConnections | quote }}
- name: HTTP_CLIENT_MAX_RESPONSE_KIB
  value: {{ .Values.httpClient.tuning.maxResponseKib | quote }}
- name: REQUEST_LIMITS_MAX_CRAWL_RESPONSE_KIB
  value: {{ .Values.requestLimits.crawl.maxCrawlResponseKib | quote }}
- name: REQUEST_LIMITS_MAX_URLS_PER_CRAWL
  value: {{ .Values.requestLimits.crawl.maxUrlsPerCrawl | quote }}
- name: REQUEST_LIMITS_MAX_URL_LENGTH
  value: {{ .Values.requestLimits.crawl.maxUrlLength | quote }}
- name: REQUEST_LIMITS_MAX_CONCURRENT_FETCHES
  value: {{ .Values.requestLimits.crawl.maxConcurrentFetches | quote }}
- name: REQUEST_LIMITS_MAX_CONCURRENT_CRAWLS
  value: {{ .Values.requestLimits.crawl.maxConcurrentCrawls | quote }}
- name: REQUEST_LIMITS_MAX_CONCURRENT_URL_CHECKS
  value: {{ .Values.requestLimits.crawl.maxConcurrentUrlChecks | quote }}
- name: REQUEST_LIMITS_MAX_TIMEOUT_SECONDS
  value: {{ .Values.requestLimits.timeouts.maxTimeoutSeconds | quote }}
- name: PDF_EXTRACTOR
  value: {{ .Values.pdfProcessing.connection.extractor | quote }}
- name: PDF_MAX_PDF_PAGES
  value: {{ .Values.pdfProcessing.connection.maxPdfPages | quote }}
- name: PDF_MAX_EXTRACTED_CHARS
  value: {{ .Values.pdfProcessing.connection.maxExtractedChars | quote }}
- name: PDF_EXTRACTION_TIMEOUT_SECONDS
  value: {{ .Values.pdfProcessing.connection.extractionTimeoutSeconds | quote }}
- name: PDF_MAX_EXTRACTION_MEMORY_MB
  value: {{ .Values.pdfProcessing.connection.maxExtractionMemoryMb | quote }}
- name: PDF_MAX_CONCURRENT_EXTRACTIONS
  value: {{ .Values.pdfProcessing.connection.maxConcurrentExtractions | quote }}
- name: URL_SAFETY_ENABLED
  value: {{ .Values.urlSafety.enabled | quote }}
- name: URL_SAFETY_RESOLVE_REDIRECTS
  value: {{ .Values.urlSafety.redirects.resolveRedirects | quote }}
- name: URL_SAFETY_ALLOWED_SCHEMES
  value: {{ .Values.urlSafety.network.allowedSchemes | toJson | quote }}
- name: URL_SAFETY_LOCALHOST_HOSTS
  value: {{ .Values.urlSafety.network.localhostHosts | toJson | quote }}
- name: URL_SAFETY_METADATA_HOSTS
  value: {{ .Values.urlSafety.network.metadataHosts | toJson | quote }}
- name: CUSTOM_WEB_SEARCH_API_TRUSTED_PRIVATE_HOSTS
  value: {{ .Values.urlSafety.network.customApiTrustedPrivateHosts | toJson | quote }}
- name: URL_SAFETY_CLUSTER_LOCAL_SUFFIX
  value: {{ .Values.urlSafety.network.clusterLocalSuffix | quote }}
- name: URL_SAFETY_SERVICE_SUFFIX
  value: {{ .Values.urlSafety.network.serviceSuffix | quote }}
- name: URL_SAFETY_MAX_REDIRECT_HOPS
  value: {{ .Values.urlSafety.redirects.maxRedirectHops | quote }}
- name: URL_SAFETY_REDIRECT_TIMEOUT_SECONDS
  value: {{ .Values.urlSafety.redirects.redirectTimeoutSeconds | quote }}
{{- $hookServices := include "searchProxy.hooks.enabledServices" . | fromJson }}
{{- $hooksRequire := (.Values.hooks | default dict).require | default list }}
{{- if or $hookServices $hooksRequire }}
- name: HOOKS_REQUIRE
  value: {{ $hooksRequire | toJson | quote }}
- name: HOOKS_SERVICES
  value: {{ include "searchProxy.hooks.servicesEnv" . | quote }}
{{- range $name, $service := $hookServices }}
{{- if eq (dig "auth" "type" "" $service) "apiKey" }}
{{ include "base.valueSource.env" (dict "name" (printf "HOOKS_API_KEY_%s" ($name | upper | replace "-" "_")) "src" $service.auth.apiKey "ctx" $) }}
{{- end }}
{{- end }}
{{- end }}
{{- end -}}

{{- define "base.externalService.hooks.env.ext" -}}
{{- if and .ctx.Values.googleSearch .ctx.Values.googleSearch.enabled }}
{{- if not .ctx.Values.googleSearch.connection.apiKey }}
{{- fail "googleSearch.connection.apiKey is required when googleSearch.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "GOOGLE_SEARCH_API_KEY" "src" .ctx.Values.googleSearch.connection.apiKey "ctx" .ctx) }}
- name: GOOGLE_SEARCH_API_ENDPOINT
  value: {{ .ctx.Values.googleSearch.connection.apiEndpoint | quote }}
- name: GOOGLE_SEARCH_ENGINE_ID
  value: {{ required "googleSearch.connection.engineId is required when googleSearch.enabled is true. Set it in your environment overlay." .ctx.Values.googleSearch.connection.engineId | quote }}
{{- end }}
{{- if and .ctx.Values.braveSearch .ctx.Values.braveSearch.enabled }}
{{- if not .ctx.Values.braveSearch.connection.apiKey }}
{{- fail "braveSearch.connection.apiKey is required when braveSearch.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BRAVE_SEARCH_API_KEY" "src" .ctx.Values.braveSearch.connection.apiKey "ctx" .ctx) }}
- name: BRAVE_SEARCH_API_ENDPOINT
  value: {{ .ctx.Values.braveSearch.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .ctx.Values.perplexitySearch .ctx.Values.perplexitySearch.enabled }}
{{- if not .ctx.Values.perplexitySearch.connection.apiKey }}
{{- fail "perplexitySearch.connection.apiKey is required when perplexitySearch.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "PERPLEXITY_SEARCH_API_KEY" "src" .ctx.Values.perplexitySearch.connection.apiKey "ctx" .ctx) }}
- name: PERPLEXITY_SEARCH_API_ENDPOINT
  value: {{ .ctx.Values.perplexitySearch.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .ctx.Values.awsSearch .ctx.Values.awsSearch.enabled }}
- name: AWS_SEARCH_REGION
  value: {{ required "awsSearch.connection.region is required when awsSearch.enabled is true. Set it in your environment overlay." .ctx.Values.awsSearch.connection.region | quote }}
- name: AWS_SEARCH_API_ENDPOINT
  value: {{ required "awsSearch.connection.apiEndpoint is required when awsSearch.enabled is true. Set it in your environment overlay." .ctx.Values.awsSearch.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .ctx.Values.bingAgent .ctx.Values.bingAgent.enabled }}
{{- if not .ctx.Values.bingAgent.connection.endpoint }}
{{- fail "bingAgent.connection.endpoint is required when bingAgent.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BING_AGENT_ENDPOINT" "src" .ctx.Values.bingAgent.connection.endpoint "ctx" .ctx) }}
{{- if not .ctx.Values.bingAgent.connection.bingResourceConnectionString }}
{{- fail "bingAgent.connection.bingResourceConnectionString is required when bingAgent.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BING_AGENT_BING_RESOURCE_CONNECTION_STRING" "src" .ctx.Values.bingAgent.connection.bingResourceConnectionString "ctx" .ctx) }}
{{- if not .ctx.Values.bingAgent.connection.bingAgentModel }}
{{- fail "bingAgent.connection.bingAgentModel is required when bingAgent.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "BING_AGENT_BING_AGENT_MODEL" "src" .ctx.Values.bingAgent.connection.bingAgentModel "ctx" .ctx) }}
- name: BING_AGENT_AZURE_IDENTITY_CREDENTIAL_TYPE
  value: {{ .ctx.Values.bingAgent.connection.azureIdentityCredentialType | quote }}
- name: BING_AGENT_AZURE_IDENTITY_VALIDATE_TOKEN_URL
  value: {{ .ctx.Values.bingAgent.connection.azureIdentityValidateTokenUrl | quote }}
- name: BING_AGENT_USE_PRIVATE_ENDPOINT_TRANSPORT
  value: {{ .ctx.Values.bingAgent.connection.usePrivateEndpointTransport | quote }}
- name: BING_AGENT_CLEANUP_ON_START
  value: {{ .ctx.Values.bingAgent.connection.cleanupOnStart | quote }}
{{- end }}
{{- if and .ctx.Values.vertexaiAgent .ctx.Values.vertexaiAgent.enabled }}
- name: VERTEXAI_AGENT_CREDENTIAL_TYPE
  value: {{ .ctx.Values.vertexaiAgent.connection.credentialType | quote }}
{{- if .ctx.Values.vertexaiAgent.connection.serviceAccountCredentials }}
{{ include "base.valueSource.env" (dict "name" "VERTEXAI_AGENT_SERVICE_ACCOUNT_CREDENTIALS" "src" .ctx.Values.vertexaiAgent.connection.serviceAccountCredentials "ctx" .ctx) }}
{{- end }}
- name: VERTEXAI_AGENT_SERVICE_ACCOUNT_SCOPES
  value: {{ .ctx.Values.vertexaiAgent.connection.serviceAccountScopes | toJson | quote }}
{{- end }}
{{- if and .ctx.Values.tavily .ctx.Values.tavily.enabled }}
{{- if not .ctx.Values.tavily.connection.apiKey }}
{{- fail "tavily.connection.apiKey is required when tavily.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "TAVILY_API_KEY" "src" .ctx.Values.tavily.connection.apiKey "ctx" .ctx) }}
- name: TAVILY_API_ENDPOINT
  value: {{ .ctx.Values.tavily.connection.apiEndpoint | quote }}
{{- end }}
{{- if and .ctx.Values.jina .ctx.Values.jina.enabled }}
{{- if not .ctx.Values.jina.connection.apiKey }}
{{- fail "jina.connection.apiKey is required when jina.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "JINA_API_KEY" "src" .ctx.Values.jina.connection.apiKey "ctx" .ctx) }}
- name: JINA_DEPLOYMENT
  value: {{ .ctx.Values.jina.connection.deployment | quote }}
- name: JINA_API_DOMAIN
  value: {{ .ctx.Values.jina.connection.apiDomain | quote }}
{{- end }}
{{- if and .ctx.Values.firecrawl .ctx.Values.firecrawl.enabled }}
{{- if not .ctx.Values.firecrawl.connection.apiKey }}
{{- fail "firecrawl.connection.apiKey is required when firecrawl.enabled is true. Set it in your environment overlay." }}
{{- end }}
{{ include "base.valueSource.env" (dict "name" "FIRECRAWL_API_KEY" "src" .ctx.Values.firecrawl.connection.apiKey "ctx" .ctx) }}
- name: FIRECRAWL_API_ENDPOINT
  value: {{ .ctx.Values.firecrawl.connection.apiEndpoint | quote }}
- name: FIRECRAWL_API_VERSION
  value: {{ .ctx.Values.firecrawl.connection.apiVersion | quote }}
- name: FIRECRAWL_ZERO_DATA_RETENTION
  value: {{ .ctx.Values.firecrawl.connection.zeroDataRetention | quote }}
{{- end }}
- name: HTTP_CLIENT_PROXY_AUTH_MODE
  value: {{ .ctx.Values.httpClient.connection.proxyAuthMode | quote }}
- name: HTTP_CLIENT_PROXY_PROTOCOL
  value: {{ .ctx.Values.httpClient.connection.proxyProtocol | quote }}
{{- if .ctx.Values.httpClient.connection.proxyHost }}
- name: HTTP_CLIENT_PROXY_HOST
  value: {{ .ctx.Values.httpClient.connection.proxyHost | quote }}
{{- end }}
{{- if .ctx.Values.httpClient.connection.proxyPort }}
- name: HTTP_CLIENT_PROXY_PORT
  value: {{ .ctx.Values.httpClient.connection.proxyPort | quote }}
{{- end }}
{{- if .ctx.Values.httpClient.connection.proxySslCaBundlePath }}
- name: HTTP_CLIENT_PROXY_SSL_CA_BUNDLE_PATH
  value: {{ .ctx.Values.httpClient.connection.proxySslCaBundlePath | quote }}
{{- end }}
{{- if .ctx.Values.httpClient.connection.proxyUsername }}
{{ include "base.valueSource.env" (dict "name" "HTTP_CLIENT_PROXY_USERNAME" "src" .ctx.Values.httpClient.connection.proxyUsername "ctx" .ctx) }}
{{- end }}
{{- if .ctx.Values.httpClient.connection.proxyPassword }}
{{ include "base.valueSource.env" (dict "name" "HTTP_CLIENT_PROXY_PASSWORD" "src" .ctx.Values.httpClient.connection.proxyPassword "ctx" .ctx) }}
{{- end }}
{{- if .ctx.Values.httpClient.connection.proxySslCertPath }}
- name: HTTP_CLIENT_PROXY_SSL_CERT_PATH
  value: {{ .ctx.Values.httpClient.connection.proxySslCertPath | quote }}
{{- end }}
{{- if .ctx.Values.httpClient.connection.proxySslKeyPath }}
- name: HTTP_CLIENT_PROXY_SSL_KEY_PATH
  value: {{ .ctx.Values.httpClient.connection.proxySslKeyPath | quote }}
{{- end }}
- name: HTTP_CLIENT_PROXY_USERNAME_SOURCE
  value: {{ .ctx.Values.httpClient.connection.proxyUsernameSource | quote }}
- name: HTTP_CLIENT_PROXY_USERNAME_METADATA_FIELD
  value: {{ .ctx.Values.httpClient.connection.proxyUsernameMetadataField | quote }}
- name: HTTP_CLIENT_PER_USER_PROXY_COMPANY_IDS
  value: {{ .ctx.Values.httpClient.connection.perUserProxyCompanyIds | toJson | quote }}
- name: HTTP_CLIENT_HTTP_CLIENT_CACHE_SIZE
  value: {{ .ctx.Values.httpClient.tuning.httpClientCacheSize | quote }}
- name: HTTP_CLIENT_POOL_TIMEOUT_SECONDS
  value: {{ .ctx.Values.httpClient.tuning.poolTimeoutSeconds | quote }}
- name: HTTP_CLIENT_MAX_CONNECTIONS
  value: {{ .ctx.Values.httpClient.tuning.maxConnections | quote }}
- name: HTTP_CLIENT_MAX_KEEPALIVE_CONNECTIONS
  value: {{ .ctx.Values.httpClient.tuning.maxKeepaliveConnections | quote }}
- name: HTTP_CLIENT_MAX_RESPONSE_KIB
  value: {{ .ctx.Values.httpClient.tuning.maxResponseKib | quote }}
- name: REQUEST_LIMITS_MAX_CRAWL_RESPONSE_KIB
  value: {{ .ctx.Values.requestLimits.crawl.maxCrawlResponseKib | quote }}
- name: REQUEST_LIMITS_MAX_URLS_PER_CRAWL
  value: {{ .ctx.Values.requestLimits.crawl.maxUrlsPerCrawl | quote }}
- name: REQUEST_LIMITS_MAX_URL_LENGTH
  value: {{ .ctx.Values.requestLimits.crawl.maxUrlLength | quote }}
- name: REQUEST_LIMITS_MAX_CONCURRENT_FETCHES
  value: {{ .ctx.Values.requestLimits.crawl.maxConcurrentFetches | quote }}
- name: REQUEST_LIMITS_MAX_CONCURRENT_CRAWLS
  value: {{ .ctx.Values.requestLimits.crawl.maxConcurrentCrawls | quote }}
- name: REQUEST_LIMITS_MAX_CONCURRENT_URL_CHECKS
  value: {{ .ctx.Values.requestLimits.crawl.maxConcurrentUrlChecks | quote }}
- name: REQUEST_LIMITS_MAX_TIMEOUT_SECONDS
  value: {{ .ctx.Values.requestLimits.timeouts.maxTimeoutSeconds | quote }}
- name: PDF_EXTRACTOR
  value: {{ .ctx.Values.pdfProcessing.connection.extractor | quote }}
- name: PDF_MAX_PDF_PAGES
  value: {{ .ctx.Values.pdfProcessing.connection.maxPdfPages | quote }}
- name: PDF_MAX_EXTRACTED_CHARS
  value: {{ .ctx.Values.pdfProcessing.connection.maxExtractedChars | quote }}
- name: PDF_EXTRACTION_TIMEOUT_SECONDS
  value: {{ .ctx.Values.pdfProcessing.connection.extractionTimeoutSeconds | quote }}
- name: PDF_MAX_EXTRACTION_MEMORY_MB
  value: {{ .ctx.Values.pdfProcessing.connection.maxExtractionMemoryMb | quote }}
- name: PDF_MAX_CONCURRENT_EXTRACTIONS
  value: {{ .ctx.Values.pdfProcessing.connection.maxConcurrentExtractions | quote }}
- name: URL_SAFETY_ENABLED
  value: {{ .ctx.Values.urlSafety.enabled | quote }}
- name: URL_SAFETY_RESOLVE_REDIRECTS
  value: {{ .ctx.Values.urlSafety.redirects.resolveRedirects | quote }}
- name: URL_SAFETY_ALLOWED_SCHEMES
  value: {{ .ctx.Values.urlSafety.network.allowedSchemes | toJson | quote }}
- name: URL_SAFETY_LOCALHOST_HOSTS
  value: {{ .ctx.Values.urlSafety.network.localhostHosts | toJson | quote }}
- name: URL_SAFETY_METADATA_HOSTS
  value: {{ .ctx.Values.urlSafety.network.metadataHosts | toJson | quote }}
- name: CUSTOM_WEB_SEARCH_API_TRUSTED_PRIVATE_HOSTS
  value: {{ .ctx.Values.urlSafety.network.customApiTrustedPrivateHosts | toJson | quote }}
- name: URL_SAFETY_CLUSTER_LOCAL_SUFFIX
  value: {{ .ctx.Values.urlSafety.network.clusterLocalSuffix | quote }}
- name: URL_SAFETY_SERVICE_SUFFIX
  value: {{ .ctx.Values.urlSafety.network.serviceSuffix | quote }}
- name: URL_SAFETY_MAX_REDIRECT_HOPS
  value: {{ .ctx.Values.urlSafety.redirects.maxRedirectHops | quote }}
- name: URL_SAFETY_REDIRECT_TIMEOUT_SECONDS
  value: {{ .ctx.Values.urlSafety.redirects.redirectTimeoutSeconds | quote }}
{{- $hookServices := include "searchProxy.hooks.enabledServices" .ctx | fromJson }}
{{- $hooksRequire := (.ctx.Values.hooks | default dict).require | default list }}
{{- if or $hookServices $hooksRequire }}
- name: HOOKS_REQUIRE
  value: {{ $hooksRequire | toJson | quote }}
- name: HOOKS_SERVICES
  value: {{ include "searchProxy.hooks.servicesEnv" .ctx | quote }}
{{- range $name, $service := $hookServices }}
{{- if eq (dig "auth" "type" "" $service) "apiKey" }}
{{ include "base.valueSource.env" (dict "name" (printf "HOOKS_API_KEY_%s" ($name | upper | replace "-" "_")) "src" $service.auth.apiKey "ctx" $.ctx) }}
{{- end }}
{{- end }}
{{- end }}
{{- end -}}

{{- define "base.externalService.networkPolicy.cilium.egress.rules.ext" -}}
{{ if and .Values.googleSearch .Values.googleSearch.enabled }}
{{- $endpoint := required "googleSearch.connection.apiEndpoint is required when googleSearch.enabled is true. Set it in your environment overlay." .Values.googleSearch.connection.apiEndpoint -}}
{{- $parsed := urlParse $endpoint -}}
{{- $hostParts := $parsed.host | splitList ":" -}}
{{- $host := first $hostParts -}}
{{- $port := "443" -}}
{{- if eq $parsed.scheme "http" -}}{{- $port = "80" -}}{{- end -}}
{{- if gt (len $hostParts) 1 -}}{{- $port = last $hostParts -}}{{- end -}}
- toFQDNs:
  - matchName: {{ $host | quote }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{ if and .Values.braveSearch .Values.braveSearch.enabled }}
{{- $endpoint := required "braveSearch.connection.apiEndpoint is required when braveSearch.enabled is true. Set it in your environment overlay." .Values.braveSearch.connection.apiEndpoint -}}
{{- $parsed := urlParse $endpoint -}}
{{- $hostParts := $parsed.host | splitList ":" -}}
{{- $host := first $hostParts -}}
{{- $port := "443" -}}
{{- if eq $parsed.scheme "http" -}}{{- $port = "80" -}}{{- end -}}
{{- if gt (len $hostParts) 1 -}}{{- $port = last $hostParts -}}{{- end -}}
- toFQDNs:
  - matchName: {{ $host | quote }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{ if and .Values.perplexitySearch .Values.perplexitySearch.enabled }}
{{- $endpoint := required "perplexitySearch.connection.apiEndpoint is required when perplexitySearch.enabled is true. Set it in your environment overlay." .Values.perplexitySearch.connection.apiEndpoint -}}
{{- $parsed := urlParse $endpoint -}}
{{- $hostParts := $parsed.host | splitList ":" -}}
{{- $host := first $hostParts -}}
{{- $port := "443" -}}
{{- if eq $parsed.scheme "http" -}}{{- $port = "80" -}}{{- end -}}
{{- if gt (len $hostParts) 1 -}}{{- $port = last $hostParts -}}{{- end -}}
- toFQDNs:
  - matchName: {{ $host | quote }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{ if and .Values.awsSearch .Values.awsSearch.enabled }}
{{- $endpoint := required "awsSearch.connection.apiEndpoint is required when awsSearch.enabled is true. Set it in your environment overlay." .Values.awsSearch.connection.apiEndpoint -}}
{{- $parsed := urlParse $endpoint -}}
{{- $hostParts := $parsed.host | splitList ":" -}}
{{- $host := first $hostParts -}}
{{- $port := "443" -}}
{{- if eq $parsed.scheme "http" -}}{{- $port = "80" -}}{{- end -}}
{{- if gt (len $hostParts) 1 -}}{{- $port = last $hostParts -}}{{- end -}}
- toFQDNs:
  - matchName: {{ $host | quote }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{ if and .Values.tavily .Values.tavily.enabled }}
{{- $endpoint := required "tavily.connection.apiEndpoint is required when tavily.enabled is true. Set it in your environment overlay." .Values.tavily.connection.apiEndpoint -}}
{{- $parsed := urlParse $endpoint -}}
{{- $hostParts := $parsed.host | splitList ":" -}}
{{- $host := first $hostParts -}}
{{- $port := "443" -}}
{{- if eq $parsed.scheme "http" -}}{{- $port = "80" -}}{{- end -}}
{{- if gt (len $hostParts) 1 -}}{{- $port = last $hostParts -}}{{- end -}}
- toFQDNs:
  - matchName: {{ $host | quote }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{ if and .Values.jina .Values.jina.enabled }}
{{- $domain := required "jina.connection.apiDomain is required when jina.enabled is true. Set it in your environment overlay." .Values.jina.connection.apiDomain -}}
- toFQDNs:
  - matchPattern: {{ printf "*.%s" $domain | quote }}
  toPorts:
  - ports:
    - port: "443"
      protocol: TCP
{{- end }}
{{ if and .Values.firecrawl .Values.firecrawl.enabled }}
{{- $endpoint := required "firecrawl.connection.apiEndpoint is required when firecrawl.enabled is true. Set it in your environment overlay." .Values.firecrawl.connection.apiEndpoint -}}
{{- $parsed := urlParse $endpoint -}}
{{- $hostParts := $parsed.host | splitList ":" -}}
{{- $host := first $hostParts -}}
{{- $port := "443" -}}
{{- if eq $parsed.scheme "http" -}}{{- $port = "80" -}}{{- end -}}
{{- if gt (len $hostParts) 1 -}}{{- $port = last $hostParts -}}{{- end -}}
- toFQDNs:
  - matchName: {{ $host | quote }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{ if and .Values.httpClient.connection.proxyHost .Values.httpClient.connection.proxyPort }}
{{- $host := .Values.httpClient.connection.proxyHost -}}
{{- $port := .Values.httpClient.connection.proxyPort -}}
{{- if not (and (kindIs "string" $host) (regexMatch "^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$" $host)) -}}
{{- fail "httpClient.connection.proxyHost must be a plain hostname or IPv4 address (no scheme, port, path or IPv6 literal)." -}}
{{- end -}}
{{- if not (regexMatch "^[0-9]+$" (toString $port)) -}}
{{- fail "httpClient.connection.proxyPort must be a number." -}}
{{- else if or (lt (int $port) 1) (gt (int $port) 65535) -}}
{{- fail "httpClient.connection.proxyPort must be between 1 and 65535." -}}
{{- end -}}
{{- if regexMatch "^((25[0-5]|2[0-4][0-9]|1?[0-9]{1,2})\\.){3}(25[0-5]|2[0-4][0-9]|1?[0-9]{1,2})$" $host }}
- toCIDR:
  - {{ printf "%s/32" $host | quote }}
{{- else }}
{{- if regexMatch "^[0-9.]+$" $host -}}
{{- fail "httpClient.connection.proxyHost is not a valid IPv4 address." -}}
{{- end }}
- toFQDNs:
  - matchName: {{ $host | quote }}
{{- end }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{- range $name, $service := (include "searchProxy.hooks.enabledServices" . | fromJson) }}
{{- $parsed := urlParse (required (printf "hooks.services.%s.apiUrl is required." $name) $service.apiUrl) }}
{{- $hostParts := $parsed.host | splitList ":" }}
{{- $host := first $hostParts }}
{{- $port := "443" }}
{{- if eq (lower $parsed.scheme) "http" }}{{- $port = "80" }}{{- end }}
{{- if gt (len $hostParts) 1 }}{{- $port = last $hostParts }}{{- end }}
- toFQDNs:
  - matchName: {{ $host | quote }}
  toPorts:
  - ports:
    - port: {{ $port | quote }}
      protocol: TCP
{{- end }}
{{- end -}}

{{- define "base.externalService.networkPolicy.cilium.egress.hasRules.ext" -}}
{{- if or (and .Values.googleSearch .Values.googleSearch.enabled) (and .Values.braveSearch .Values.braveSearch.enabled) (and .Values.perplexitySearch .Values.perplexitySearch.enabled) (and .Values.awsSearch .Values.awsSearch.enabled) (and .Values.tavily .Values.tavily.enabled) (and .Values.jina .Values.jina.enabled) (and .Values.firecrawl .Values.firecrawl.enabled) (and .Values.httpClient.connection.proxyHost .Values.httpClient.connection.proxyPort) (include "searchProxy.hooks.enabledServices" . | fromJson) -}}true{{- end -}}
{{- end -}}

{{- define "base.externalService.networkPolicy.kubernetes.egress.validation.ext" -}}
{{- end -}}

{{- define "base.externalService.secretProvider.collectExtByVault.ext" -}}
{{- if and .ctx.Values.googleSearch .ctx.Values.googleSearch.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.googleSearch.connection.apiKey)) }}
{{- end -}}
{{- if and .ctx.Values.braveSearch .ctx.Values.braveSearch.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.braveSearch.connection.apiKey)) }}
{{- end -}}
{{- if and .ctx.Values.perplexitySearch .ctx.Values.perplexitySearch.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.perplexitySearch.connection.apiKey)) }}
{{- end -}}
{{- if and .ctx.Values.bingAgent .ctx.Values.bingAgent.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.bingAgent.connection.endpoint .ctx.Values.bingAgent.connection.bingResourceConnectionString .ctx.Values.bingAgent.connection.bingAgentModel)) }}
{{- end -}}
{{- if and .ctx.Values.vertexaiAgent .ctx.Values.vertexaiAgent.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.vertexaiAgent.connection.serviceAccountCredentials)) }}
{{- end -}}
{{- if and .ctx.Values.tavily .ctx.Values.tavily.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.tavily.connection.apiKey)) }}
{{- end -}}
{{- if and .ctx.Values.jina .ctx.Values.jina.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.jina.connection.apiKey)) }}
{{- end -}}
{{- if and .ctx.Values.firecrawl .ctx.Values.firecrawl.enabled -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.firecrawl.connection.apiKey)) }}
{{- end -}}
{{- if or .ctx.Values.httpClient.connection.proxyUsername .ctx.Values.httpClient.connection.proxyPassword -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" .extByVault "fields" (list .ctx.Values.httpClient.connection.proxyUsername .ctx.Values.httpClient.connection.proxyPassword)) }}
{{- end -}}
{{- range $name, $service := (include "searchProxy.hooks.enabledServices" .ctx | fromJson) -}}
{{- if eq (dig "auth" "type" "" $service) "apiKey" -}}
{{ include "base.conn.secretProvider.fields" (dict "extByVault" $.extByVault "fields" (list $service.auth.apiKey)) }}
{{- end -}}
{{- end -}}
{{- end -}}

{{- /* Enabled hook services by name, as JSON. */ -}}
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
{{- $supported := dict "1" 1 -}}
{{- $current := "1.1" -}}
{{- $hookPoints := list "search.before_request" "agent_search.before_request" "crawl.before_request" -}}
{{- $authTypes := list "none" "apiKey" "azureWorkloadIdentity" "gcpWorkloadIdentity" -}}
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
