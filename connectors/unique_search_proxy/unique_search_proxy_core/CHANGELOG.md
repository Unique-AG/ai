# Changelog

## [2026.52.3](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.52.2...unique-search-proxy-core-v2026.52.3) (2026-12-29)


### Miscellaneous

* **unique-search-proxy-core:** Synchronize ai versions

## [2026.52.2](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.52.1...unique-search-proxy-core-v2026.52.2) (2026-12-28)


### Miscellaneous

* **unique-search-proxy-core:** Synchronize ai versions

## [2026.52.1](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.52.0...unique-search-proxy-core-v2026.52.1) (2026-12-22)


### Miscellaneous

* **unique-search-proxy-core:** Synchronize ai versions

## [2026.52.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.50.0...unique-search-proxy-core-v2026.52.0) (2026-12-17)


### Features

* **search-proxy, web-search:** add AWS AgentCore web search ([#2808](https://github.com/Unique-AG/ai/issues/2808)) ([6dbf715](https://github.com/Unique-AG/ai/commit/6dbf7152db9ee5fb78438e80453a61fcca82d035))
* **search-proxy:** add Firecrawl as a web search engine [UN-30449] ([#2892](https://github.com/Unique-AG/ai/issues/2892)) ([4f63a7f](https://github.com/Unique-AG/ai/commit/4f63a7f2c2d05586dc1b7e4f2b7b0a2076823da8))


### Miscellaneous

* arm release 2026.52.0 ([6b0fb7b](https://github.com/Unique-AG/ai/commit/6b0fb7b70277ce7d3317cc56c5f6ecb72fc42f95))

## [2026.50.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.48.0...unique-search-proxy-core-v2026.50.0) (2026-12-04)


### Features

* **search-proxy:** add client hooks to validate requests [UN-30757] ([#2896](https://github.com/Unique-AG/ai/issues/2896)) ([1edf142](https://github.com/Unique-AG/ai/commit/1edf142952c6f9cf7337fa27bca2764c52a07717))


### Miscellaneous

* arm release 2026.50.0 ([32ba2fe](https://github.com/Unique-AG/ai/commit/32ba2fe1069cc772127bab1b2794318eb6d3d167))

## [2026.48.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.46.0...unique-search-proxy-core-v2026.48.0) (2026-11-20)


### Miscellaneous

* arm release 2026.48.0 ([5e94685](https://github.com/Unique-AG/ai/commit/5e946853ffddd477ce2af22aa5077a48e3a89c1f))

## [2026.46.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.44.0...unique-search-proxy-core-v2026.46.0) (2026-11-06)


### Features

* **search-proxy:** read text from PDFs in the Basic crawler [UN-12985] ([#2702](https://github.com/Unique-AG/ai/issues/2702)) ([bd8f971](https://github.com/Unique-AG/ai/commit/bd8f9719aaae0b0681e71de11dcf36c1787fa002))


### Bug Fixes

* **web-search:** keep search snippets when a crawl fails transiently ([#2654](https://github.com/Unique-AG/ai/issues/2654)) ([25a8935](https://github.com/Unique-AG/ai/commit/25a8935cf585831f578c459b9eab6c3237f1e836))


### Miscellaneous

* arm release 2026.46.0 ([0a6e2c9](https://github.com/Unique-AG/ai/commit/0a6e2c9b101fd5fa00919a5b2eb5b81994215fed))

## [2026.44.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.42.0...unique-search-proxy-core-v2026.44.0) (2026-10-23)


### Features

* **search-proxy:** add Customized API provider [UN-26736] ([#2537](https://github.com/Unique-AG/ai/issues/2537)) ([12428e5](https://github.com/Unique-AG/ai/commit/12428e5d3e2568b3d3058ccb964fd85dcaea81a2))
* **search-proxy:** attribute web search requests to company, user and entry point [UN-24394] ([#2520](https://github.com/Unique-AG/ai/issues/2520)) ([5714fbd](https://github.com/Unique-AG/ai/commit/5714fbdac325d42af0b87eaf4843568c3ba8655e))
* **web-search:** gate Customized API proxy rollout [UN-26736] ([#2538](https://github.com/Unique-AG/ai/issues/2538)) ([6b85a0e](https://github.com/Unique-AG/ai/commit/6b85a0ef8b1ab15c2ae7a717c52ada7d2a84eeba))


### Bug Fixes

* **search-proxy:** bound total bytes per crawl request ([#2584](https://github.com/Unique-AG/ai/issues/2584)) ([91630e4](https://github.com/Unique-AG/ai/commit/91630e4579a87c2845b69abb8505bb9171bc8a73))
* **search-proxy:** cap decoded crawl bodies ([#2583](https://github.com/Unique-AG/ai/issues/2583)) ([7d86f34](https://github.com/Unique-AG/ai/commit/7d86f34085d37e19ef8bb66d8e6094d1fec0d6b4))
* **search-proxy:** cap outbound response size ([#2582](https://github.com/Unique-AG/ai/issues/2582)) ([2997f00](https://github.com/Unique-AG/ai/commit/2997f0028fb5265f45645b719e9c193fc3cf8f89))
* **search-proxy:** resolve Vertex redirects safely [UN-26738] ([#2599](https://github.com/Unique-AG/ai/issues/2599)) ([540cd90](https://github.com/Unique-AG/ai/commit/540cd9089e4bdcb82c96189c9dadfba64890e388))
* **search-proxy:** route agent search through egress proxy ([#2559](https://github.com/Unique-AG/ai/issues/2559)) ([52eee59](https://github.com/Unique-AG/ai/commit/52eee59cfafc6c7bf5e9b7ec2e2a5216a783f5ee))
* **web-search:** stop logging crawled URLs and search queries [UN-27835] ([#2600](https://github.com/Unique-AG/ai/issues/2600)) ([454dff2](https://github.com/Unique-AG/ai/commit/454dff2247a074ae7dd5d80f6c81e3c4476fa9ee))
* **web-search:** use Foundry citation URLs for Bing results [UN-26467] ([#2614](https://github.com/Unique-AG/ai/issues/2614)) ([c3fabcf](https://github.com/Unique-AG/ai/commit/c3fabcfa333714e79cea3160ed201789950fb171))


### Miscellaneous

* arm release 2026.44.0 ([4580110](https://github.com/Unique-AG/ai/commit/45801105f80b0faa89d69d19917913c7c6b093aa))

## [2026.42.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.40.0...unique-search-proxy-core-v2026.42.0) (2026-10-09)


### Features

* **toolkit:** add GPT-6.1 Sol model info ([#2496](https://github.com/Unique-AG/ai/issues/2496)) ([e18ad7d](https://github.com/Unique-AG/ai/commit/e18ad7d24f556193edfa4055b0d8586a1551bd09))


### Bug Fixes

* **search-proxy:** validate disabled URL safety proxy config ([#2518](https://github.com/Unique-AG/ai/issues/2518)) ([b6ecd31](https://github.com/Unique-AG/ai/commit/b6ecd31475f591c6c051edef9623015935469644))
* **search-proxy:** validate redirects during basic crawl ([#2521](https://github.com/Unique-AG/ai/issues/2521)) ([7098320](https://github.com/Unique-AG/ai/commit/70983209f43191e2a634aa08d2e39a921ef4653f))


### Miscellaneous

* arm release 2026.42.0 ([da4063c](https://github.com/Unique-AG/ai/commit/da4063cd617b6c3cd03019735a1fc8d34a574538))

## [2026.40.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.38.0...unique-search-proxy-core-v2026.40.0) (2026-09-24)


### Miscellaneous

* arm release 2026.40.0 ([f4a6377](https://github.com/Unique-AG/ai/commit/f4a6377a9e39f6bf9da0289d790f8f80e1bb89ed))

## [2026.38.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.36.0...unique-search-proxy-core-v2026.38.0) (2026-09-10)


### Features

* **search-proxy:** resolve proxy credentials from settings or the request [UN-25449] ([#2435](https://github.com/Unique-AG/ai/issues/2435)) ([dbea4df](https://github.com/Unique-AG/ai/commit/dbea4df77c8305102fe5ec53222620076a555044))
* **web-search:** forward user metadata to the search proxy [UN-25449] ([#2434](https://github.com/Unique-AG/ai/issues/2434)) ([d549aab](https://github.com/Unique-AG/ai/commit/d549aab1653d4e48cec72241383bdcbc6c707717))


### Bug Fixes

* **search-proxy:** hide Bing grounding knobs from the admin config ([#2371](https://github.com/Unique-AG/ai/issues/2371)) ([36fd956](https://github.com/Unique-AG/ai/commit/36fd95623839b6a188e0fab65daefcf4b6307f82))
* **search-proxy:** rework Bing grounding params as fixed admin values [UN-24652] ([#2397](https://github.com/Unique-AG/ai/issues/2397)) ([38edc46](https://github.com/Unique-AG/ai/commit/38edc465bc526ee7ab5568abce97985a87795ea8))


### Miscellaneous

* arm release 2026.38.0 ([c827b03](https://github.com/Unique-AG/ai/commit/c827b03349c0f510c235b55762386a36f93910b1))

## [2026.36.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.34.0...unique-search-proxy-core-v2026.36.0) (2026-08-31)


### Features

* **search-proxy:** add Bing grounding knobs to the agent config ([#2330](https://github.com/Unique-AG/ai/issues/2330)) ([dbd8075](https://github.com/Unique-AG/ai/commit/dbd807589f55e613810be3086212f74f17827b78))
* **search-proxy:** default Bing market from environment ([#2352](https://github.com/Unique-AG/ai/issues/2352)) ([6862cad](https://github.com/Unique-AG/ai/commit/6862cad628d08f72517351875344429e8b5adc09))
* **search-proxy:** lock Vertex AI enterprise search via env ([#2322](https://github.com/Unique-AG/ai/issues/2322)) ([a7464a1](https://github.com/Unique-AG/ai/commit/a7464a1dd09b53c338fb824928cf73664a0386dc))


### Miscellaneous

* arm release 2026.36.0 ([7882253](https://github.com/Unique-AG/ai/commit/788225328a78ebc31e264e085d3d843e145063fb))

## [2026.34.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.32.0...unique-search-proxy-core-v2026.34.0) (2026-08-14)


### ⚠ BREAKING CHANGES

* **web-search:** Deployments that pinned `BING_AGENT_AGENT_ID`, request `agentId`, BingSearchConfig `agent_id`/`endpoint`, or `AZURE_AI_ASSISTANT_ID` will silently switch to hash-based auto-provisioning. Project endpoint for the legacy Azure path must come from env (`azure_ai_project_endpoint` / `BING_AGENT_ENDPOINT` on the proxy).

### Miscellaneous

* arm release 2026.34.0 ([994fbe8](https://github.com/Unique-AG/ai/commit/994fbe88cd4873caa0c8319489e72bb25ac159dc))
* **web-search:** decommission Bing agent_id for auto-provisioning ([#2263](https://github.com/Unique-AG/ai/issues/2263)) ([1166358](https://github.com/Unique-AG/ai/commit/1166358f5064bb63f86a96c9e408abb404ec6f35))

## [2026.32.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.30.0...unique-search-proxy-core-v2026.32.0) (2026-07-31)


### Features

* **bing:** migrate grounding to Agents v2 + Responses API [UN-23345] ([#2141](https://github.com/Unique-AG/ai/issues/2141)) ([46c2b76](https://github.com/Unique-AG/ai/commit/46c2b76548b19ffeeb40d52b31cfcee970f61f65))
* **search-proxy:** per-URL crawl outcome metrics with HTTP status ([#2132](https://github.com/Unique-AG/ai/issues/2132)) ([0665906](https://github.com/Unique-AG/ai/commit/066590624739ffa19e26579c6e542634073166d5))


### Bug Fixes

* Url Safety blocks individual urls instead of batch ([#2137](https://github.com/Unique-AG/ai/issues/2137)) ([3855ab0](https://github.com/Unique-AG/ai/commit/3855ab02dfd8d7c193339614cff854ebe8611042))


### Miscellaneous

* arm release 2026.32.0 ([6084f04](https://github.com/Unique-AG/ai/commit/6084f0413c8611f1493a00288e4b69797198c3cd))

## [2026.30.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.28.0...unique-search-proxy-core-v2026.30.0) (2026-07-17)


### Features

* **search-proxy:** enforce tenant context headers and enrich request logs ([#2090](https://github.com/Unique-AG/ai/issues/2090)) ([23b2562](https://github.com/Unique-AG/ai/commit/23b25623ce34859a1b8422da3b7764f245797fd4))
* **search-proxy:** tighten search engine config schemas [UN-21235] ([#2040](https://github.com/Unique-AG/ai/issues/2040)) ([0b817c0](https://github.com/Unique-AG/ai/commit/0b817c08267b6730eb21a231557ac4eeb3b81b83))


### Bug Fixes

* Pass user agent to head request for url safety redirect resolution ([#2067](https://github.com/Unique-AG/ai/issues/2067)) ([b526d5d](https://github.com/Unique-AG/ai/commit/b526d5d348272298717ef160e91080280419cc49))


### Miscellaneous

* arm release 2026.30.0 ([94e018f](https://github.com/Unique-AG/ai/commit/94e018fa010fb5a0ffd8f449cf078c604b7c12ee))

## [2026.28.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.26.0...unique-search-proxy-core-v2026.28.0) (2026-07-03)


### Features

* Migrate search engine configuration from proxy core ([#1966](https://github.com/Unique-AG/ai/issues/1966)) ([6693d37](https://github.com/Unique-AG/ai/commit/6693d378b1d5626ec881b2f91ed490afb7cf4471))


### Miscellaneous

* arm release 2026.28.0 ([e890f5e](https://github.com/Unique-AG/ai/commit/e890f5ecc6217d885dbdb4a3d6f093237320e1bd))

## [2026.26.0](https://github.com/Unique-AG/ai/compare/unique-search-proxy-core-v2026.24.0...unique-search-proxy-core-v2026.26.0) (2026-06-22)


### Features

* Add Url Safety service to search proxy ([#1880](https://github.com/Unique-AG/ai/issues/1880)) ([c592a18](https://github.com/Unique-AG/ai/commit/c592a18cc948df12fcd3beef7630f988d2d3fe2f))
* Display Settings at pod startup ([#1890](https://github.com/Unique-AG/ai/issues/1890)) ([d7a4d1c](https://github.com/Unique-AG/ai/commit/d7a4d1c11450cef2a18ea20d106711abfea0dc99))
* Migrate all search engines and all crawlers to search proxy ([#1876](https://github.com/Unique-AG/ai/issues/1876)) ([0602244](https://github.com/Unique-AG/ai/commit/06022440fb64b50a42bbfb4d9440a3406884237c))
* Migrating Web Interaction responsibilities to web search proxy ([#1793](https://github.com/Unique-AG/ai/issues/1793)) ([8288f79](https://github.com/Unique-AG/ai/commit/8288f794fb9dad1985af7023e8e25183a13cde9a))


### Miscellaneous

* arm release 2026.18.0 ([#1493](https://github.com/Unique-AG/ai/issues/1493)) ([bc435b2](https://github.com/Unique-AG/ai/commit/bc435b2c5838a9e16484fb054beb277b8262c136))
* arm release 2026.20.0 ([#1506](https://github.com/Unique-AG/ai/issues/1506)) ([0820dc9](https://github.com/Unique-AG/ai/commit/0820dc9a1c661470c2ef44ed2eed6830b508ca8d))
* arm release 2026.22.0 ([3fe07bd](https://github.com/Unique-AG/ai/commit/3fe07bdafc85a45f8275a18b72f6ebe766c15464))
* arm release 2026.24.0 ([2b3ff5d](https://github.com/Unique-AG/ai/commit/2b3ff5d2e13c4c98cd0012f0306db10f980aa886))
* arm release 2026.26.0 ([d3c79b3](https://github.com/Unique-AG/ai/commit/d3c79b385f2714ab9c6237a545da21dea0cfb34a))
