# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2026.52.3](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.52.2...unique-web-search-v2026.52.3) (2026-12-29)


### Miscellaneous

* **unique-web-search:** Synchronize ai versions

## [2026.52.2](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.52.1...unique-web-search-v2026.52.2) (2026-12-28)


### Miscellaneous

* **unique-web-search:** Synchronize ai versions

## [2026.52.1](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.52.0...unique-web-search-v2026.52.1) (2026-12-22)


### Miscellaneous

* **unique-web-search:** Synchronize ai versions

## [2026.52.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.50.0...unique-web-search-v2026.52.0) (2026-12-17)


### Features

* **search-proxy, web-search:** add AWS AgentCore web search ([#2808](https://github.com/Unique-AG/ai/issues/2808)) ([6dbf715](https://github.com/Unique-AG/ai/commit/6dbf7152db9ee5fb78438e80453a61fcca82d035))
* **search-proxy:** add Firecrawl as a web search engine [UN-30449] ([#2892](https://github.com/Unique-AG/ai/issues/2892)) ([4f63a7f](https://github.com/Unique-AG/ai/commit/4f63a7f2c2d05586dc1b7e4f2b7b0a2076823da8))


### Bug Fixes

* **web-search:** apply the space's domain filters to page reads ([#2807](https://github.com/Unique-AG/ai/issues/2807)) ([8fa2214](https://github.com/Unique-AG/ai/commit/8fa2214bf84e8e1dbbef7566f9970a5f226e0e2e))


### Miscellaneous

* arm release 2026.52.0 ([6b0fb7b](https://github.com/Unique-AG/ai/commit/6b0fb7b70277ce7d3317cc56c5f6ecb72fc42f95))

## [2026.50.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.48.0...unique-web-search-v2026.50.0) (2026-12-04)


### Miscellaneous

* arm release 2026.50.0 ([32ba2fe](https://github.com/Unique-AG/ai/commit/32ba2fe1069cc772127bab1b2794318eb6d3d167))

## [2026.48.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.46.0...unique-web-search-v2026.48.0) (2026-11-20)


### Features

* **orchestrator:** let build_unique_ai take evaluation factories ([#2780](https://github.com/Unique-AG/ai/issues/2780)) ([9bb60f5](https://github.com/Unique-AG/ai/commit/9bb60f5ac1b76e5b07a6179813f3daaf91d1c5ce))
* **web-search:** add the page description to Google snippets ([#2802](https://github.com/Unique-AG/ai/issues/2802)) ([c2fa746](https://github.com/Unique-AG/ai/commit/c2fa746dfa982cbc68e4195f3db2430fb16ac578))
* **web-search:** evaluate the activity records flag per user and count tool calls without an outbox [UN-28965] ([#2825](https://github.com/Unique-AG/ai/issues/2825)) ([f191839](https://github.com/Unique-AG/ai/commit/f191839041981b7209409916b14a32a0edd8f8f0))
* **web-search:** record Activity Records for web search tool calls [UN-28965] ([#2782](https://github.com/Unique-AG/ai/issues/2782)) ([00d1307](https://github.com/Unique-AG/ai/commit/00d1307ffcb7eaad55c1cd34eda56fc849a7fb87))


### Miscellaneous

* arm release 2026.48.0 ([5e94685](https://github.com/Unique-AG/ai/commit/5e946853ffddd477ce2af22aa5077a48e3a89c1f))

## [2026.46.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.44.0...unique-web-search-v2026.46.0) (2026-11-06)


### Features

* **web-search:** add requires scraping option to Brave and Perplexity [UN-28188] ([#2679](https://github.com/Unique-AG/ai/issues/2679)) ([c184525](https://github.com/Unique-AG/ai/commit/c1845251b32ba7fefc21287527090a455b082eb6))
* **web-search:** crawl Brave and Perplexity results by default [UN-28188] ([#2697](https://github.com/Unique-AG/ai/issues/2697)) ([2791689](https://github.com/Unique-AG/ai/commit/2791689a83d0edf0ebac9a0fd7e2267c10221c5e))
* **web-search:** opt-in query length limit for query review [UN-19451] ([#2668](https://github.com/Unique-AG/ai/issues/2668)) ([74a5db1](https://github.com/Unique-AG/ai/commit/74a5db17b183d175d1e466a4cf5d37cc3564295c))


### Bug Fixes

* **toolkit:** render configurable prompt templates in a jinja sandbox ([#2658](https://github.com/Unique-AG/ai/issues/2658)) ([87c67c7](https://github.com/Unique-AG/ai/commit/87c67c74384077953e88447a113614be7f701633))
* **web-search:** keep search snippets when a crawl fails transiently ([#2654](https://github.com/Unique-AG/ai/issues/2654)) ([25a8935](https://github.com/Unique-AG/ai/commit/25a8935cf585831f578c459b9eab6c3237f1e836))
* **web-search:** show result URLs to the model in web page chunks ([#2640](https://github.com/Unique-AG/ai/issues/2640)) ([f4affee](https://github.com/Unique-AG/ai/commit/f4affee8819c75b1ec640fe693fa988554865744))
* **web-search:** skip PDFs when crawling without the search proxy [UN-12985] ([#2709](https://github.com/Unique-AG/ai/issues/2709)) ([536c574](https://github.com/Unique-AG/ai/commit/536c574940af31b89c84ccf8324aee375e05191f))


### Miscellaneous

* arm release 2026.46.0 ([0a6e2c9](https://github.com/Unique-AG/ai/commit/0a6e2c9b101fd5fa00919a5b2eb5b81994215fed))

## [2026.44.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.42.0...unique-web-search-v2026.44.0) (2026-10-23)


### Features

* **web-search:** gate Customized API proxy rollout [UN-26736] ([#2538](https://github.com/Unique-AG/ai/issues/2538)) ([6b85a0e](https://github.com/Unique-AG/ai/commit/6b85a0ef8b1ab15c2ae7a717c52ada7d2a84eeba))
* **web-search:** send entry point from chat tool and deep research [UN-24394] ([#2522](https://github.com/Unique-AG/ai/issues/2522)) ([d876c2b](https://github.com/Unique-AG/ai/commit/d876c2b0dae580022494429b4b48ef66546d4622))


### Bug Fixes

* **search-proxy:** resolve Vertex redirects safely [UN-26738] ([#2599](https://github.com/Unique-AG/ai/issues/2599)) ([540cd90](https://github.com/Unique-AG/ai/commit/540cd9089e4bdcb82c96189c9dadfba64890e388))
* **web-search:** stop logging crawled URLs and search queries [UN-27835] ([#2600](https://github.com/Unique-AG/ai/issues/2600)) ([454dff2](https://github.com/Unique-AG/ai/commit/454dff2247a074ae7dd5d80f6c81e3c4476fa9ee))
* **web-search:** use Foundry citation URLs for Bing results [UN-26467] ([#2614](https://github.com/Unique-AG/ai/issues/2614)) ([c3fabcf](https://github.com/Unique-AG/ai/commit/c3fabcfa333714e79cea3160ed201789950fb171))


### Miscellaneous

* arm release 2026.44.0 ([4580110](https://github.com/Unique-AG/ai/commit/45801105f80b0faa89d69d19917913c7c6b093aa))

## [2026.42.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.40.0...unique-web-search-v2026.42.0) (2026-10-09)


### Features

* **toolkit:** add GPT-6.1 Sol model info ([#2496](https://github.com/Unique-AG/ai/issues/2496)) ([e18ad7d](https://github.com/Unique-AG/ai/commit/e18ad7d24f556193edfa4055b0d8586a1551bd09))


### Bug Fixes

* **search-proxy:** validate disabled URL safety proxy config ([#2518](https://github.com/Unique-AG/ai/issues/2518)) ([b6ecd31](https://github.com/Unique-AG/ai/commit/b6ecd31475f591c6c051edef9623015935469644))


### Miscellaneous

* arm release 2026.42.0 ([da4063c](https://github.com/Unique-AG/ai/commit/da4063cd617b6c3cd03019735a1fc8d34a574538))

## [2026.40.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.38.0...unique-web-search-v2026.40.0) (2026-09-24)


### Miscellaneous

* arm release 2026.40.0 ([f4a6377](https://github.com/Unique-AG/ai/commit/f4a6377a9e39f6bf9da0289d790f8f80e1bb89ed))

## [2026.38.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.36.0...unique-web-search-v2026.38.0) (2026-09-10)


### Features

* **web-search:** forward user metadata to the search proxy [UN-25449] ([#2434](https://github.com/Unique-AG/ai/issues/2434)) ([d549aab](https://github.com/Unique-AG/ai/commit/d549aab1653d4e48cec72241383bdcbc6c707717))


### Bug Fixes

* **search-proxy:** hide Bing grounding knobs from the admin config ([#2371](https://github.com/Unique-AG/ai/issues/2371)) ([36fd956](https://github.com/Unique-AG/ai/commit/36fd95623839b6a188e0fab65daefcf4b6307f82))
* **search-proxy:** rework Bing grounding params as fixed admin values [UN-24652] ([#2397](https://github.com/Unique-AG/ai/issues/2397)) ([38edc46](https://github.com/Unique-AG/ai/commit/38edc465bc526ee7ab5568abce97985a87795ea8))


### Miscellaneous

* arm release 2026.38.0 ([c827b03](https://github.com/Unique-AG/ai/commit/c827b03349c0f510c235b55762386a36f93910b1))

## [2026.36.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.34.0...unique-web-search-v2026.36.0) (2026-08-31)


### Features

* **search-proxy:** default Bing market from environment ([#2352](https://github.com/Unique-AG/ai/issues/2352)) ([6862cad](https://github.com/Unique-AG/ai/commit/6862cad628d08f72517351875344429e8b5adc09))
* **search-proxy:** lock Vertex AI enterprise search via env ([#2322](https://github.com/Unique-AG/ai/issues/2322)) ([a7464a1](https://github.com/Unique-AG/ai/commit/a7464a1dd09b53c338fb824928cf73664a0386dc))
* **web-search:** let the LLM steer Bing grounding per call ([#2332](https://github.com/Unique-AG/ai/issues/2332)) ([fcc372e](https://github.com/Unique-AG/ai/commit/fcc372eab236eaf2b668a2ef83fa7a0166da7c40))


### Bug Fixes

* **web-search:** evaluate UN-18741 via FeatureFlagClient [UN-18741] ([#2338](https://github.com/Unique-AG/ai/issues/2338)) ([ec389c4](https://github.com/Unique-AG/ai/commit/ec389c45501a54382122291ddc1df21db88cb8e4))


### Miscellaneous

* arm release 2026.36.0 ([7882253](https://github.com/Unique-AG/ai/commit/788225328a78ebc31e264e085d3d843e145063fb))

## [2026.34.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.32.0...unique-web-search-v2026.34.0) (2026-08-14)


### ⚠ BREAKING CHANGES

* **web-search:** Deployments that pinned `BING_AGENT_AGENT_ID`, request `agentId`, BingSearchConfig `agent_id`/`endpoint`, or `AZURE_AI_ASSISTANT_ID` will silently switch to hash-based auto-provisioning. Project endpoint for the legacy Azure path must come from env (`azure_ai_project_endpoint` / `BING_AGENT_ENDPOINT` on the proxy).

### Features

* **web-search:** add elicitation outcomes in analytics ([#2225](https://github.com/Unique-AG/ai/issues/2225)) ([aadc5c8](https://github.com/Unique-AG/ai/commit/aadc5c8117d7184914b95ceca1748b5ce02060c3))


### Bug Fixes

* config validation error bing grounding ([#2209](https://github.com/Unique-AG/ai/issues/2209)) ([af3654e](https://github.com/Unique-AG/ai/commit/af3654ebdc9ec5bd60ef1feece372afb8da17385))
* fix validation error web search ([#2206](https://github.com/Unique-AG/ai/issues/2206)) ([92b9d2e](https://github.com/Unique-AG/ai/commit/92b9d2e8be1e64ca39774d2ae3cf156e7219f3c5))


### Miscellaneous

* arm release 2026.34.0 ([994fbe8](https://github.com/Unique-AG/ai/commit/994fbe88cd4873caa0c8319489e72bb25ac159dc))
* **web-search:** decommission Bing agent_id for auto-provisioning ([#2263](https://github.com/Unique-AG/ai/issues/2263)) ([1166358](https://github.com/Unique-AG/ai/commit/1166358f5064bb63f86a96c9e408abb404ec6f35))

## [2026.32.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.30.0...unique-web-search-v2026.32.0) (2026-07-31)


### Features

* **bing:** migrate grounding to Agents v2 + Responses API [UN-23345] ([#2141](https://github.com/Unique-AG/ai/issues/2141)) ([46c2b76](https://github.com/Unique-AG/ai/commit/46c2b76548b19ffeeb40d52b31cfcee970f61f65))
* Token count analytics ([#2112](https://github.com/Unique-AG/ai/issues/2112)) ([f475dc4](https://github.com/Unique-AG/ai/commit/f475dc4606dd723e0fecfcdd09ace2f9c329e960))


### Miscellaneous

* arm release 2026.32.0 ([6084f04](https://github.com/Unique-AG/ai/commit/6084f0413c8611f1493a00288e4b69797198c3cd))

## [2026.30.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.28.0...unique-web-search-v2026.30.0) (2026-07-17)


### Features

* **search-proxy:** enforce tenant context headers and enrich request logs ([#2090](https://github.com/Unique-AG/ai/issues/2090)) ([23b2562](https://github.com/Unique-AG/ai/commit/23b25623ce34859a1b8422da3b7764f245797fd4))
* **web-search:** plug exposable engine params into tool schemas [UN-21235] ([#2047](https://github.com/Unique-AG/ai/issues/2047)) ([53ea42b](https://github.com/Unique-AG/ai/commit/53ea42b6f2781e8f5a4e4128776fc11656523491))


### Miscellaneous

* arm release 2026.30.0 ([94e018f](https://github.com/Unique-AG/ai/commit/94e018fa010fb5a0ffd8f449cf078c604b7c12ee))

## [2026.28.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.26.0...unique-web-search-v2026.28.0) (2026-07-03)


### Features

* Migrate search engine configuration from proxy core ([#1966](https://github.com/Unique-AG/ai/issues/1966)) ([6693d37](https://github.com/Unique-AG/ai/commit/6693d378b1d5626ec881b2f91ed490afb7cf4471))


### Bug Fixes

* Allow WebSearchResults to validate both results and curated ([#1946](https://github.com/Unique-AG/ai/issues/1946)) ([3b9b0b9](https://github.com/Unique-AG/ai/commit/3b9b0b9d498f95717ff54a2a3a07ffef10984507))


### Miscellaneous

* arm release 2026.28.0 ([e890f5e](https://github.com/Unique-AG/ai/commit/e890f5ecc6217d885dbdb4a3d6f093237320e1bd))

## [2026.26.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.24.0...unique-web-search-v2026.26.0) (2026-06-22)


### Features

* Enable calling search proxy from websearch tool ([#1892](https://github.com/Unique-AG/ai/issues/1892)) ([ca67b3b](https://github.com/Unique-AG/ai/commit/ca67b3b539f5ca9a7117fe28a62cd631b70863ad))
* Import URL safety from Search Proxy Core ([#1887](https://github.com/Unique-AG/ai/issues/1887)) ([d08853e](https://github.com/Unique-AG/ai/commit/d08853e6978531ed0d5ef6dbf8c97f8768d982fc))
* Migrate all search engines and all crawlers to search proxy ([#1876](https://github.com/Unique-AG/ai/issues/1876)) ([0602244](https://github.com/Unique-AG/ai/commit/06022440fb64b50a42bbfb4d9440a3406884237c))
* Migrating Web Interaction responsibilities to web search proxy ([#1793](https://github.com/Unique-AG/ai/issues/1793)) ([8288f79](https://github.com/Unique-AG/ai/commit/8288f794fb9dad1985af7023e8e25183a13cde9a))
* **websearch:** add CID-focused argument screening defaults [UN-18090] ([#1894](https://github.com/Unique-AG/ai/issues/1894)) ([4b23020](https://github.com/Unique-AG/ai/commit/4b23020220fc37d0363f11b930239fd105aa2839))


### Bug Fixes

* Remove proxy basic crawler from default list ([#1842](https://github.com/Unique-AG/ai/issues/1842)) ([1f75034](https://github.com/Unique-AG/ai/commit/1f75034da8f8f9c43dfe3714a916c671239c5fe0))


### Miscellaneous

* arm release 2026.26.0 ([d3c79b3](https://github.com/Unique-AG/ai/commit/d3c79b385f2714ab9c6237a545da21dea0cfb34a))

## [2026.24.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.22.0...unique-web-search-v2026.24.0) (2026-06-04)


### Features

* Introduce Perplexity search engine ([#1775](https://github.com/Unique-AG/ai/issues/1775)) ([6a72167](https://github.com/Unique-AG/ai/commit/6a72167f80afa23b5c3bbe82ba9914aa0ab5c1f0))


### Bug Fixes

* **unique_web_search:** Use exclude=True if field is defined through env ([#1787](https://github.com/Unique-AG/ai/issues/1787)) ([2c57b34](https://github.com/Unique-AG/ai/commit/2c57b346d2b079222685171e52102712294f8d71))
* V3 prompt improvements ([#1772](https://github.com/Unique-AG/ai/issues/1772)) ([466e931](https://github.com/Unique-AG/ai/commit/466e931378e9c68d5b107ab596eed94f7cfd1ff6))


### Miscellaneous

* arm release 2026.24.0 ([2b3ff5d](https://github.com/Unique-AG/ai/commit/2b3ff5d2e13c4c98cd0012f0306db10f980aa886))

## [2026.22.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.20.0...unique-web-search-v2026.22.0) (2026-05-21)


### Features

* **web-search:** Expose query elicitation ([#1721](https://github.com/Unique-AG/ai/issues/1721)) ([3307b52](https://github.com/Unique-AG/ai/commit/3307b5245ea5579546e5b6162fa50b8be9ac70b3))


### Bug Fixes

* **unique_web_search:** limit requests to public http(s) endpoints ([#1664](https://github.com/Unique-AG/ai/issues/1664)) ([342265b](https://github.com/Unique-AG/ai/commit/342265be0f9f9545bd2e32d594560ae00b713522))
* **web-search:** Local import of crawl4ai libraries ([#1678](https://github.com/Unique-AG/ai/issues/1678)) ([a5e72d7](https://github.com/Unique-AG/ai/commit/a5e72d7f2383933ac7b9bf606b99e1d4f602f1a4))


### Miscellaneous

* arm release 2026.22.0 ([3fe07bd](https://github.com/Unique-AG/ai/commit/3fe07bdafc85a45f8275a18b72f6ebe766c15464))

## [2026.20.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v2026.18.0...unique-web-search-v2026.20.0) (2026-05-08)


### Features

* **web-search:** Dynamic Prompt Selection depending on the SearchEngineMode (Agent/Standard) ([#1577](https://github.com/Unique-AG/ai/issues/1577)) ([a7a583f](https://github.com/Unique-AG/ai/commit/a7a583f51438706b9a5253fdf43f0e3b0660988c))
* **web-search:** redesign V3 as two-command (search / read_urls) tool ([#1578](https://github.com/Unique-AG/ai/issues/1578)) ([d471cf6](https://github.com/Unique-AG/ai/commit/d471cf6d216e51215ff958baef72aacebc8d0af6))


### Bug Fixes

* **web-search:** correct "triggerd" typo to "triggered" in elicitation messages ([#1526](https://github.com/Unique-AG/ai/issues/1526)) ([dc3c1cc](https://github.com/Unique-AG/ai/commit/dc3c1ccd8fd8b69bf320d35178ced2977a900afc))
* **web-search:** Remap llm configuration to correct place ([#1655](https://github.com/Unique-AG/ai/issues/1655)) ([c208527](https://github.com/Unique-AG/ai/commit/c2085271332c0a16d01fb995db3074c62506aecc))


### Miscellaneous

* arm release 2026.20.0 ([#1506](https://github.com/Unique-AG/ai/issues/1506)) ([0820dc9](https://github.com/Unique-AG/ai/commit/0820dc9a1c661470c2ef44ed2eed6830b508ca8d))

## [2026.18.0](https://github.com/Unique-AG/ai/compare/unique-web-search-v1.17.0...unique-web-search-v2026.18.0) (2026-04-23)


### Miscellaneous

* arm release 2026.18.0 ([#1493](https://github.com/Unique-AG/ai/issues/1493)) ([bc435b2](https://github.com/Unique-AG/ai/commit/bc435b2c5838a9e16484fb054beb277b8262c136))

## [1.17.0] - 2026-04-16
### Changed
- **Grounding search layout:** Bing and VertexAI helpers now live under `utils/grounding/`. Shared Pydantic models (`GroundingSearchResults`, `ResultItem`, prompts) sit in `grounding/models.py`; shared parsing (`ResponseParser`, `JsonConversionStrategy`, `LLMParserStrategy`, `convert_response_to_search_results`) lives in `grounding/response_parsing.py`. Bing-specific code is in `grounding/bing/`; Vertex client, Gemini call, config, and citation handling are in `grounding/vertexai/`. Legacy `utils/bing/` and duplicate `utils/vertexai/` were removed; import from `utils.grounding.vertexai` instead.
- **VertexAI search flow:** A single grounded `generate_content` call produces the raw response; citations are applied with `add_citations`, then the same strategy pipeline as Bing (`JsonConversionStrategy` then `LLMParserStrategy`) turns the text into `WebSearchResult` list. Structured-output recovery no longer uses a second Gemini call; the toolkit language model handles fallback parsing, which avoids an extra Vertex round-trip and should be faster. `VertexAI` now receives `language_model_service` from the search engine factory (same pattern as Bing).
- **VertexAI config:** Model id field is `vertexai_model_name` (default `gemini-3-flash-preview`); fallback parser LLM is `fallback_language_model`. Removed the separate grounding-system-instruction field in favor of `generation_instructions` plus the shared `RESPONSE_RULE` schema block.

## [1.16.5] - 2026-04-16
- Fix CodeQL `py/incomplete-url-substring-sanitization` warnings in test assertions

## [1.16.4] - 2026-04-15
- Chore: standardize pytest configuration across workspace packages

## [1.16.3] - 2026-04-14
- Minor fixes for brave search engine

## [1.16.2] - 2026-04-14
- Chore: add `importlib` import mode to pytest config to prevent namespace collisions
- Chore: update `exclude-newer-package` timestamps and lockfile refresh

## [1.16.1] - 2026-04-12
### Fixed
- Validate `--parallel` crawl option to reject zero and negative values that caused silent data loss or cryptic `range()` errors

## [1.16.0] - 2026-04-11
### Added
- **`unique-websearch` CLI** with two-phase architecture for AI-assisted web search:
  - **`search` subcommand** — queries the configured search engine and returns URLs with snippets; supports `--json` for machine-readable output and `--fetch-size/-n` to control result count
  - **`crawl` subcommand** — fetches full page content for a list of URLs with configurable parallelism (`--parallel/-p`, default 10); accepts URLs as arguments or via `--stdin` for piping
  - Engine and crawler auto-selected from `ACTIVE_SEARCH_ENGINES` / `ACTIVE_INHOUSE_CRAWLERS` environment variables
  - Optional JSON config file (`~/.unique-websearch.json`) for non-secret overrides
  - Agent skill documentation (`SKILL.md`) for AI-assisted two-phase workflow
- `click` dependency for CLI framework

## [1.15.5] - 2026-04-10
- Mark v3 as experimental

## [1.15.4] - 2026-04-09
### Changed
- Depend on `unique-toolkit[monitoring]>=1.69.6` so `prometheus_client` is installed transitively and metrics instrumentation always resolves
- `[tool.uv.sources]`: resolve `unique-toolkit` via `{ workspace = true }` like other workspace members (required for root `uv lock`)

### Added
- Tests for Prometheus metric definitions and `metric_scope` integration with package histograms (including `llm_errors` with `error_type` on exception)

### Fixed
- `llm_errors_total`: add `error_type` label so `metric_scope` error recording matches Prometheus label set (avoids `ValueError` masking real LLM failures)
- `search_total`: increment inside the search `metric_scope` so attempts are counted when the search API raises
- Remove unused `llm_token_usage_total` metric until token usage is wired

## [1.15.3] - 2026-04-07
### Changed
- VertexAI client now falls back to Application Default Credentials (ADC) when no explicit service account credentials are configured, enabling Workload Identity and other ambient credential flows

### Added
- Dedicated test suite for VertexAI client credential dispatch, ADC fallback, and error handling

## [1.15.2] - 2026-04-03
- Style: apply ruff formatting to test_executors.py

## [1.15.1] - 2026-04-02
- Chore: migrate to uv workspace; switch local dependency sources from path-based to workspace references

## [1.15.0] - 2026-03-30
### Added
- **Argument Screening**: LLM-based screening agent that inspects tool call arguments for sensitive information (PII, credentials, financial data, health info) before execution, raising `ArgumentScreeningException` to block unsafe calls
- `ArgumentScreeningService` with structured output (`ArgumentScreeningResult`) and configurable Jinja2 prompt templates (system, user, guidelines)
- `ArgumentScreeningConfig` under `ExperimentalFeatures` with `enabled` flag (default off), customizable `guidelines`, `system_prompt`, and `user_prompt_template`
- Comprehensive test suite for argument screening config, result model, exception, and service behavior
## [1.14.4] - 2026-03-30
- Chore: uv `exclude-newer` (2 weeks) and lockfile refresh

## [1.14.3] - 2026-03-25
### Fixed
- Replace direct `UserAgent` usage in crawlers with `get_random_user_agent()` utility that appends a randomized email to the Chrome user agent, reducing the likelihood of crawl requests being blocked

## [1.14.2] - 2026-03-25
### Added
- Experimental **Tool Response Reminder**: `enable_system_reminder` (default off) and `system_reminder_prompt` (defaults to the standard source citation template) under Experimental Features.
- Explicit V3 prompts

## [1.14.1] - 2026-03-19
### Added
- `WebSearchV3Executor` for snippet-based relevance filtering before crawling.


## [1.14.0] - 2026-03-19
### Added
- **LLM Guard Judge** (`LLMGuardJudge`): dedicated GDPR Art. 9 compliance judge with four sanitization pipeline modes — Always Sanitize, Judge Only, Judge and Sanitize, and Judge then Sanitize — each with its own structured-output response model and Jinja2 prompt template
- **Keyword Redact mode** (`LLMKeywordRedact`): new sanitization strategy that extracts sensitive phrases via LLM and applies local two-pass redaction (exact regex + fuzzy sliding-window via `rapidfuzz`) without summarization, preserving original page structure
- **`SanitizeMode` enum**: configurable pipeline mode selector (`always_sanitize`, `judge_only`, `judge_and_sanitize`, `judge_then_sanitize`, `keyword_redact`) with human-readable UI labels
- **Character sanitization** (`CharacterSanitize`): new cleaning strategy that strips null bytes, control characters, and Unicode non-characters from web page content and snippets before downstream processing
- New Jinja2 prompt templates: `judge_prompt.j2`, `judge_and_sanitize_prompt.j2`, `keyword_extract_prompt.j2`, `page_context.j2`
- `PrivacyFilterConfig` and `PromptConfig` sub-models on `LLMProcessorConfig` for structured, granular configuration of privacy filtering and prompt templates
- `ProcessingStrategiesSettings` (`settings.py`): typed Pydantic-settings model replacing raw JSON dict parsing for the `LLM_PROCESS_CONFIG` env var, with nested `PrivacyFilterEnvConfig` and `PromptEnvConfig` sub-models
- Comprehensive test suites: `test_character_sanitize.py` (character sanitizer), `test_prompt_rendering.py` (765-line Jinja2 template rendering and response model field ordering tests)
- `rapidfuzz` dependency for fuzzy keyword redaction matching

### Changed
- Refactored `LLMProcessorConfig`: flat `sanitize`, `sanitize_rules`, `system_prompt`, `user_prompt` fields replaced with nested `PrivacyFilterConfig` and `PromptConfig` sub-models
- Replaced `_DEFAULTS` dict / `_get_from_env` helper with typed `LLMProcessorEnvConfig` Pydantic model; `_merge_config_with_env` now uses recursive deep-merge (`_deep_merge`) for correct nested override semantics
- `LLMProcessorResponse` and `LLMGuardResponse` extracted to dedicated `schema.py` and `llm_guard_judge.py` modules; `LLMGuardResponse` no longer inherits from `LLMProcessorResponse`
- `LLMProcess.__call__` now dispatches to `_run_summarize`, `_run_guard_judge`, or `_run_keyword_redact` based on `sanitize_mode`
- `ProcessingStrategyKwargs.query` changed from `NotRequired` to required
- Cleaning strategies now run on both `page.content` and `page.snippet`
- Web page chunk rendering switched from inline XML tags to a Jinja2 `_PLACEHOLDER_CONTENT_TEMPLATE` for structured `<WebPageChunk>` output
- Simplified `system_prompt.j2` and `user_prompt.j2`: removed `redaction_map` section, replaced `snippet`/`summary` output fields with `sanitized_content`, moved sanitize reminder to top of user prompt
- Updated `test_llm_process_env_config.py` to cover new typed config models, nested merge semantics, and structure-matching assertions


## [1.13.1] - 2026-03-17
### Fixed
- Use `AsyncioRequestsTransport` with `certifi` SSL verification for both `WorkloadIdentityCredential` and `AIProjectClient` when `use_unique_private_endpoint_transport` is enabled, fixing certificate validation failures in private endpoint environments


## [1.13.0] - 2026-02-27
### Added
- Environment-based LLM processor config override (`LLM_PROCESS_CONFIG` env var): when set to valid JSON, all `LLMProcessorConfig` fields are frozen from the environment and UI editing is disabled via `ui:disabled` RJSF tags
- `_DEFAULTS` dict and `_get_from_env` helper for resolving LLM processor defaults from env with snake_case/camelCase key fallback
- `_merge_config_with_env` to merge space-admin config with env overrides at runtime
- Bing `agent_id` and `endpoint` fields now default from `env_settings.azure_ai_assistant_id` and `env_settings.azure_ai_project_endpoint`
- `get_or_create_agent_id` short-circuits when `azure_ai_assistant_id` is set in env, skipping agent discovery/creation
- New settings fields: `azure_ai_assistant_id`, `llm_process_config` (with JSON validation)

### Changed
- `BingSearch` now accepts `LanguageModelService` directly and constructs response parsers (`JsonConversionStrategy`, `LLMParserStrategy`) internally instead of receiving them from the factory
- Renamed `azure_ai_bing_ressource_connection_string` to `azure_ai_bing_resource_connection_string` (typo fix)
- Default `azure_ai_bing_agent_model` changed from `gpt-4o` to `gpt-4o-deployment`

## [1.12.1] - 2026-02-23
### Changed
- Improved LLM Guard accuracy through prompt restructuring, query-level refusal for Art. 9 sensitive queries, and more precise structured output field descriptions

## [1.12.0] - 2026-02-23
### Added
- LLM-based content processing strategy (`LLMProcess`) that summarizes web page content using an AI model before injecting it into the prompt context
- Privacy filtering (sanitization) mode for the LLM processor: when enabled, instructs the AI to redact GDPR Art. 9 sensitive personal data from web search content
- Configurable Jinja2 prompt templates for the LLM content processor (system, user, and sanitization guidelines)
- `Truncate` strategy as a standalone, configurable processing step with its own `TruncateConfig`
- Content cleaning pipeline with separate `LineRemoval` and `MarkdownTransform` strategies, each independently configurable

### Changed
- Refactored `ContentProcessor` into a strategy-based architecture: cleaning strategies run first, then processing strategies (`Truncate`, `LLMProcess`) are applied sequentially
- `ContentProcessorConfig` replaced monolithic fields (`strategy`, `language_model`, `max_tokens`, `summarization_prompt`) with composable sub-configs (`CleaningConfig`, `ProcessingStrategiesConfig`)
- Improved all config field descriptions and titles across V1/V2 configs for better UI readability

## [1.11.4] - 2026-02-16
- Messagelog alignment

## [1.11.3] - 2026-02-13
- method `_create_agent_run_with_agent_id` in `runner.py` shouldn't use model from settings

## [1.11.2] - 2026-02-13
- Purely Cosmetic Change to improve Search Engine names in the UI
- MessageLog get updated at the end of the the execution of websearch
- Query Elicitation disabled by default

## [1.11.1] - 2026-02-13
- `agent_id` and `endpoint` fields on `BingSearchConfig` to allow using a pre-configured agent and project endpoint from config instead of relying solely on auto-provisioning
- Citation replacement in Bing agent responses: `MessageTextUrlCitationAnnotation` placeholders are now converted to readable markdown links
- `validate_custom_web_search_api_method` field validator on settings to gracefully coerce invalid method values to `None` instead of failing at startup
- Migrated Bing client and runner to fully async Azure SDK (`azure.ai.projects.aio`, `azure.identity.aio`), eliminating thread-blocking synchronous calls
- `get_project_client` now accepts an `endpoint` parameter with fallback: environment variable takes precedence, then config value
- `create_and_process_run` now branches on `agent_id`: when provided, uses the existing agent directly; when empty, auto-provisions via `get_or_create_agent_id`
- `LLMParserStrategy` now uses `GroundingWithBingResults` as its structured output model instead of `WebSearchResults`
- `ResultItem` and `GroundingWithBingResults` models now enforce `extra="forbid"` to reject unexpected fields

## [1.11.0] - 2026-02-12
- Automatic Bing grounding agent creation and discovery via Azure AI Agents SDK
- `BingGroundingTool` integration for native Bing search within agent runs
- Strategy-pattern response parsing: `JsonConversionStrategy` with `LLMParserStrategy` fallback
- Configurable `generation_instructions` field on `BingSearchConfig`
- Refactored Bing client: merged `identity.py` and `project.py` into `client.py`
- Removed manual `agent_id` and `endpoint` config fields (now auto-managed)
- New env settings: `azure_ai_bing_agent_model`, `azure_ai_project_endpoint`, `azure_ai_bing_ressource_connection_string`

## [1.10.1] - 2026-02-09
- Migrate to model-specific token counting from unique_toolkit 1.46.1
- Add optional `language_model_orchestrator` parameter to use orchestrator's LLM for token counting

## [1.10.0] - 2026-02-05

### Added
- **Query Elicitation**: New `QueryElicitationService` for user approval of search queries before execution
  - Users can review and modify proposed queries through an interactive form
  - Configurable timeout and enable/disable options
  - Support for handling declined, cancelled, expired, or failed elicitations
  - Query Elicitation is behind a feature flag
- **Message Logging Service**: New `WebSearchMessageLogger` for improved progress tracking and state management

### Changed
- Refactored executor architecture to use dependency injection with context objects
- Updated feature flag from `is_new_answers_ui_enabled` to `enable_new_answers_ui_un_14411.is_enabled`

## [1.9.1] - 2026-01-30
- Raise error for failed Custom API search engine requests

## [1.9.0] - 2026-01-29
- Add language model config option to bing search

## [1.8.3] - 2026-01-28
- Add setting params to pass configuration to async_client in custom_api search engine

## [1.8.2] - 2026-01-19
- Parse mode "v2 (beta)" as "v2" for search mode

## [1.8.1] - 2026-01-16
- Add local CI testing commands via poethepoet (poe lint, poe test, poe ci-typecheck, etc.)

## [1.8.0] - 2026-01-16
- Make V2 mode as default search mode

## [1.7.8] - 2026-01-16
- Add unified type checking CI with basedpyright

## [1.7.7] - 2026-01-15
- Add `pytest-cov` dev dependency for coverage testing

## [1.7.6] - 2026-01-13
- Cleanup configuration

## [1.7.5] - 2026-01-12
- Include feature flag to have message logs compatible with new ChatUI

## [1.7.4] - 2025-12-29
- Switch from poetry to uv and introduce lowest-direct version testing and deptry for transitive dependency usage errors and detection
of unused dependencies

## [1.7.3] - 2025-12-17
- Bump unique_toolkit version to `1.38.3`

## [1.7.2] - 2025-12-17
- Update failsafe execution import path

## [1.7.1] - 2025-12-03
- Use strings instead of dict to configure payload to ensure better integration with current frontend

## [1.7.0] - 2025-12-01
- Added full VertexAI search engine integration (Gemini + Google grounding) with service-account authentication and redirect resolution.
- Introduced the pluggable Custom API search engine so customers can register any compliant web-search backend via simple GET/POST specs.

## [1.6.1] - 2025-11-20
- Cleaner call of tool name with display name in logger tool.

## [1.6.0] - 2025-11-20
- Include message log messages

## [1.5.4] - 2025-11-12
- Move pytest and pytest-asyncio to dev dependencies

## [1.5.3] - 2025-11-10
- Use SkipJsonSchema for mode under WebSearchMode config to prevent displaying an editable field

## [1.5.2] - 2025-11-10
- Separate the configuration of modes to prevent breaking the frontend

## [1.5.1] - 2025-11-10
- Flag V2 mode and Advanced Query Refinement as Beta

## [1.5.0] - 2025-11-10
- Add support for private endpoint transport (for Workload identity authentication)

## [1.4.0] - 2025-11-10
- Expose Search Mode Configuration

## [1.3.6] - 2025-10-29
- Fix minor notification display issue and remove unnecssary log

## [1.3.5] - 2025-10-29
- Upgrading azure-ai-projects to 1.0.0 version (relevant for bing search)

## [1.3.4] - 2025-10-28
- Removing unused tool specific `get_tool_call_result_for_loop_history` function

## [1.3.3] - 2025-10-14
- Fix bug in selecting the refine query mode

## [1.3.2] - 2025-10-10
- Add possibility to switch proxy auth protocol (http or https)

## [1.3.1] - 2025-10-09
- Update loading path of `DEFAULT_GPT_4o` from `unique_toolkit` 

## [1.3.0] - 2025-10-06
- **Proxy Authentication Support**: Route search engine and crawler requests through proxies with multiple authentication methods:
  - Username/Password authentication
  - Client Certificate authentication
- **Active Crawlers**: Dynamic crawler activation system allowing selective enablement of crawling services:
  - **In-house crawlers**: Control activation via environment variables for internal crawlers (Basic, Crawl4AI.)
  - **External crawlers**: Auto-activate when API keys are configured (Firecrawl, Jina, Tavily)
- **Test Coverage**: Added comprehensive tests to ensure web search tool stability and reliability

## [1.2.0] - 2025-09-29
- Mark new crawlers as experimental

## [1.1.0] - 2025-09-24
- Set active search engine through `active_search_engines` env variable

## [1.0.3] - 2025-09-23
- Add field to track execution time of the excutors

## [1.0.2] - 2025-09-23
- Paralellize steps execution for V2 mode.

## [1.0.1] - 2025-09-23
- Add octet-stream to blacklisted content-types and allow to change the unwanted-types from config

## [1.0.0] - 2025-09-18
- Bump toolkit version to allow for both patch and minor updates

### [0.2.0] - 2025-09-17
- Add support for Brave and Grounding by Bing through azure

## [0.1.4] - 2025-09-17
- Updated to latest toolkit

### [0.1.3] - 2025-09-17
- Add content utf8 cleanup logic when processing content

### [0.1.2] - 2025-09-15
- Fix Minor bug in transforming toolResponse to toolCallResult

## [0.1.1] - 2025-09-15
### Added
- **WebSearchV2Executor**: New step-based execution model supporting both search and direct URL reading operations
- **BaseWebSearchExecutor**: Abstract base class providing common functionality between executor versions
- **Enhanced Schema**: New model `WebSearchPlan` for structured web search planning
- **Flexible Step Execution**: Support for mixed search and URL reading operations in a single plan

### Changed
- **Architecture Refactor**: Improved executor structure with better separation of concerns
- **Configuration Enhancement**: Added experimental features flag to switch between V1 and V2 modes
- **Progress Reporting**: Enhanced with step-specific notifications and better user feedback

### Maintained
- **Backward Compatibility**: Existing V1 executor functionality preserved
- **API Consistency**: No breaking changes to existing tool interfaces

## [0.1.0] - 2025-09-12
- Code simplification
- Enable new crawlers
- Default cleaning of search results
- Refactor of code structure and crawler location

## [0.0.6] - 2025-09-05
- Updated unique_web_search README.

## [0.0.5] - 2025-09-04
- Path change of loading local .env.

## [0.0.4] - 2025-09-01
- Reduce default crawler timeout to 10s.

## [0.0.3] - 2025-08-18
- Auto-register Tool in Factory.

## [0.0.2] - 2025-08-18
- Moved out of private repo to public repo.

## [0.0.1] - 2025-08-18
- Initial release of `web_search`.
