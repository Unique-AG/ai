# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), 
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2026.52.3](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.52.2...unique-sdk-v2026.52.3) (2026-12-29)


### Features

* **cli:** list several folder levels with ls --depth [UN-32275] ([#2989](https://github.com/Unique-AG/ai/issues/2989)) ([3bfe9f6](https://github.com/Unique-AG/ai/commit/3bfe9f6db1278508217de09a85eea721ccb51146))

## [2026.52.2](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.52.1...unique-sdk-v2026.52.2) (2026-12-28)


### Miscellaneous

* **unique-sdk:** Synchronize ai versions

## [2026.52.1](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.52.0...unique-sdk-v2026.52.1) (2026-12-22)


### Miscellaneous

* **unique-sdk:** Synchronize ai versions

## [2026.52.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.50.0...unique-sdk-v2026.52.0) (2026-12-17)


### Features

* **sdk:** create harness subagent chats and write their prompt [UN-31414] ([#2947](https://github.com/Unique-AG/ai/issues/2947)) ([eab1494](https://github.com/Unique-AG/ai/commit/eab14945eec94505ccc09ca99d08d147420e051a))
* **sdk:** manage space scope rules from the SDK and uqadm [UN-31374] ([#2955](https://github.com/Unique-AG/ai/issues/2955)) ([bf63bef](https://github.com/Unique-AG/ai/commit/bf63bef7838b9d1927031573989492562e0ed937))
* **toolkit:** wait for row reruns in wait_for_run [UN-30867] ([#2902](https://github.com/Unique-AG/ai/issues/2902)) ([3c7a423](https://github.com/Unique-AG/ai/commit/3c7a4239e3d9df6de475200f962c34762fae00d3))


### Bug Fixes

* **cli:** resolve search --folder names inside the search scope [UN-30503] ([#2967](https://github.com/Unique-AG/ai/issues/2967)) ([508b64d](https://github.com/Unique-AG/ai/commit/508b64dd6a98938324e8011863ab7349106a7d14))


### Miscellaneous

* arm release 2026.52.0 ([6b0fb7b](https://github.com/Unique-AG/ai/commit/6b0fb7b70277ce7d3317cc56c5f6ecb72fc42f95))

## [2026.50.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.48.0...unique-sdk-v2026.50.0) (2026-12-04)


### Features

* **cli:** read and write the user's memory profile [UN-30748] ([#2895](https://github.com/Unique-AG/ai/issues/2895)) ([0ff0814](https://github.com/Unique-AG/ai/commit/0ff08147e13efdf6a56e7fa202137f656b902a2d))
* **sdk:** add slim projection and newest-N take to Message.list [UN-29788] ([#2903](https://github.com/Unique-AG/ai/issues/2903)) ([c67df05](https://github.com/Unique-AG/ai/commit/c67df052b1749a59fe372d13a329f78082a417cb))
* **sdk:** add the ProjectChat resource for project chat search [UN-29429] ([#2856](https://github.com/Unique-AG/ai/issues/2856)) ([a234d35](https://github.com/Unique-AG/ai/commit/a234d35cfa07df079d544aa8aa951b3ee4b931e8))
* **sdk:** crawl pages and record citation rows only for the pages a caller shows [UN-30006] ([#2925](https://github.com/Unique-AG/ai/issues/2925)) ([432817f](https://github.com/Unique-AG/ai/commit/432817f5d2091bdc3beea078c25b2aff63bdba2e))
* **sdk:** keep code, params and http_status on retry error [UN-27940] ([#2832](https://github.com/Unique-AG/ai/issues/2832)) ([30bf592](https://github.com/Unique-AG/ai/commit/30bf5927c1e33b2637bad2a8ce286f93da4a47d9))
* **sdk:** let ShellState load its search scope from a given directory [UN-29661] ([#2863](https://github.com/Unique-AG/ai/issues/2863)) ([ed62b9b](https://github.com/Unique-AG/ai/commit/ed62b9b535688df97bbf9b01c1443b6e55b4f79a))
* **sdk:** record running subagent turns so a killed CLI call can be stopped [UN-30319] ([#2853](https://github.com/Unique-AG/ai/issues/2853)) ([fd26125](https://github.com/Unique-AG/ai/commit/fd261257805a8589a8176bdf2ad6755bf933bd6c))
* **sdk:** Reverts [#2832](https://github.com/Unique-AG/ai/issues/2832) ([#2844](https://github.com/Unique-AG/ai/issues/2844)) ([4bb513a](https://github.com/Unique-AG/ai/commit/4bb513adf4fb24c851b51c2abef61db6cc51a9ef))
* **sdk:** review web search queries before they are sent [UN-29691] ([#2865](https://github.com/Unique-AG/ai/issues/2865)) ([4156aa2](https://github.com/Unique-AG/ai/commit/4156aa23ef0d31fafd449267e9f6b1320c410875))
* **sdk:** search the knowledge base and the web within a caller's output budget, with typed results [UN-30006] ([#2921](https://github.com/Unique-AG/ai/issues/2921)) ([aeb0df8](https://github.com/Unique-AG/ai/commit/aeb0df8994a968cb30785a683dc774289abb7aa8))
* **sdk:** share the MCP citation extractor and keep unique://content links [UN-30283] ([#2874](https://github.com/Unique-AG/ai/issues/2874)) ([a5bdee1](https://github.com/Unique-AG/ai/commit/a5bdee1b6e38d9a81ad70a2e635c0fa7f2557cb0))
* **sdk:** stop an abandoned assistant turn [UN-30319] ([#2848](https://github.com/Unique-AG/ai/issues/2848)) ([c63c5bf](https://github.com/Unique-AG/ai/commit/c63c5bf438bbbdf8e281b6b080ea2d94696282e3))
* **sdk:** write web citations to a given refs log and run all web queries at once [UN-29879] ([#2845](https://github.com/Unique-AG/ai/issues/2845)) ([262c170](https://github.com/Unique-AG/ai/commit/262c170aa98491b2cff4a0ce5e0c74af07afef3b))


### Bug Fixes

* **orchestrator:** limit, retry and cache skill file downloads [UN-30534] ([#2869](https://github.com/Unique-AG/ai/issues/2869)) ([b7cf94e](https://github.com/Unique-AG/ai/commit/b7cf94e3d55bd153faf4b49a9523e571c692df23))
* **sdk:** cite every linked MCP record, including Atlassian searches, with its own web link ([#2812](https://github.com/Unique-AG/ai/issues/2812)) ([f4a5222](https://github.com/Unique-AG/ai/commit/f4a52220250cede97ba6838ddba271e69a16c078))
* **sdk:** keep user_id and company_id on API-built objects [UN-30307] ([#2852](https://github.com/Unique-AG/ai/issues/2852)) ([a15d820](https://github.com/Unique-AG/ai/commit/a15d8209df7891076a01820e77477540d09e282e))
* **sdk:** stop logging request query strings [UN-29153] ([#2860](https://github.com/Unique-AG/ai/issues/2860)) ([736dce7](https://github.com/Unique-AG/ai/commit/736dce7e6658faf87cb06350aafcd4ac484d0b5e))


### Miscellaneous

* arm release 2026.50.0 ([32ba2fe](https://github.com/Unique-AG/ai/commit/32ba2fe1069cc772127bab1b2794318eb6d3d167))

## [2026.48.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.46.0...unique-sdk-v2026.48.0) (2026-11-20)


### Features

* **cli:** accept several queries in one knowledge base search call [UN-28777] ([#2764](https://github.com/Unique-AG/ai/issues/2764)) ([45e6977](https://github.com/Unique-AG/ai/commit/45e6977520a741746b72cf4ac93c93abffd34625))
* **cli:** delete one agentic table row by id [UN-28733] ([#2799](https://github.com/Unique-AG/ai/issues/2799)) ([5a3632e](https://github.com/Unique-AG/ai/commit/5a3632e3cd66be7e34b4282942e52b6788887be2))
* **sdk:** add the ProjectMemory resource [UN-29194] ([#2831](https://github.com/Unique-AG/ai/issues/2831)) ([8d7e135](https://github.com/Unique-AG/ai/commit/8d7e135d5241f32fe475c5e9194fdbcc64b52930))
* **sdk:** record documents unique-cli read returns [UN-29512] ([#2768](https://github.com/Unique-AG/ai/issues/2768)) ([bf3f81c](https://github.com/Unique-AG/ai/commit/bf3f81c8d0f6f2854de035b939d2671872a7f23f))


### Bug Fixes

* **cli:** describe uploaded-search per message, not per task [UN-26588] ([#2744](https://github.com/Unique-AG/ai/issues/2744)) ([2b41e90](https://github.com/Unique-AG/ai/commit/2b41e90e3e984a186dab2205d112f5980760b78d))
* **cli:** show results when a search call has several queries [UN-29738] ([#2789](https://github.com/Unique-AG/ai/issues/2789)) ([1d1bd2e](https://github.com/Unique-AG/ai/commit/1d1bd2edaf5cb780a1bedc5ffa2566b2754de349))
* **sdk:** say MCP citation numbers are chat-wide in the unique-cli-mcp skill [UN-29474] ([#2751](https://github.com/Unique-AG/ai/issues/2751)) ([33f90b4](https://github.com/Unique-AG/ai/commit/33f90b469798fdf8bcf8b58ce9e6c3b7cc48969f))


### Miscellaneous

* arm release 2026.48.0 ([5e94685](https://github.com/Unique-AG/ai/commit/5e946853ffddd477ce2af22aa5077a48e3a89c1f))

## [2026.46.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.44.0...unique-sdk-v2026.46.0) (2026-11-06)


### Features

* **sdk, toolkit, orchestrator:** generate a short title for new chats ([#2651](https://github.com/Unique-AG/ai/issues/2651)) ([b157977](https://github.com/Unique-AG/ai/commit/b1579770d3390c1ec145fa1f56c978a52ee8623a))
* **sdk:** let unique-cli cite take several files in one call [UN-27925] ([#2666](https://github.com/Unique-AG/ai/issues/2666)) ([c19f2fe](https://github.com/Unique-AG/ai/commit/c19f2fe464ae90dac40808af88ad57f9d3053eb1))


### Bug Fixes

* **cli:** honor excluded knowledge-base folders [UN-28458] ([#2662](https://github.com/Unique-AG/ai/issues/2662)) ([8624a5a](https://github.com/Unique-AG/ai/commit/8624a5a8cd821ea1d3b8406b3cd739552180a6cb))
* **cli:** keep ls, cd and search --folder inside the scopeIds allow-list [UN-28458] ([#2694](https://github.com/Unique-AG/ai/issues/2694)) ([7d3c2f5](https://github.com/Unique-AG/ai/commit/7d3c2f5c8c885dd9d7034907a7c7f08b9346fe2b))
* **cli:** make outbound text editable in the elicitation skill [UN-27939] ([#2655](https://github.com/Unique-AG/ai/issues/2655)) ([b730af9](https://github.com/Unique-AG/ai/commit/b730af9b3baca3a23aea7af3573d53f9de9e673d))


### Miscellaneous

* arm release 2026.46.0 ([0a6e2c9](https://github.com/Unique-AG/ai/commit/0a6e2c9b101fd5fa00919a5b2eb5b81994215fed))

## [2026.44.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.42.0...unique-sdk-v2026.44.0) (2026-10-23)


### Features

* **cli:** accept several queries in one web-search call [UN-27454] ([#2572](https://github.com/Unique-AG/ai/issues/2572)) ([88ecd6a](https://github.com/Unique-AG/ai/commit/88ecd6a355c630d716a8ab53a3d68af1948fb905))
* **sdk, toolkit:** raise LanguageModelCallError from the LLM error contract ([#2603](https://github.com/Unique-AG/ai/issues/2603)) ([f61ca2d](https://github.com/Unique-AG/ai/commit/f61ca2d94cd76978a00b81c6024ecea5736b41b2))
* **sdk:** add optional `excludeGptRequest` to `Message.list` and ([dd38954](https://github.com/Unique-AG/ai/commit/dd38954fce2063d7c243cb94223450cc8b49575f))
* **sdk:** add timezone to scheduled tasks and CLI [UN-26399] ([#2593](https://github.com/Unique-AG/ai/issues/2593)) ([db1d570](https://github.com/Unique-AG/ai/commit/db1d570f5a2506d85457a61b7c98986cd9c9795b))
* **sdk:** create Conduct spaces and attach MCP servers [UN-27208] ([#2547](https://github.com/Unique-AG/ai/issues/2547)) ([426c594](https://github.com/Unique-AG/ai/commit/426c5944c5d4f0799a81dadb1c0c705d83a180e6))
* **search:** add merge strategy and score options ([#2565](https://github.com/Unique-AG/ai/issues/2565)) ([5d71779](https://github.com/Unique-AG/ai/commit/5d71779b93aced9e08fed0a6222980c49b94fd16))
* **unique_sdk:** Briefing GET/DELETE and upsert title (UN-21011) ([#1719](https://github.com/Unique-AG/ai/issues/1719)) ([c47e303](https://github.com/Unique-AG/ai/commit/c47e3036d547dfb4505053a5bb0b76c09c307757))


### Bug Fixes

* **cli:** bound filename resolve to stop whole-KB scans [UN-26945] ([#2561](https://github.com/Unique-AG/ai/issues/2561)) ([42df03e](https://github.com/Unique-AG/ai/commit/42df03ec3ec0cf86e6cf7aecceb2abf561187f36))
* **cli:** exit 1 when unique-cli mcp fails [UN-27061] ([#2558](https://github.com/Unique-AG/ai/issues/2558)) ([b578bc7](https://github.com/Unique-AG/ai/commit/b578bc75eca45de781a7fc710475dc94f01a60e3))
* **cli:** exit non-zero when mkdir, upload, or ls fails [UN-26713] ([#2553](https://github.com/Unique-AG/ai/issues/2553)) ([dbab9f3](https://github.com/Unique-AG/ai/commit/dbab9f34ae4f055750edcde0f94979d547b44379))
* **cli:** list folder files without company-wide content read [UN-26552] ([#2596](https://github.com/Unique-AG/ai/issues/2596)) ([34299cc](https://github.com/Unique-AG/ai/commit/34299ccff4a6e982d84eba10339e1af595b7f01c))
* **cli:** resolve absolute mkdir paths [UN-26812] ([#2542](https://github.com/Unique-AG/ai/issues/2542)) ([8b225bf](https://github.com/Unique-AG/ai/commit/8b225bfcc011d52f5734e13a45b37a2efd06523b))
* **orchestrator:** prevent parallel tool context overflow [UN-27401] ([#2575](https://github.com/Unique-AG/ai/issues/2575)) ([95ec9ec](https://github.com/Unique-AG/ai/commit/95ec9ec8bc94033dea7e04c045fac6783327750f))
* **sdk:** make unique-cli ls pageable and flag truncated output ([#2609](https://github.com/Unique-AG/ai/issues/2609)) ([99bb57a](https://github.com/Unique-AG/ai/commit/99bb57a4732c3ca5f87c35a66102a0953d7fa72d))
* **toolkit:** skip stored gptRequest when loading chat history [UN-27512] ([#2602](https://github.com/Unique-AG/ai/issues/2602)) ([dd38954](https://github.com/Unique-AG/ai/commit/dd38954fce2063d7c243cb94223450cc8b49575f))


### Miscellaneous

* arm release 2026.44.0 ([4580110](https://github.com/Unique-AG/ai/commit/45801105f80b0faa89d69d19917913c7c6b093aa))

## [2026.42.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.40.0...unique-sdk-v2026.42.0) (2026-10-09)


### Features

* **agentic_table:** support overwriting Answer Library rows in place [UN-26688] ([#2515](https://github.com/Unique-AG/ai/issues/2515)) ([6cf8f9c](https://github.com/Unique-AG/ai/commit/6cf8f9c8a7584a37a77e4bbc626570dd59b03d1c))
* **cli:** add agentic-table set-cell ([#2507](https://github.com/Unique-AG/ai/issues/2507)) ([678905f](https://github.com/Unique-AG/ai/commit/678905fa0e3d9f090e493d6f0376daab12eb0ef1))
* **toolkit:** add GPT-6.1 Sol model info ([#2496](https://github.com/Unique-AG/ai/issues/2496)) ([e18ad7d](https://github.com/Unique-AG/ai/commit/e18ad7d24f556193edfa4055b0d8586a1551bd09))


### Bug Fixes

* **cli:** keep knowledge base commands out of skill folders [UN-25784] ([#2504](https://github.com/Unique-AG/ai/issues/2504)) ([49cbaf6](https://github.com/Unique-AG/ai/commit/49cbaf6bb7ab6020b7606c09acf966c8b441fab3))
* **cli:** revert keep knowledge base commands out of skill folders [UN-25784] ([#2533](https://github.com/Unique-AG/ai/issues/2533)) ([df0cd77](https://github.com/Unique-AG/ai/commit/df0cd778c909f6a43a40ce280104341c1504fe09))
* **sdk:** record MCP tool replies whole for the grounding judge [UN-26481] ([#2486](https://github.com/Unique-AG/ai/issues/2486)) ([0d73b6d](https://github.com/Unique-AG/ai/commit/0d73b6d504906653d7e84f72bd1865160ed8bbe6))


### Miscellaneous

* arm release 2026.42.0 ([da4063c](https://github.com/Unique-AG/ai/commit/da4063cd617b6c3cd03019735a1fc8d34a574538))

## [2026.40.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.38.0...unique-sdk-v2026.40.0) (2026-09-24)


### Features

* **agentic_table:** support emitLibrarySheetVerifiedEvent on bulk row status updates [UN-26243] ([#2474](https://github.com/Unique-AG/ai/issues/2474)) ([25f90d7](https://github.com/Unique-AG/ai/commit/25f90d7fded0dd33028cca206e22e705fef6c332))
* **sdk:** add context memory resource ([#2453](https://github.com/Unique-AG/ai/issues/2453)) ([3cab893](https://github.com/Unique-AG/ai/commit/3cab8936a9ba8bf4eed76ba43c2ea87fcefb3323))
* **sdk:** Have scheduled task skill set name and use L for last day of the month [UN-26193] ([#2464](https://github.com/Unique-AG/ai/issues/2464)) ([ef94971](https://github.com/Unique-AG/ai/commit/ef9497114bfe1602631572694de94e1e8ff9db43))
* **toolkit:** add system-interrupted turn marker and CANCELLED log status [UN-24137] ([#2455](https://github.com/Unique-AG/ai/issues/2455)) ([45ed838](https://github.com/Unique-AG/ai/commit/45ed83849b5cdcff50565da4ce7e783e43690294))
* **unique_sdk:** add Space.update_chat to rename a chat [UN-25189] ([#2465](https://github.com/Unique-AG/ai/issues/2465)) ([f8b016d](https://github.com/Unique-AG/ai/commit/f8b016d96f7ce0cbfc3e5070334d7a26fa865cf9))


### Bug Fixes

* **cli:** anchor citation manifests to the workspace root [UN-25672] ([#2451](https://github.com/Unique-AG/ai/issues/2451)) ([412fa81](https://github.com/Unique-AG/ai/commit/412fa81343039c44b2108b4e59d7aaf8d87cb8c3))
* **sdk:** cite each MCP item and keep its link ([#2473](https://github.com/Unique-AG/ai/issues/2473)) ([40b9c65](https://github.com/Unique-AG/ai/commit/40b9c653b7106806a0cfa639a3124b17a100eef6))


### Miscellaneous

* arm release 2026.40.0 ([f4a6377](https://github.com/Unique-AG/ai/commit/f4a6377a9e39f6bf9da0289d790f8f80e1bb89ed))

## [2026.38.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.36.0...unique-sdk-v2026.38.0) (2026-09-10)


### Features

* **sdk:** add chat ID to ingestion state updates ([#2396](https://github.com/Unique-AG/ai/issues/2396)) ([de19225](https://github.com/Unique-AG/ai/commit/de1922545dff3158e3614e2b0a06acbffc90a570))
* **toolkit:** add optional userAbortedAt on magic table sheet [UN-25482] ([#2404](https://github.com/Unique-AG/ai/issues/2404)) ([5eb2ddc](https://github.com/Unique-AG/ai/commit/5eb2ddc0921abe2984f0746a95ed6dc6a867e498))


### Bug Fixes

* **sdk:** exit non-zero on schedule CLI API errors ([#2408](https://github.com/Unique-AG/ai/issues/2408)) ([959b207](https://github.com/Unique-AG/ai/commit/959b207698f388d4167b89ea89b36538ccaa4496))


### Miscellaneous

* arm release 2026.38.0 ([c827b03](https://github.com/Unique-AG/ai/commit/c827b03349c0f510c235b55762386a36f93910b1))

## [2026.36.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.34.0...unique-sdk-v2026.36.0) (2026-08-31)


### Features

* **sdk:** add languageModel parameter support to Space.create_message ([#2343](https://github.com/Unique-AG/ai/issues/2343)) ([3e1fab2](https://github.com/Unique-AG/ai/commit/3e1fab2fb57769eae7853fd96cd43e6bebdca57c))
* **toolkit:** add bulk library-sheet-row verified metadata [UN-24872] ([#2342](https://github.com/Unique-AG/ai/issues/2342)) ([ec43a7b](https://github.com/Unique-AG/ai/commit/ec43a7b067f0546f768633db88aa263b4c0d30f0))
* **toolkit:** add magic-table bulk rerun-rows event schema [UN-24275] ([#2340](https://github.com/Unique-AG/ai/issues/2340)) ([16e8838](https://github.com/Unique-AG/ai/commit/16e88389bc58ea122fda5a86bd09961d6664173f))


### Bug Fixes

* **cli:** resolve preboot chat-id placeholders via turn-identity file ([#2360](https://github.com/Unique-AG/ai/issues/2360)) ([e42e3cc](https://github.com/Unique-AG/ai/commit/e42e3cc56a69d390c4dbf48533e1ad14d0aab131))
* **sdk:** stream blob downloads to disk instead of buffering in RAM ([#2344](https://github.com/Unique-AG/ai/issues/2344)) ([a8df392](https://github.com/Unique-AG/ai/commit/a8df39258e8213f90032f591b75b001c791ddd9f))


### Miscellaneous

* arm release 2026.36.0 ([7882253](https://github.com/Unique-AG/ai/commit/788225328a78ebc31e264e085d3d843e145063fb))

## [2026.34.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.32.0...unique-sdk-v2026.34.0) (2026-08-14)


### ⚠ BREAKING CHANGES

* **sdk:** `AgenticTable.get_sheet_data` no longer accepts `scopeToAssignedRows`; `AgenticTableService.get_sheet` no longer accepts `scope_to_assigned_rows`. Default behavior was already unscoped at the client; gateway-side scoping remains automatic.

### Features

* **agentic-table:** add row-metadata write to SDK and toolkit ([#2245](https://github.com/Unique-AG/ai/issues/2245)) ([eafb152](https://github.com/Unique-AG/ai/commit/eafb152c222ed3648d137707cdc1154f77c61734))
* **sdk:** align Space.create_message params with OpenAPI ([#2257](https://github.com/Unique-AG/ai/issues/2257)) ([01b0039](https://github.com/Unique-AG/ai/commit/01b003971c586a661d6171e7c266dc56886ff28e))
* **sdk:** type the full folder ingestion config [UN-24141] ([#2256](https://github.com/Unique-AG/ai/issues/2256)) ([8026114](https://github.com/Unique-AG/ai/commit/8026114e6ca69606606c909b651c09eb29b65d46))


### Bug Fixes

* **sdk:** bound and validate direct-to-blob transfers in file_io [UN-23833] ([#2228](https://github.com/Unique-AG/ai/issues/2228)) ([1cb0f42](https://github.com/Unique-AG/ai/commit/1cb0f42da7725d89c249601383096f073cccd9ff))
* **toolkit:** attribute secondary LLM usage [UN-20749] ([#2235](https://github.com/Unique-AG/ai/issues/2235)) ([e807508](https://github.com/Unique-AG/ai/commit/e80750874d6379b67ffefdb28e7857a923209ad1))


### Miscellaneous

* arm release 2026.34.0 ([994fbe8](https://github.com/Unique-AG/ai/commit/994fbe88cd4873caa0c8319489e72bb25ac159dc))
* **sdk:** remove unused scopeToAssignedRows from sheet reads ([#2241](https://github.com/Unique-AG/ai/issues/2241)) ([08f1fb2](https://github.com/Unique-AG/ai/commit/08f1fb2ef2d55e12728bb829a4bd5b0112b18403))

## [2026.32.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.30.0...unique-sdk-v2026.32.0) (2026-07-31)


### Features

* **cli:** agentic-table read commands (get-sheet, get-cell, cell-history) [UN-22199] ([#2101](https://github.com/Unique-AG/ai/issues/2101)) ([7ac1bc2](https://github.com/Unique-AG/ai/commit/7ac1bc268417e892ba0bd4e0e2dd5d9f6e8db274))
* **cli:** agentic-table rerun-row for re-answering a single row [UN-22201] ([#2173](https://github.com/Unique-AG/ai/issues/2173)) ([2199613](https://github.com/Unique-AG/ai/commit/2199613af689e7dbed5fa822b7e273fa15146430))
* **cli:** agentic-table write commands (create-sheet, import, export) [UN-22200] ([#2168](https://github.com/Unique-AG/ai/issues/2168)) ([6aeae9e](https://github.com/Unique-AG/ai/commit/6aeae9ee55d4107746fcf2203a0715b191698ab2))
* **sdk:** harden elicit ask for supervised waits ([#2171](https://github.com/Unique-AG/ai/issues/2171)) ([5efb3e4](https://github.com/Unique-AG/ai/commit/5efb3e4d6e93bb0894a99acf44d3f84db35e9e38))
* **sdk:** thread chatId through web-search CLI/SDK to activate node-chat Web Search toggle guard ([#2135](https://github.com/Unique-AG/ai/issues/2135)) ([583c75b](https://github.com/Unique-AG/ai/commit/583c75ba582089e94c469472a32758095bc55b92))
* Token count analytics ([#2112](https://github.com/Unique-AG/ai/issues/2112)) ([f475dc4](https://github.com/Unique-AG/ai/commit/f475dc4606dd723e0fecfcdd09ace2f9c329e960))


### Bug Fixes

* **ai-modules:** improve elicitation skill ([#2145](https://github.com/Unique-AG/ai/issues/2145)) ([599371f](https://github.com/Unique-AG/ai/commit/599371f1d0fb25cdb32234b6b6b336ecb4e44cc2))
* **cli:** choose cite --read-method by modality read, not page location [UN-23250] ([#2147](https://github.com/Unique-AG/ai/issues/2147)) ([aea070e](https://github.com/Unique-AG/ai/commit/aea070e1df7b0faa9321130e1e61c5f8aa853be9))
* **sdk:** elicit-wait PENDING timeout message must instruct polling again [UN-23181] ([#2113](https://github.com/Unique-AG/ai/issues/2113)) ([848de2d](https://github.com/Unique-AG/ai/commit/848de2d482d0807dd400848a43d311914b0cf688))
* **unique_sdk:** chat-monotonic MCP source numbering and richer citation sources [UN-23199] ([#2131](https://github.com/Unique-AG/ai/issues/2131)) ([81a770d](https://github.com/Unique-AG/ai/commit/81a770d47bc73602fb9449ef3285e47c06daba9f))
* **unique_sdk:** keep crawl-error payloads out of the web-refs manifest [UN-23356] ([#2150](https://github.com/Unique-AG/ai/issues/2150)) ([ea220ff](https://github.com/Unique-AG/ai/commit/ea220ffcb4737ca835bfa618d1f7b890ff2ca2b0))
* **unique_sdk:** UN-23307 redact request payload debug logs by default ([#2143](https://github.com/Unique-AG/ai/issues/2143)) ([30e5886](https://github.com/Unique-AG/ai/commit/30e5886493c223f823b4e9f81bd81b59fcc21a52))


### Miscellaneous

* arm release 2026.32.0 ([6084f04](https://github.com/Unique-AG/ai/commit/6084f0413c8611f1493a00288e4b69797198c3cd))

## [2026.30.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.28.0...unique-sdk-v2026.30.0) (2026-07-17)


### Features

* **agentic-table:** SDK + toolkit wrappers for the public sheet lifecycle (UBP CLI, R1) ([#2052](https://github.com/Unique-AG/ai/issues/2052)) ([6762d3e](https://github.com/Unique-AG/ai/commit/6762d3ec9a87624986e98487640742dba01d2b2a))
* **cli:** split uploaded-search into its own gated skill [UN-21780] ([#1995](https://github.com/Unique-AG/ai/issues/1995)) ([a08b7ee](https://github.com/Unique-AG/ai/commit/a08b7ee11749e582f86241c54f19a6061708feef))
* **mcp:** config-driven reference mapping for MCP list-result citations ([#1994](https://github.com/Unique-AG/ai/issues/1994)) ([e05cb21](https://github.com/Unique-AG/ai/commit/e05cb21f8497b4755e114bfaa84ff1f51b1df0d3))
* **sdk:** record per-item text in MCP refs manifest for citation grounding [UN-22762] ([#2034](https://github.com/Unique-AG/ai/issues/2034)) ([3ee8af2](https://github.com/Unique-AG/ai/commit/3ee8af26bd061fe0cb41c217836712552cb9d2ef))
* **unique_toolkit:** expose per-invocation LLM usage with model identity [UN-20907] (1/3) ([#2051](https://github.com/Unique-AG/ai/issues/2051)) ([9d2d89a](https://github.com/Unique-AG/ai/commit/9d2d89a379e2dcda3833d6fe5eaf4c488a50079b))


### Bug Fixes

* **cli:** resolve message ID from per-turn identity file [UN-22947] ([#2058](https://github.com/Unique-AG/ai/issues/2058)) ([633a66c](https://github.com/Unique-AG/ai/commit/633a66cac81fb9c528e271fa9bd9f758735dab46))
* **sdk:** send explicit scopeIds null for unscoped CLI search [UN-22753] ([#2030](https://github.com/Unique-AG/ai/issues/2030)) ([6768162](https://github.com/Unique-AG/ai/commit/6768162fbb276110569d588f6db34a3e39b0f733))
* **unique_toolkit:** add OVERLAPS/NOT_OVERLAPS UniqueQL operators ([#2028](https://github.com/Unique-AG/ai/issues/2028)) ([bfc33db](https://github.com/Unique-AG/ai/commit/bfc33dbdc8a1d913c1d23c5fe31f15f9fc3bbe29))


### Miscellaneous

* arm release 2026.30.0 ([94e018f](https://github.com/Unique-AG/ai/commit/94e018fa010fb5a0ffd8f449cf078c604b7c12ee))

## [2026.28.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.26.0...unique-sdk-v2026.28.0) (2026-07-03)


### Features

* carry MCP reference enrichment fields end to end [UN-22310] ([#1953](https://github.com/Unique-AG/ai/issues/1953)) ([ea4c147](https://github.com/Unique-AG/ai/commit/ea4c1477137fa01ee7c7f6ebc7043cbec37abdd8))
* **cli:** browser steering command (unique-cli browser) ([#1986](https://github.com/Unique-AG/ai/issues/1986)) ([cf3e855](https://github.com/Unique-AG/ai/commit/cf3e8550e6e9f99393dd72f1c183223e682e105a))
* **cli:** per-task uploaded documents via uploaded-search [UN-21780] ([#1965](https://github.com/Unique-AG/ai/issues/1965)) ([e91c2a7](https://github.com/Unique-AG/ai/commit/e91c2a7c1483987cfb7ed4a56a38dd53f3cdfbbd))
* **cli:** scope read/cite/ls/download to per-message metadata filter (UN-21780) ([#1868](https://github.com/Unique-AG/ai/issues/1868)) ([982ef65](https://github.com/Unique-AG/ai/commit/982ef651a4a574ff5aff3ffabb915698fc9ea124))
* **cli:** share record_mcp_citations for tools-mode MCP referencing [UN-22484] ([#1972](https://github.com/Unique-AG/ai/issues/1972)) ([9e8c4be](https://github.com/Unique-AG/ai/commit/9e8c4bea080cf6e5efe5b826c1f807648c35278e))
* **dci:** cite read-method taxonomy + multimodal hallucination context [UN-21765] ([#1895](https://github.com/Unique-AG/ai/issues/1895)) ([b02fdcb](https://github.com/Unique-AG/ai/commit/b02fdcb7eb3b625a9f8da4f006b548428d048542))
* **mcp:** reference + groundedness support for MCP tool results ([#1896](https://github.com/Unique-AG/ai/issues/1896)) ([84eb29d](https://github.com/Unique-AG/ai/commit/84eb29d309880fdf887be48902a77b46c587287e))
* **sdk, toolkit:** allow segment_kind on message modify (UN-22153) ([#1992](https://github.com/Unique-AG/ai/issues/1992)) ([4c62b84](https://github.com/Unique-AG/ai/commit/4c62b84b68f61966784365be1744f564a9e53859))
* **sdk:** autoapprove elicitation ([#1940](https://github.com/Unique-AG/ai/issues/1940)) ([6b36cc7](https://github.com/Unique-AG/ai/commit/6b36cc7f9285f72af4b77c86947834c908d95162))
* **sdk:** forward chatId/spaceId headers on browser bridge calls ([#1996](https://github.com/Unique-AG/ai/issues/1996)) ([9a3a792](https://github.com/Unique-AG/ai/commit/9a3a792f2c6b7cfa1fcfb32e09a63f37d807f619))
* **sdk:** move folder api ([#1897](https://github.com/Unique-AG/ai/issues/1897)) ([6ea7d02](https://github.com/Unique-AG/ai/commit/6ea7d02ebc4b7f6d7581466948a80258c438af78))
* **sdk:** sub-agents ([#1926](https://github.com/Unique-AG/ai/issues/1926)) ([6255e50](https://github.com/Unique-AG/ai/commit/6255e50fd2f93bf309e149cd498135efd9e75904))
* **toolkit:** add segment_kind/response_turn_id params to create_assistant_message_async [UN-22064] ([#1948](https://github.com/Unique-AG/ai/issues/1948)) ([6784095](https://github.com/Unique-AG/ai/commit/6784095781676a034a4d0020b669e366f397e4e6))
* **uqadm:** wire assistantPrompts through upsert and migrate [UN-22129] ([#1903](https://github.com/Unique-AG/ai/issues/1903)) ([eb78043](https://github.com/Unique-AG/ai/commit/eb7804328152458a4e6bc10ff744c6577fc0d195))


### Bug Fixes

* **cli:** file upload ([#1924](https://github.com/Unique-AG/ai/issues/1924)) ([ac86b3b](https://github.com/Unique-AG/ai/commit/ac86b3b7dc72cfc2d1a86c51342f002f72199bc5))
* **uqadm:** migrate user model selection settings [UN-22297] ([#1943](https://github.com/Unique-AG/ai/issues/1943)) ([d31d637](https://github.com/Unique-AG/ai/commit/d31d637c2d854f93e878ecd1f20b5b92489fbc90))


### Miscellaneous

* arm release 2026.28.0 ([e890f5e](https://github.com/Unique-AG/ai/commit/e890f5ecc6217d885dbdb4a3d6f093237320e1bd))

## [2026.26.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.24.0...unique-sdk-v2026.26.0) (2026-06-22)


### Features

* **cli:** add page-range filtering to unique-cli read ([#1847](https://github.com/Unique-AG/ai/issues/1847)) ([aba3d50](https://github.com/Unique-AG/ai/commit/aba3d50a4486e91892ef1de7253e78fef516ce4a))
* **cli:** add unique-cli read command for indexed chunk retrieval ([#1833](https://github.com/Unique-AG/ai/issues/1833)) ([43d4367](https://github.com/Unique-AG/ai/commit/43d4367a43eaaf9bb580d7a0e33028dd386b4bd4))
* **sdk:** add chat_id parameter to update_content function ([#1861](https://github.com/Unique-AG/ai/issues/1861)) ([66f537b](https://github.com/Unique-AG/ai/commit/66f537b112024a86c90ca4fb8ab21fbb0957dbc8))
* **sdk:** add scopeToAssignedRows for magic table sheet reads ([#1808](https://github.com/Unique-AG/ai/issues/1808)) ([c7c4bc9](https://github.com/Unique-AG/ai/commit/c7c4bc9ef32ae210becdce71d150ce2e30699eb0))
* **unique_sdk:** add dynamic frontend CLI support ([#1837](https://github.com/Unique-AG/ai/issues/1837)) ([5624ccb](https://github.com/Unique-AG/ai/commit/5624ccb3badc1637a6f54a60012e17a11878be75))
* **unique-sdk-cli:** add dynamic frontend delete ([#1873](https://github.com/Unique-AG/ai/issues/1873)) ([3db8e8a](https://github.com/Unique-AG/ai/commit/3db8e8aa91c57c342454b360b862ff9e15671e38))
* **unique-sdk-cli:** support versioned file uploads ([#1840](https://github.com/Unique-AG/ai/issues/1840)) ([9adc16c](https://github.com/Unique-AG/ai/commit/9adc16cff70bf3a52dd06b65d8ac08486eb25163))
* **unique-sdk-cli:** surface dynamic frontend view and config/share urls ([#1871](https://github.com/Unique-AG/ai/issues/1871)) ([0cc434c](https://github.com/Unique-AG/ai/commit/0cc434c93c7183765e11f2d2fe64fb22cbb86935))


### Bug Fixes

* **sdk:** filter nullable request headers ([#1906](https://github.com/Unique-AG/ai/issues/1906)) ([8d20580](https://github.com/Unique-AG/ai/commit/8d20580f2a3e0aff5d1915f5597e2a71e1efad16))
* **sdk:** omit versioningEnabled when None on file upload ([#1857](https://github.com/Unique-AG/ai/issues/1857)) ([a2203a5](https://github.com/Unique-AG/ai/commit/a2203a56b19201809f0d932ed726fea622752594))
* **unique-sdk-cli:** extend elicitation wait timeout ([#1853](https://github.com/Unique-AG/ai/issues/1853)) ([e1d3b30](https://github.com/Unique-AG/ai/commit/e1d3b3044b39f3da49a59e98b9acd5596a4998a6))
* **unique-sdk-cli:** include dynamic frontend space urls ([#1869](https://github.com/Unique-AG/ai/issues/1869)) ([6cb86b1](https://github.com/Unique-AG/ai/commit/6cb86b1a1ded8a552dd9f264eb4bc028196d8b5a))


### Miscellaneous

* arm release 2026.26.0 ([d3c79b3](https://github.com/Unique-AG/ai/commit/d3c79b385f2714ab9c6237a545da21dea0cfb34a))

## [2026.24.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.22.0...unique-sdk-v2026.24.0) (2026-06-04)


### Features

* **cli:** add unique-cli cite command for file page citation declarations [UN-21284] ([#1774](https://github.com/Unique-AG/ai/issues/1774)) ([2d46309](https://github.com/Unique-AG/ai/commit/2d46309a8aec2f68650932b76dd2fcec087ecc94))
* include subagent into conduct ([#1740](https://github.com/Unique-AG/ai/issues/1740)) ([3d4faae](https://github.com/Unique-AG/ai/commit/3d4faaef05729f44acee7c4acf06e610a2dbe8c3))
* **unique-toolkit:** allow sub-agents to take orchestrator control ([#1737](https://github.com/Unique-AG/ai/issues/1737)) ([cd711ce](https://github.com/Unique-AG/ai/commit/cd711ced727dc1f1c3440274c141da4b24337ad7))
* **web-search:** add citation manifest support ([#1733](https://github.com/Unique-AG/ai/issues/1733)) ([230b3d4](https://github.com/Unique-AG/ai/commit/230b3d4ee7bb4cfc1369b695e0cbbabac4908832))


### Bug Fixes

* remove empty bearer in header for httpx cli calls ([#1747](https://github.com/Unique-AG/ai/issues/1747)) ([9915515](https://github.com/Unique-AG/ai/commit/9915515ff830d58e0e9a653caaf367b58eef01a2))
* **short-term-memory:** return None instead of crashing on empty SDK response ([#1730](https://github.com/Unique-AG/ai/issues/1730)) ([3fa5bc0](https://github.com/Unique-AG/ai/commit/3fa5bc0e33d50dca26792eed5652409d695a03e7))


### Miscellaneous

* arm release 2026.24.0 ([2b3ff5d](https://github.com/Unique-AG/ai/commit/2b3ff5d2e13c4c98cd0012f0306db10f980aa886))

## [2026.22.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.20.0...unique-sdk-v2026.22.0) (2026-05-21)


### Bug Fixes

* **security:** address Dependabot pillow alerts and CodeQL finding ([#1617](https://github.com/Unique-AG/ai/issues/1617)) ([6e49fcb](https://github.com/Unique-AG/ai/commit/6e49fcbf59fd6e93e36326869038b1f89f4c23d0))


### Miscellaneous

* arm release 2026.22.0 ([3fe07bd](https://github.com/Unique-AG/ai/commit/3fe07bdafc85a45f8275a18b72f6ebe766c15464))

## [2026.20.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v2026.18.0...unique-sdk-v2026.20.0) (2026-05-08)


### Features

* **sdk:** Add Analytics Order API and run utility ([#1503](https://github.com/Unique-AG/ai/issues/1503)) ([01f37aa](https://github.com/Unique-AG/ai/commit/01f37aa3666b66a19cb22a5636c734f57a1d0f17))
* **sdk:** add missing docs ([#1500](https://github.com/Unique-AG/ai/issues/1500)) ([73c0dcd](https://github.com/Unique-AG/ai/commit/73c0dcd7d37deb36a55d1483f64e6ae09fdb9df5))
* **sdk:** Add Module API resource for managing assistant modules ([#1471](https://github.com/Unique-AG/ai/issues/1471)) ([b376a1d](https://github.com/Unique-AG/ai/commit/b376a1d460d52f2d34181dda801fa63111b43909))
* **sdk:** add WebSearch / WebCrawl resources and unique-cli web-search ([#1611](https://github.com/Unique-AG/ai/issues/1611)) ([2cc2fab](https://github.com/Unique-AG/ai/commit/2cc2fab0c3e19806c1797ae7b169fd71acee35e4))
* **sdk:** allow download_content to write to caller-specified target_path ([#1585](https://github.com/Unique-AG/ai/issues/1585)) ([df57cc9](https://github.com/Unique-AG/ai/commit/df57cc9610d7065fd0292a6b4211406d37c3e89c))
* **sdk:** Briefing API resource and PUT HTTP support ([#1574](https://github.com/Unique-AG/ai/issues/1574)) ([23455e7](https://github.com/Unique-AG/ai/commit/23455e7e90792767b41e43122230b52f6ef12975))
* **sdk:** rewrite blob upload URLs via INGESTION_UPLOAD_API_URL_INTERNAL ([#1588](https://github.com/Unique-AG/ai/issues/1588)) ([5783fb5](https://github.com/Unique-AG/ai/commit/5783fb5c4d4053ed83a505ce75b3ca271d8d1757))
* **unique-sdk:** derive preview-PDF blob name from content id ([#1532](https://github.com/Unique-AG/ai/issues/1532)) ([d36d130](https://github.com/Unique-AG/ai/commit/d36d130e6c38f781d767c2a53c6bf2ac933c1ccc))
* **unique-skill:** including skill choices to payload ([#1636](https://github.com/Unique-AG/ai/issues/1636)) ([36e8275](https://github.com/Unique-AG/ai/commit/36e82750e89d350e2293b8144035bac903829445))


### Bug Fixes

* **cli:** enforce .unique-search.json scope across search, ls, and write ops ([#1627](https://github.com/Unique-AG/ai/issues/1627)) ([7f0e6ee](https://github.com/Unique-AG/ai/commit/7f0e6eeeb2f67e8cf6ecc131110bc6287755b9b8))


### Miscellaneous

* arm release 2026.20.0 ([#1506](https://github.com/Unique-AG/ai/issues/1506)) ([0820dc9](https://github.com/Unique-AG/ai/commit/0820dc9a1c661470c2ef44ed2eed6830b508ca8d))

## [2026.18.0](https://github.com/Unique-AG/ai/compare/unique-sdk-v0.11.12...unique-sdk-v2026.18.0) (2026-04-23)


### Miscellaneous

* arm release 2026.18.0 ([#1493](https://github.com/Unique-AG/ai/issues/1493)) ([bc435b2](https://github.com/Unique-AG/ai/commit/bc435b2c5838a9e16484fb054beb277b8262c136))

## [0.11.12] - 2026-04-22
- `AgenticTable.GetSheetData`: add `includeSheetMetadata` and `includeRowMetadata` (optional GET query params; `includeRowMetadata` for `GET /magic-table/{tableId}` aligns with in-flight public API work)
- Align other `AgenticTable` request/response types with the public magic-table REST contract (`2023-12-06` / `node-chat`): `RowVerificationStatus` uses `NEEDS_REVIEW` to match `MagicTableRowStatus`; `MagicTableAction` adds `InsertRow` and `GenerateOverview`; `bulk_update_status` adds optional `locked`; `SetArtifact` optional `name`/`mimeType` and `MagicTableArtifactType` including `AGENTIC_REPORT`; `set_activity` returns `MagicTableActivityResponse`, `set_artifact` returns `ColumnMetadataUpdateStatus`; extend cell/sheet TypedDicts (`metaData`, `rowMetadata`, `magicTableSheetMetadata`, optional `chatId` / `magicTableRowCount`); export `AgenticTableCellMetaData`, `MagicTableActivityResponse`, `MagicTableArtifactType`, `MagicTableMetadataEntry`
- Docs: update `agentic_table` reference for the above; add test coverage for `includeSheetMetadata` / `includeRowMetadata` on `get_sheet_data`

## [0.11.11] - 2026-04-22
- Add `Space.get_spaces` / `Space.get_spaces_async` to list spaces with optional name filter and skip/take pagination

## [0.11.10] - 2026-04-21
- Fix `unique-cli mcp` crashing with `AttributeError: isError` on spec-compliant `CallToolResult` responses that only include `content`. `format_mcp_response` now reads `isError`, `name`, and `mcpServerId` defensively via `getattr(..., default)` and accepts a keyword-only `tool_name` fallback so the header stays informative when the server omits `name`
- `cmd_mcp` now threads the parsed payload name into `format_mcp_response` and wraps the final format step in a defensive `try/except` that prints the raw response payload instead of a traceback if the formatter ever errors
- Mark `MCP.isError`, `MCP.name`, `MCP.mcpServerId` as `NotRequired` on the response type to match the MCP spec and the Unique backend's observed behaviour (typing-only change)

## [0.11.9] - 2026-04-21
- Docs: update the `unique-cli-elicitation` skill to require both `--chat-id "$UNIQUE_CHAT_ID"` and `--message-id "$UNIQUE_MESSAGE_ID"` on every `elicit ask` call, explain that every elicitation is anchored to a `(chatId, messageId)` pair in the backend, and document the two new env vars agents should always forward

## [0.11.8] - 2026-04-21
- Workaround for UN-19815: `elicit ask` / `elicit create` now wrap the elicitation in a short-lived placeholder "thinking" timeline (a placeholder `ASSISTANT` message + a `RUNNING` `MessageLog` step) so the chat UI actually renders the elicitation while it is pending. The placeholder is torn down automatically (collapsed or deleted) when the user responds, on timeout, on API error, or on Ctrl-C
- Add `--visible` / `--no-visible`, `--assistant-id`, `--placeholder-text`, `--cleanup` flags to `elicit ask` and `elicit create` in both the one-shot CLI and the REPL shell. The workaround is enabled by default whenever `--chat-id` is passed and `--message-id` is not; pass `--no-visible` to opt out once the UN-19815 UI fix lands
- `elicit wait` and `elicit respond` now auto-clean any placeholder a prior `elicit create --visible` left behind, by reading the placeholder ids back from the elicitation's `metadata`
- Serialize `completedAt` as an ISO-8601 UTC string (not a raw `datetime`) when collapsing the visibility placeholder via `Message.modify`, so the `PATCH /messages/{id}` body is accepted by the backend; without this the placeholder would stay visually "running" after the user responded
- Fix `elicit pending` crashing with `AttributeError: 'list' object has no attribute 'get'` — the backend returns a raw JSON array; both list and dict shapes are now accepted
- Fix `elicit wait` / `elicit ask` never terminating when the user answers — `ACCEPTED` and `REJECTED` are now recognised as terminal statuses alongside `RESPONDED` / `DECLINED` / `CANCELLED` / `EXPIRED` / `COMPLETED`
- Accept `REJECT` as a valid `elicit respond --action` value (forwarded to the backend as `REJECT`)
- Update the `unique-cli-elicitation` skill and the CLI docs page with the new flags and a note on when to turn the workaround off

## [0.11.7] - 2026-04-20
- Chore: exempt `unique-sdk` from the workspace root `exclude-newer` cutoff so recent SDK releases resolve correctly under `UV_NO_SOURCES=1`

## [0.11.6] - 2026-04-20
- Add `mimeType` field to `Content`

## [0.11.5] - 2026-04-16
- Add `elicit` CLI command group with `ask`, `create`, `pending`, `get`, `wait`, `respond` subcommands for both one-shot and interactive REPL modes, wrapping the existing `Elicitation` API resource
- Add `elicit ask` convenience command that creates a FORM elicitation and blocks until the user responds, declines, cancels, or the request expires
- Add formatting helpers for elicitation display (detail view, pending list, response result)
- Add agent skill for elicitation (`unique-cli-elicitation`) so agents route user-facing questions through the platform UI instead of asking in plain chat
- Add `CLI > Elicitation` documentation page and expose it in the mkdocs nav

## [0.11.4] - 2026-04-15
- Chore: standardize pytest configuration across workspace packages

## [0.11.3] - 2026-04-14
- Make `UNIQUE_API_KEY` and `UNIQUE_APP_ID` optional in the CLI — not needed on localhost or in a secured cluster

## [0.11.2] - 2026-04-14
- Chore: add `importlib` import mode to pytest config to prevent namespace collisions
- Chore: update `exclude-newer-package` timestamps and lockfile refresh

## [0.11.1] - 2026-04-09
- Fix stack trace exposure in custom-assistant example: return generic error messages instead of `str(e)` in HTTP responses

## [0.11.0] - 2026-04-09
- Widen `openai` dependency upper bound from `<2` to `<3` to allow openai SDK v2.x (required for litellm security fix)

## [0.10.101] - 2026-04-06
- Fix all `async def` methods in `AgenticTable` that incorrectly called synchronous `_static_request` instead of `await _static_request_async`, blocking the event loop
- Fix `wait_for_ingestion_completion` to use `Content.search_async` instead of synchronous `Content.search`

## [0.10.100] - 2026-04-06
- Fix `Integrated.responses_stream_async` blocking the asyncio event loop by calling synchronous `_static_request` instead of `await _static_request_async` — concurrent coroutines (STM lookups, file downloads, other API calls) were starved for 60-75s per LLM call

## [0.10.99] - 2026-04-02
- Add `ScheduledTask` API resource with full CRUD operations (create, list, retrieve, modify, delete) and async variants
- Add `schedule` CLI command group with `list`, `get`, `create`, `update`, `delete` subcommands for both one-shot and interactive REPL modes
- Add formatting helpers for scheduled task display (detail view and table view)
- Add agent skill for scheduled task management (`unique-cli-scheduled-tasks`)

## [0.10.98] - 2026-04-02
- Chore: migrate to uv workspace; switch local dependency sources from path-based to workspace references

## [0.10.97] - 2026-04-01
- Chore: uv `exclude-newer` (2 weeks) and lockfile refresh

## [0.10.96] - 2026-03-31
- Remove leftover `poetry` references from tox config, CONTRIBUTING.md, and tutorial docs — all replaced with `uv` equivalents

## [0.10.95] - 2026-03-30
- Add `mcp` command to the CLI for calling MCP server tools directly via JSON payload
- Support inline JSON, `--file`, and `--stdin` input modes for MCP tool payloads
- Add Claude Code skill for CLI MCP tool calls (`unique-cli-mcp`)

## [0.10.94] - 2026-03-30
- Add `Benchmarking` functions and script.

## [0.10.93] - 2026-03-25
- Add `Space.create_chat`

## [0.10.92] - 2026-03-19
- Add experimental CLI (`unique-cli`) for interactive file exploration of the Unique knowledge base
- Add `click` as a required dependency for the CLI
- Add Claude Code skills for CLI file management and search

## [0.10.91] - 2026-03-17
- Chore: switch basedpyright to `recommended` mode with zero errors/warnings
- Refactor: replace deprecated `typing` aliases (`Optional`, `List`, `Dict`, `Type`, `typing.Mapping`, `typing.Iterator`) with modern PEP 585/604 equivalents
- Refactor: rename `_ApiVersion` → `ApiVersion`; use `inspect.iscoroutinefunction` instead of deprecated `asyncio.iscoroutinefunction`
- Fix: use `list_result.data` instead of dict-key access in `chat_history` to access typed `ListObject` response

## [0.10.90] - 2026-03-17
- Add `qdrantParams` to `Search.create` for configuring Qdrant search parameters (hnsw_ef, exact, quantization, consistency)

## [0.10.89] - 2026-03-16
- Add `usage: Integrated.Usage | None` field to `ResponsesStreamResult` TypedDict (UN-18040)

## [0.10.88] - 2026-03-12
- Add `MessageTool` API resource for node-chat `POST/GET /messages/tools` (batch create and get by messageIds). Enables toolkit and orchestrator to persist and load tool calls via a dedicated table.

## [0.10.87] - 2026-03-12
- Fix: resolve non-breaking basedpyright errors; modern typing in core modules (`__init__`, `_api_requestor`, `_http_client`)
- Fix: restore strict key access in `AgenticTable.set_multiple_cells` so missing required fields raise `ValueError` instead of silently defaulting (UN-17995)

## [0.10.86] - 2026-03-12
- Fix return type for `Integrated.chat_stream_completion` and `Integrated.chat_stream_completion_async` to correctly reflect `StreamCompletionResult` (message, toolCalls, usage) instead of `Message`

## [0.10.85] - 2026-03-10
- Examples: migrate custom-assistant from Poetry to uv with `src/` layout
- Examples: replace hardcoded credentials in custom-assistant with `os.getenv()` for env-based configuration
- Examples: fix Ollama import (`langchain.llms` → `langchain_community.llms`) and add langchain dependencies

## [0.10.84] - 2026-03-03
- Build: migrate from Poetry to uv (PEP 621 `pyproject.toml`, `uv.lock`)

## [0.10.83] - 2026-02-28
- Add `Space.update` method to update a space (assistant) configuration

## [0.10.82] - 2026-02-13
- Add `User.get_by_id` method to retrieve a user by their ID

## [0.10.81] - 2026-02-13
- Add documentation versioning support using `mike`
- Add versioned documentation build and deploy workflows

## [0.10.80] - 2026-02-12
- Add support for creating folders by scope using `parentScopeId` and `relativePaths` parameters in `Folder.create_paths`

## [0.10.79] - 2026-02-05
- Add update_ingestion_state function to update content ingestion state.

## [0.10.78] - 2026-02-05
- Internal Improvements.

## [0.10.77] - 2026-02-05
- Add `RERUN_ROW` action to `MagicTableAction` enum for targeted row re-execution in Agentic Tables

## [0.10.76] - 2026-02-05
- Use literals for action source and mode in Elicitation for better API clarity

## [0.10.75] - 2026-02-02
- Add correlation parameter to Message.create for linking messages to parent messages in other chats.
- Add correlation parameter to Space.create_message and send_message_and_wait_for_completion utility.

## [0.10.74] - 2026-01-22
- Add delete space function.

## [0.10.73] - 2026-01-21
- added searchtype `FULL_TEXT` and `POSTGRES_FULL_TEXT`

## [0.10.72] - 2026-01-20
- Expose elicitation functions [BETA feature].

## [0.10.71] - 2026-01-16
- Add local CI testing commands via poethepoet (poe lint, poe test, poe ci-typecheck, etc.)

## [0.10.70] - 2026-01-16
- Adding additional parameters `isQueueable`, `executionOptions` and `progressTitle` to the message execution

## [0.10.69] - 2026-01-16
- Add unified type checking CI with basedpyright

## [0.10.68] - 2026-01-14
- Add missing direct dependencies (httpx, anyio, aiohttp, regex, tiktoken) for deptry compliance

## [0.10.67] - 2026-01-14
- chore(deps): bump requests from 2.31.0 to 2.32.4 in examples/custom-assistant

## [0.10.66] - 2026-01-05
- Expose appliedIngestionConfig field on content search.

## [0.10.65] - 2026-01-05
- Add new params for elicitation to `call_tool` api

## [0.10.64] - 2025-12-31
- Add create path functionality to theupsert function and allow getinfo(s) to query by parentfolderpath.

## [0.10.63] - 2025-12-23
- Add functions to create a space and manage its access.

## [0.10.62] - 2025-12-23
- Add get user groups function and allow the get users function to filter by username.

## [0.10.61] - 2025-12-22
- Add `displayInChat` field to ingestion config, allowing silent uploads to chat.

## [0.10.60] - 2025-12-19
- Expose startedStreamingAt and gptRequest fields

## [0.10.59] - 2025-12-19
- Add context field to MagicTableSheetIngestParams.
- Add rowMetadata and context fields to MagicTableRow.

## [0.10.58] - 2025-12-16
- chore(deps): Bump urllib3 from 2.5.0 to 2.6.2

## [0.10.57] - 2025-12-06
- Add description field on create chat completions params.

## [0.10.56] - 2025-12-05
- Add description field on create chat completions params.

## [0.10.55] - 2025-12-04
- Allow configuring inherit access on folder creation.

## [0.10.54] - 2025-12-02
- Add types for Agentic Table api methods.

## [0.10.53] - 2025-12-01
- Improve OpenAI Proxy docs https://unique-ag.github.io/ai/unique-sdk/

## [0.10.52] - 2025-11-21
- Centralized docs to https://unique-ag.github.io/ai/unique-sdk/

## [0.10.51] - 2025-11-21
- Add function to get a space.

## [0.10.50] - 2025-11-21
- Allow updating the configuration of a user and group.

## [0.10.49] - 2025-11-21
- Add get folder by scope id function

## [0.10.48] - 2025-11-20
- Update Agentic Table LogDetail and LogEntry types.

## [0.10.47] - 2025-11-19
- Add expired/s at fields on content search result.

## [0.10.46] - 2025-11-18
- chat_against_file function allows now a should_delete_chat flag.

## [0.10.45] - 2025-11-18
- Create group and manage users functions.

## [0.10.44] - 2025-11-18
- add function to get all messages in a chat.

## [0.10.43] - 2025-11-14
- Add get, delete and update groups functions.

## [0.10.42] - 2025-11-14
- Add get_users function.

## [0.10.41] - 2025-11-13
- Add create_message and get_latest_message.

## [0.10.40] - 2025-11-10
- Don't send description if not defined.

## [0.10.39] - 2025-11-07
- Add function to get llm models

## [0.10.38] - 2025-11-06
- Add description property to Reference and Content.

## [0.10.37] - 2025-11-04
- Introduce local integration tests for Content API Resource

## [0.10.36] - 2025-11-04
- Introduce local integration tests for Folder API Resource

## [0.10.35] - 2025-11-04
- Inmprove folder get infos types.

## [0.10.34] - 2025-10-29
- Add documentation for agentic table.

## [0.10.33] - 2025-10-27
- Improve messagelog and message execution types.

## [0.10.32] - 2025-10-14
- Add function to stream to chat frontend.

## [0.10.31] - 2025-10-13
- Add readme for message log and execution.

## [0.10.30] - 2025-10-07
- Improve types for content get infos.

## [0.10.29] - 2025-10-06
- Switch default model used from `GPT-3.5-turbo (0125)` to `GPT-4o (1120)`

## [0.10.28] - 2025-10-03
- Use non blocking versions of `Space.get_latest_message` and `Message.retrieve` in `send_message_and_wait_for_completion`.

## [0.10.27] - 2025-09-24
- Improve readme to use Unique AI.

## [0.10.26] - 2025-09-22
- Improve typing.

## [0.10.25] - 2025-09-18
- Add support for udpate and delete files by file or folder path.

## [0.10.24] - 2025-09-17
- Add function to update a folder.

## [0.10.23] - 2025-09-12
- Revert to using default reasoning effort.

## [0.10.22] - 2025-09-12
- Add support for metadata update of a file.

## [0.10.21] - 2025-09-04
- Update Chat Completions API types and add support for reasoning effort.

## [0.10.20] - 2025-09-04
- Update Responses API types

## [0.10.19] - 2025-09-02
- Improve `send_message_and_wait_for_completion`:
    - Add option to select stop_condition `["stoppedStreamingAt", "completedAt"]`. 
    - Load `debugInfo` from `last_user_message` for better developer experience.

## [0.10.18] - 2025-09-02
- Temporarily remove support for update and delete files by filePath.

## [0.10.17] - 2025-09-01
- Add function to update a file

## [0.10.16] - 2025-08-31
- Add function to delete a content.

## [0.10.15] - 2025-08-28
- Add default values for message log types

## [0.10.14] - 2025-08-28
- Add function to delete folders and files recursively

## [0.10.13] - 2025-08-24
- Add functions to create, get and update a message eecution and create and update a message log.

## [0.10.12] - 2025-08-24
- Switch to using Content get info deprecated endpoint to make sure we support older release versions.

## [0.10.11] - 2025-08-24
- Enforce usage of ruff using pipeline

## [0.10.10] - 2025-08-18
- Fix wrong name of references in `Space.Message`. 
- Fix wrong name of assessment in `Space.Message`.
- Remove default values for `text`, `originalText` and `debugInfo` in `Space.Message` as these don't have an effect.

## [0.10.9] - 2025-08-15
- Add script to wait for content ingestion finished.

## [0.10.8] - 2025-08-13
- Add support for Agentic Table.

## [0.10.7] - 2025-08-13
- Make metadata optional when uploading a file.

## [0.10.6] - 2025-08-06
- Make tools optional for running an agent.

## [0.10.5] - 2025-08-06
- Get paginated files and folders info.

## [0.10.4] - 2025-08-05
- Add support for reasoning API with streaming within a chat.

## [0.10.3] - 2025-08-05
- Expose scoreThreshold param for search.

## [0.10.2] - 2025-08-05
- Add script to chat against file.

## [0.10.1] - 2025-08-05
- Allow deletion of a space chat.

## [0.10.0] - 2025-08-04
- Add MCP support

## [0.9.42] - 2025-07-31
- Fix wrong chat in space example.

## [0.9.41] - 2025-07-31
- Fix double-slash error in open ai proxy script.

## [0.9.40] - 2025-07-22
- Fixed bug where get requests send body with the request. This is not allowed by WAF policies.

## [0.9.39] - 2025-07-18
- Add script to chat in a space.

## [0.9.38] - 2025-07-18
- [Experimental] Add support for Unique OpenAI proxy. You can now use the OpenAI SDK directly through Unique. Checkout how to do this and a few examples here: `tutorials/unique_basics/sdk_examples/openai_scripts.py`.

## [0.9.37] - 2025-07-10
- Add `sheetName` property to the `MagicTableSheetIngestParams` object used by function that ingests magic table sheets.

## [0.9.36] - 2025-06-23
- Allow passing a user id when creating chat completions. This is optional and it does not impact the current behaviour.

## [0.9.35] - 2025-06-18
- Allow scope access updates (add/remove) on folder based on scope id or path.

## [0.9.34] - 2025-06-17
- Allow ingestion config updates on folder based on scope id or path.

## [0.9.33] - 2025-06-11
- Add function to get a folder by id or by path.

## [0.9.32] - 2025-06-11
- Add function to ingest magic table sheets.

## [0.9.31] - 2025-05-21
- Add function to update folder access (add or remove).

## [0.9.30] - 2025-05-21
- Add function to update folder ingestion config.

## [0.9.29] - 2025-05-20
- Add function to create folder paths if they do not exist.

## [0.9.28] - 2025-05-20
- Add function to search content info. This also allows filtering content info by metadata info.

## [0.9.27] - 2025-05-14
- Add the possibility to specify metadata when creating or updating a Content.

## [0.9.26] - 2025-05-13
- Add the possibility to specify ingestionConfig when creating or updating a Content.

## [0.9.25] - 2025-05-02
- Fixed typos in `README.md`, including incorrect `sdk.utils` imports and code example errors.

## [0.9.24] - 2025-04-23
- Make `chatId` property in `Search.CreateParams` optional

## [0.9.23] - 2025-03-25
- Define programming language classifier explicitly for python 3.11

## [0.9.22] - 2025-02-25
- update the retry_on_error to only `APIError` and `APIConnectionError` update the `resp["error"]` to be `resp.get("error")` to avoid key error

## [0.9.21] - 2025-02-21
- Add title parameter and change labels in `MessageAssessment`

## [0.9.20] - 2025-02-01
- Add url parameter to `MessageAssessment.create_async` and `MessageAssessment.modify_async`

## [0.9.19] - 2025-01-31
- Add `MessageAssessment` resource

## [0.9.18] - 2025-01-22
- Removed `Invalid response body from API` from `retry_dict` as it's our own artificail error.

## [0.9.17] - 2025-01-03
- BREAKING CHANGE!! Removed unused `id` from `ShortTermMemory` create and find methods.

## [0.9.16] - 2024-12-19
- Corrected return type of `Search.create` and `Search.create_async` to `List[Search]`
- Retry on `Connection aborted` error

## [0.9.15] - 2024-12-06
- Add `Internal server error` and `You can retry your request` to the retry logic

## [0.9.14] - 2024-12-06
- Add `contentIds` to `Search.create` and `Search.create_async`

## [0.9.13] - 2024-11-21
- Add retry for `5xx` errors, add additional error message.

## [0.9.12] - 2024-11-21
- Include original error message in returned exceptions

## [0.9.11] - 2024-11-18
- Add  `ingestionConfig` to `UpsertParams.Input` parameters 

## [0.9.10] - 2024-10-23
- Remove `temperature` parameter from `Integrated.chat_stream_completion`, `Integrated.chat_stream_completion_async`, `ChatCompletion.create` and `ChatCompletion.create_async` methods. To use `temperature` parameter, set the attribute in `options` parameter instead.

## [0.9.9] - 2024-10-23
- Revert deletion of `Message.retrieve` method

## [0.9.8] - 2024-10-16
- Add `retries` for `_static_request` and `_static_request_async` in `APIResource` - When the error messages contains either  `"problem proxying the request"`,
        or `"Upstream service reached a hard timeout"`,
## [0.9.7] - 2024-09-23
- Add `completedAt` to `CreateParams` of `Message`

## [0.9.6] - 2024-09-03
- Added `metaDataFilter` to `Search` parameters.

## [0.9.5] - 2024-08-07
- Add `completedAt` to `ModifyParams`

## [0.9.4] - 2024-07-31
- Add `close` and `close_async` to `http_client`
- Make `httpx` the default client for async requests

## [0.9.3] - 2024-07-31
- `Search.create`, `Message`, `ChatCompletion` parameters that were marked `NotRequired` are now also `Optional`

## [0.9.2] - 2024-07-30
- Bug fix in `Search.create`: langugage -> language 

## [0.9.1] - 2024-07-30
- Added parameters to `Search.create` and `Search.create_async`
    - `language` for full text search
    - `reranker` to reranker search results

## [0.9.0] - 2024-07-29
- Added the possibility to make async requests to the unique APIs using either aiohttp or httpx as client
