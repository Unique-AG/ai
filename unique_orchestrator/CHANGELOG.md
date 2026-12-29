# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2026.52.3](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.52.2...unique-orchestrator-v2026.52.3) (2026-12-29)


### Miscellaneous

* **unique-orchestrator:** Synchronize ai versions

## [2026.52.2](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.52.1...unique-orchestrator-v2026.52.2) (2026-12-28)


### Miscellaneous

* **unique-orchestrator:** Synchronize ai versions

## [2026.52.1](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.52.0...unique-orchestrator-v2026.52.1) (2026-12-22)


### Miscellaneous

* **unique-orchestrator:** Synchronize ai versions

## [2026.52.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.50.0...unique-orchestrator-v2026.52.0) (2026-12-17)


### Features

* **chat-history-search:** link cited chats as unique://chat/&lt;chat_id&gt; [UN-31424] ([#2945](https://github.com/Unique-AG/ai/issues/2945)) ([e504a53](https://github.com/Unique-AG/ai/commit/e504a538aca648c65cb23827a25c891541b68771))
* **toolkit:** add gpt-6.3-astra model info [UN-31738] ([#2960](https://github.com/Unique-AG/ai/issues/2960)) ([f078b7d](https://github.com/Unique-AG/ai/commit/f078b7d95af3b547e0048559caa52388e22ec54b))
* **toolkit:** add project memory fields to debug_info analytics [UN-31063] ([#2958](https://github.com/Unique-AG/ai/issues/2958)) ([b6d7de6](https://github.com/Unique-AG/ai/commit/b6d7de63786c1c8bfbd55cfcb70750081b46924c))


### Bug Fixes

* **orchestrator:** send project and customised-space instructions as a user message after the system prompt [UN-31549] ([#2950](https://github.com/Unique-AG/ai/issues/2950)) ([e6beaac](https://github.com/Unique-AG/ai/commit/e6beaac00e9244b9b297610bc8a67e577c6b741a))
* **orchestrator:** title the user memory config User Memory [UN-31272] ([#2941](https://github.com/Unique-AG/ai/issues/2941)) ([2f547fa](https://github.com/Unique-AG/ai/commit/2f547fa2ad5ad5d1e4039d2d632defbbc59afeaf))


### Miscellaneous

* arm release 2026.52.0 ([6b0fb7b](https://github.com/Unique-AG/ai/commit/6b0fb7b70277ce7d3317cc56c5f6ecb72fc42f95))

## [2026.50.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.48.0...unique-orchestrator-v2026.50.0) (2026-12-04)


### Features

* **chat-history-search:** keep ChatHistorySearch when the user picks tools [UN-29150] ([#2920](https://github.com/Unique-AG/ai/issues/2920)) ([7daffd9](https://github.com/Unique-AG/ai/commit/7daffd9afc6b39e4086aa1a6d9700d581c61903e))
* **orchestrator:** add ChatHistorySearch in project chats [UN-29150] ([#2904](https://github.com/Unique-AG/ai/issues/2904)) ([af5884d](https://github.com/Unique-AG/ai/commit/af5884d65dc3644dec2643658f129a7bee7018d5))
* **orchestrator:** add project memory to the system prompt of project chats [UN-29145] ([#2898](https://github.com/Unique-AG/ai/issues/2898)) ([5b370c8](https://github.com/Unique-AG/ai/commit/5b370c8cc23449ee23e7157ad468c475c584302b))
* **orchestrator:** show skill load counts in the debug info [UN-30534] ([#2880](https://github.com/Unique-AG/ai/issues/2880)) ([a265893](https://github.com/Unique-AG/ai/commit/a265893eb54a2ddad04b4423fc842c756c7a290b))
* **skill-tool:** size the skill list by the model's context window [UN-30534] ([#2875](https://github.com/Unique-AG/ai/issues/2875)) ([5b41e8f](https://github.com/Unique-AG/ai/commit/5b41e8f3ff027e947d0d8e7f25e2e5eedf0467a5))


### Bug Fixes

* **orchestrator:** limit, retry and cache skill file downloads [UN-30534] ([#2869](https://github.com/Unique-AG/ai/issues/2869)) ([b7cf94e](https://github.com/Unique-AG/ai/commit/b7cf94e3d55bd153faf4b49a9523e571c692df23))
* **orchestrator:** record zero skill counts when no skills are usable [UN-30534] ([#2881](https://github.com/Unique-AG/ai/issues/2881)) ([79c45b4](https://github.com/Unique-AG/ai/commit/79c45b414719a5a7dd633781f0511271760bfc7a))


### Miscellaneous

* arm release 2026.50.0 ([32ba2fe](https://github.com/Unique-AG/ai/commit/32ba2fe1069cc772127bab1b2794318eb6d3d167))

## [2026.48.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.46.0...unique-orchestrator-v2026.48.0) (2026-11-20)


### Features

* **orchestrator:** let build_unique_ai take evaluation factories ([#2780](https://github.com/Unique-AG/ai/issues/2780)) ([9bb60f5](https://github.com/Unique-AG/ai/commit/9bb60f5ac1b76e5b07a6179813f3daaf91d1c5ce))
* **toolkit:** add gpt-6.2-sol and gpt-6.2-astra model info [UN-29888] ([#2803](https://github.com/Unique-AG/ai/issues/2803)) ([6908eaf](https://github.com/Unique-AG/ai/commit/6908eaf99f6853f40482b2be1adf6d046adb6a84))


### Bug Fixes

* **orchestrator:** route GPT-6.1 Terra through the Responses API [UN-28622] ([#2713](https://github.com/Unique-AG/ai/issues/2713)) ([4cc5da4](https://github.com/Unique-AG/ai/commit/4cc5da4bfe901e7edaf6a0dbc0f4eb47af5885ee))


### Miscellaneous

* arm release 2026.48.0 ([5e94685](https://github.com/Unique-AG/ai/commit/5e946853ffddd477ce2af22aa5077a48e3a89c1f))

## [2026.46.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.44.0...unique-orchestrator-v2026.46.0) (2026-11-06)


### Features

* **sdk, toolkit, orchestrator:** generate a short title for new chats ([#2651](https://github.com/Unique-AG/ai/issues/2651)) ([b157977](https://github.com/Unique-AG/ai/commit/b1579770d3390c1ec145fa1f56c978a52ee8623a))


### Bug Fixes

* **orchestrator:** validate prompt templates on config load ([#2667](https://github.com/Unique-AG/ai/issues/2667)) ([94033c6](https://github.com/Unique-AG/ai/commit/94033c6e68fc30030b551becbd055589a08dc2b8))
* **toolkit:** render configurable prompt templates in a jinja sandbox ([#2658](https://github.com/Unique-AG/ai/issues/2658)) ([87c67c7](https://github.com/Unique-AG/ai/commit/87c67c74384077953e88447a113614be7f701633))
* **toolkit:** show stored uploads outside the MIME catalog [UN-28414] ([#2652](https://github.com/Unique-AG/ai/issues/2652)) ([343c508](https://github.com/Unique-AG/ai/commit/343c5087c0d24c6161099e447e69797d6dc8190b))


### Miscellaneous

* arm release 2026.46.0 ([0a6e2c9](https://github.com/Unique-AG/ai/commit/0a6e2c9b101fd5fa00919a5b2eb5b81994215fed))

## [2026.44.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.42.0...unique-orchestrator-v2026.44.0) (2026-10-23)


### Bug Fixes

* **orchestrator:** prevent parallel tool context overflow [UN-27401] ([#2575](https://github.com/Unique-AG/ai/issues/2575)) ([95ec9ec](https://github.com/Unique-AG/ai/commit/95ec9ec8bc94033dea7e04c045fac6783327750f))


### Miscellaneous

* arm release 2026.44.0 ([4580110](https://github.com/Unique-AG/ai/commit/45801105f80b0faa89d69d19917913c7c6b093aa))

## [2026.42.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.40.0...unique-orchestrator-v2026.42.0) (2026-10-09)


### Features

* **orchestrator:** improvement - list every chat upload with ingestion status and if searchable [UN-25228] ([#2526](https://github.com/Unique-AG/ai/issues/2526)) ([a25f47a](https://github.com/Unique-AG/ai/commit/a25f47afcf4cef78c3fd18066e60dfecd3154fe1))
* **toolkit:** add GPT-6.1 Sol model info ([#2496](https://github.com/Unique-AG/ai/issues/2496)) ([e18ad7d](https://github.com/Unique-AG/ai/commit/e18ad7d24f556193edfa4055b0d8586a1551bd09))
* **toolkit:** add GPT-6.1 Sol model info ([#2496](https://github.com/Unique-AG/ai/issues/2496)) ([7d4e315](https://github.com/Unique-AG/ai/commit/7d4e315423ff1d12759dd07f096095f93d74570e))


### Miscellaneous

* arm release 2026.42.0 ([da4063c](https://github.com/Unique-AG/ai/commit/da4063cd617b6c3cd03019735a1fc8d34a574538))

## [2026.40.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.38.0...unique-orchestrator-v2026.40.0) (2026-09-24)


### Features

* **code-interpreter:** turn fence feature flag into config ([#2457](https://github.com/Unique-AG/ai/issues/2457)) ([2de750d](https://github.com/Unique-AG/ai/commit/2de750ddab97a44be3945a1eb26288793b4860ab))
* **code-interpreter:** turn HTML fence feature flag into config [UN-17927] ([#2459](https://github.com/Unique-AG/ai/issues/2459)) ([e2d1ec1](https://github.com/Unique-AG/ai/commit/e2d1ec15a7cc9774b2c99dd7af67183fa2a63aee))
* **toolkit:** add gpt-6-luna and gpt-6-sol model info ([#2477](https://github.com/Unique-AG/ai/issues/2477)) ([d6daaa0](https://github.com/Unique-AG/ai/commit/d6daaa00f4ff472928e7546862e21b985e2ade0d))


### Bug Fixes

* **orchestrator:** stop forcing tool_choice on Opus 5.5 ([#2487](https://github.com/Unique-AG/ai/issues/2487)) ([d788578](https://github.com/Unique-AG/ai/commit/d7885789a99e1ad1026e4809c91a0908d963aa8f))


### Miscellaneous

* arm release 2026.40.0 ([f4a6377](https://github.com/Unique-AG/ai/commit/f4a6377a9e39f6bf9da0289d790f8f80e1bb89ed))

## [2026.38.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.36.0...unique-orchestrator-v2026.38.0) (2026-09-10)


### Features

* **toolkit:** add GPT-6 Astra model info [UN-25480] ([#2420](https://github.com/Unique-AG/ai/issues/2420)) ([b69c19f](https://github.com/Unique-AG/ai/commit/b69c19fdebd6d3219fbaf155ca183461f26e9b9f))


### Bug Fixes

* **toolkit:** recognise .msg/.eml chat uploads as documents ([#2386](https://github.com/Unique-AG/ai/issues/2386)) ([b256fcd](https://github.com/Unique-AG/ai/commit/b256fcdd4d719afa0ae6a162206016290d42389b))


### Miscellaneous

* arm release 2026.38.0 ([c827b03](https://github.com/Unique-AG/ai/commit/c827b03349c0f510c235b55762386a36f93910b1))

## [2026.36.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.34.0...unique-orchestrator-v2026.36.0) (2026-08-31)


### Features

* **orchestrator:** forward x-assistant-message-id on hand-built completion headers [UN-24452] ([#2287](https://github.com/Unique-AG/ai/issues/2287)) ([c42d577](https://github.com/Unique-AG/ai/commit/c42d5774a6542c283a56f111c792c55a0c021b16))
* **unique_orchestrator:** Enable uploaded files serialization in us… ([#2319](https://github.com/Unique-AG/ai/issues/2319)) ([340ce1b](https://github.com/Unique-AG/ai/commit/340ce1b92e27a7d298081df01b75a30f1da3d56c))


### Bug Fixes

* **orchestrator:** emit additionalLLMOptions schema key as camelCase ([#2278](https://github.com/Unique-AG/ai/issues/2278)) ([1d682cc](https://github.com/Unique-AG/ai/commit/1d682cc7e47b0c7591a48ce324f54fdd31505408))


### Miscellaneous

* arm release 2026.36.0 ([7882253](https://github.com/Unique-AG/ai/commit/788225328a78ebc31e264e085d3d843e145063fb))

## [2026.34.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.32.0...unique-orchestrator-v2026.34.0) (2026-08-14)


### Features

* **orchestrator:** apply per-model additionalLLMOptions on model choice ([#2269](https://github.com/Unique-AG/ai/issues/2269)) ([3c092d8](https://github.com/Unique-AG/ai/commit/3c092d8d096287f75facba4faea8dfeeb28b9e0c))


### Bug Fixes

* **unique_orchestrator:** await get_selected_uploaded_content_ids before constructing UniqueAI ([#2218](https://github.com/Unique-AG/ai/issues/2218)) ([6610196](https://github.com/Unique-AG/ai/commit/66101969175296b50251f02f6b6155f15b6493df))


### Miscellaneous

* arm release 2026.34.0 ([994fbe8](https://github.com/Unique-AG/ai/commit/994fbe88cd4873caa0c8319489e72bb25ac159dc))

## [2026.32.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.30.0...unique-orchestrator-v2026.32.0) (2026-07-31)


### Features

* Pricing analytics ([#2146](https://github.com/Unique-AG/ai/issues/2146)) ([57cb3fc](https://github.com/Unique-AG/ai/commit/57cb3fc9ac5e0e09fe30ccf0e03fd694cde4122c))
* Token count analytics ([#2112](https://github.com/Unique-AG/ai/issues/2112)) ([f475dc4](https://github.com/Unique-AG/ai/commit/f475dc4606dd723e0fecfcdd09ace2f9c329e960))


### Bug Fixes

* user memory message logs ([#2160](https://github.com/Unique-AG/ai/issues/2160)) ([d8fb962](https://github.com/Unique-AG/ai/commit/d8fb962d4068103cbfb6d8b94f6be627fe73e7f0))
* **user-memory:** prompt improvement ([#2165](https://github.com/Unique-AG/ai/issues/2165)) ([c17a914](https://github.com/Unique-AG/ai/commit/c17a9148a864fe271d1036d75d146d52e3a96e6b))


### Miscellaneous

* arm release 2026.32.0 ([6084f04](https://github.com/Unique-AG/ai/commit/6084f0413c8611f1493a00288e4b69797198c3cd))

## [2026.30.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.28.0...unique-orchestrator-v2026.30.0) (2026-07-17)


### Features

* **orchestrator:** apply per-model temperature on model choice ([#2091](https://github.com/Unique-AG/ai/issues/2091)) ([3a13a89](https://github.com/Unique-AG/ai/commit/3a13a89fe8be2467950f7483337aaf720752e7ec))
* **unique_orchestrator:** Expose Python streaming as experimental flag ([#1990](https://github.com/Unique-AG/ai/issues/1990)) ([a2f796e](https://github.com/Unique-AG/ai/commit/a2f796e001c1f587553e672fea925cf202fe67eb))
* **unique_orchestrator:** expose token usage on Space orchestration messages [UN-20907] ([#2078](https://github.com/Unique-AG/ai/issues/2078)) ([7e286db](https://github.com/Unique-AG/ai/commit/7e286db6f962710e732829f0e073687ee5aab60e))
* **unique_toolkit:** add analytics debug-info snapshot [UN-22110] ([#2055](https://github.com/Unique-AG/ai/issues/2055)) ([fbcbe72](https://github.com/Unique-AG/ai/commit/fbcbe72eef4bf0e697b4eb7acaed73bb7f055deb))
* **unique_toolkit:** add artifact output size analytics ([#2102](https://github.com/Unique-AG/ai/issues/2102)) ([a778134](https://github.com/Unique-AG/ai/commit/a7781340641854c7c36479d6390244be12a4f3d0)), closes [#2076](https://github.com/Unique-AG/ai/issues/2076)
* **unique_toolkit:** populate artifact analytics fields [UN-22110] ([#2076](https://github.com/Unique-AG/ai/issues/2076)) ([fa31ec8](https://github.com/Unique-AG/ai/commit/fa31ec84d5ce8604fd4e48f4685ce7f129ff8c51))
* **unique_toolkit:** Reenable file content serialization ([#2048](https://github.com/Unique-AG/ai/issues/2048)) ([256fbda](https://github.com/Unique-AG/ai/commit/256fbdacd2c9545e6a4950eb0451d67c23a3c22b))
* **unique_toolkit:** Support lazy code interpreter loading ([#1997](https://github.com/Unique-AG/ai/issues/1997)) ([fb72d4c](https://github.com/Unique-AG/ai/commit/fb72d4c7afe88be9c0b7740b22818bab80c20acd))
* **unique-orchestrator:** adding analytics parameters to debug info ([#2063](https://github.com/Unique-AG/ai/issues/2063)) ([e42d6ce](https://github.com/Unique-AG/ai/commit/e42d6ce15e164cf4729794997c564462743d4cb5))
* **unique-toolkit:** force responses api for gpt 56 ([#2065](https://github.com/Unique-AG/ai/issues/2065)) ([f022cfe](https://github.com/Unique-AG/ai/commit/f022cfe4b6fa30ea61df604ef4aaba5e561521ce))
* update logging and config of context memory ([#2098](https://github.com/Unique-AG/ai/issues/2098)) ([a38625e](https://github.com/Unique-AG/ai/commit/a38625efe25891a82e04ea6477113f43d94eaa62))
* update user memory logic ([#2087](https://github.com/Unique-AG/ai/issues/2087)) ([0e8b7df](https://github.com/Unique-AG/ai/commit/0e8b7df00a4169104d273374b147c1664f9fbff7))


### Miscellaneous

* arm release 2026.30.0 ([94e018f](https://github.com/Unique-AG/ai/commit/94e018fa010fb5a0ffd8f449cf078c604b7c12ee))

## [2026.28.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.26.0...unique-orchestrator-v2026.28.0) (2026-07-03)


### Features

* **skills:** triggered skills in debug info ([#1920](https://github.com/Unique-AG/ai/issues/1920)) ([a779839](https://github.com/Unique-AG/ai/commit/a77983985c2cb2ded1bbb8444f2f8f5dd5ee241c))
* **unique_toolkit:** Implement the `AskUser` tool ([#1653](https://github.com/Unique-AG/ai/issues/1653)) ([b2cec51](https://github.com/Unique-AG/ai/commit/b2cec513c6344e4582bb876384a260c2120ebb6b))
* **user-memory:** update config user memory ([#1916](https://github.com/Unique-AG/ai/issues/1916)) ([5ff1d46](https://github.com/Unique-AG/ai/commit/5ff1d46a9ebcf32ea58088fa9439c8fec6f7e51b))
* **user-memory:** update user memory ([#1980](https://github.com/Unique-AG/ai/issues/1980)) ([a461fbc](https://github.com/Unique-AG/ai/commit/a461fbc21344ab9a91d744f9f566daaf135f9235))


### Bug Fixes

* **toolkit:** inject shared ChatService into tools at construction ([#2000](https://github.com/Unique-AG/ai/issues/2000)) ([695697f](https://github.com/Unique-AG/ai/commit/695697f0ef487a3ccae4d1afea6c22944a1ccf7e))
* **unique-toolkit:** preserve concrete config for valid disabled tools [UN-17197] ([#1979](https://github.com/Unique-AG/ai/issues/1979)) ([08dda03](https://github.com/Unique-AG/ai/commit/08dda03dad1e2b231e9d3bd42d0442eece621196))


### Miscellaneous

* arm release 2026.28.0 ([e890f5e](https://github.com/Unique-AG/ai/commit/e890f5ecc6217d885dbdb4a3d6f093237320e1bd))

## [2026.26.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.24.0...unique-orchestrator-v2026.26.0) (2026-06-22)


### Features

* trigger dev version deployment for orchestrator ([#1885](https://github.com/Unique-AG/ai/issues/1885)) ([66d4593](https://github.com/Unique-AG/ai/commit/66d45934c8ee68dcfe8b9eea347a4c70b0f22d0f))
* User Memory ([#1771](https://github.com/Unique-AG/ai/issues/1771)) ([098b0de](https://github.com/Unique-AG/ai/commit/098b0de1d11f45cb4f013b49c367e52bf9c3250b))
* **user-memory:** hide config ([#1900](https://github.com/Unique-AG/ai/issues/1900)) ([336913a](https://github.com/Unique-AG/ai/commit/336913a479e4f250c479c0d23a5c5e393d820af3))


### Miscellaneous

* arm release 2026.26.0 ([d3c79b3](https://github.com/Unique-AG/ai/commit/d3c79b385f2714ab9c6237a545da21dea0cfb34a))

## [2026.24.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.22.0...unique-orchestrator-v2026.24.0) (2026-06-04)


### Features

* Enable model picking ([#1735](https://github.com/Unique-AG/ai/issues/1735)) ([753eab5](https://github.com/Unique-AG/ai/commit/753eab56adc3097c269b5c62da4bd2e09d7f871f))
* **unique_orchestrator:** RJSF textarea tags for agent prompt config ([#1780](https://github.com/Unique-AG/ai/issues/1780)) ([96691f0](https://github.com/Unique-AG/ai/commit/96691f0a1beae47529b6eb0d09d6f8358ab99b81))


### Miscellaneous

* arm release 2026.24.0 ([2b3ff5d](https://github.com/Unique-AG/ai/commit/2b3ff5d2e13c4c98cd0012f0306db10f980aa886))

## [2026.22.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.20.0...unique-orchestrator-v2026.22.0) (2026-05-21)


### Features

* **unique_orchestrator:** Allow configuration of UploadedSearch Tool ([#1674](https://github.com/Unique-AG/ai/issues/1674)) ([1e41209](https://github.com/Unique-AG/ai/commit/1e412094a97b574ef1dac422ed62793667a34c8d))
* **unique_orchestrator:** Debug info thinking level ([#1716](https://github.com/Unique-AG/ai/issues/1716)) ([660277f](https://github.com/Unique-AG/ai/commit/660277f03902af3c759a6f583b8324fe7a3e3ff2))
* **unique_toolkit:** Add display of code interpreter files to the co… ([#1665](https://github.com/Unique-AG/ai/issues/1665)) ([4d661da](https://github.com/Unique-AG/ai/commit/4d661dabb0269061b3833c36872ff70e9de49fd0))
* **unique-skill-tool:** add optional thinking level to skills ([#1692](https://github.com/Unique-AG/ai/issues/1692)) ([9aad730](https://github.com/Unique-AG/ai/commit/9aad730ac739bdd6f48a10c2f29fb602a052fab6))
* **unique-skill-tool:** load skill by content_id and not name  ([#1698](https://github.com/Unique-AG/ai/issues/1698)) ([926554e](https://github.com/Unique-AG/ai/commit/926554e5046457a46a42c4e8a129f7d0ad0b36fb))


### Bug Fixes

* **unique-skills:** available skill parameter included ([#1691](https://github.com/Unique-AG/ai/issues/1691)) ([b8c35b4](https://github.com/Unique-AG/ai/commit/b8c35b41466ab23165ccde8e1bd6b5dc4a0f1c62))


### Miscellaneous

* arm release 2026.22.0 ([3fe07bd](https://github.com/Unique-AG/ai/commit/3fe07bdafc85a45f8275a18b72f6ebe766c15464))

## [2026.20.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v2026.18.0...unique-orchestrator-v2026.20.0) (2026-05-08)


### Features

* Activate todo tool as experimental ([#1590](https://github.com/Unique-AG/ai/issues/1590)) ([f3541ad](https://github.com/Unique-AG/ai/commit/f3541ad5c6af2a384056e4c34d37e6f5ae56879b))
* **orchestrator:** raise max iteration limits for multi-step workflows ([#1413](https://github.com/Unique-AG/ai/issues/1413)) ([2ea265e](https://github.com/Unique-AG/ai/commit/2ea265e015adb367c5cc95fb1320148314154e55))
* **orchestrator:** wire RetrieveSearchScope experimental tool ([#1473](https://github.com/Unique-AG/ai/issues/1473)) ([e665c56](https://github.com/Unique-AG/ai/commit/e665c569e542d22f386a53e59e86854e1bd798d4))
* **unique-orchestrator:** update skills folder structure ([#1568](https://github.com/Unique-AG/ai/issues/1568)) ([0d0ed34](https://github.com/Unique-AG/ai/commit/0d0ed345e788bf563bcb43d61f14a8bcc2b7d018))
* **unique-skill-tool:** adding selectable skill parameter; allow ski… ([#1597](https://github.com/Unique-AG/ai/issues/1597)) ([1b30de5](https://github.com/Unique-AG/ai/commit/1b30de5408eb0c1a7c8279feb7d18a4dc91eacfe))
* **unique-skill:** including skill choices to payload ([#1636](https://github.com/Unique-AG/ai/issues/1636)) ([36e8275](https://github.com/Unique-AG/ai/commit/36e82750e89d350e2293b8144035bac903829445))
* **unique-skill:** removing scope id and use selectable skills param ([#1630](https://github.com/Unique-AG/ai/issues/1630)) ([28b8b5e](https://github.com/Unique-AG/ai/commit/28b8b5e9ee7e0e01e215dbf54179eb20f88f6cb1))
* **unique-skill:** updating config merging ([#1619](https://github.com/Unique-AG/ai/issues/1619)) ([e84306b](https://github.com/Unique-AG/ai/commit/e84306bc1061d108eb7006aa515f54a33b03b776))
* **uploaded_search:** Update logic of Uploaded files ([#1591](https://github.com/Unique-AG/ai/issues/1591)) ([7407c95](https://github.com/Unique-AG/ai/commit/7407c95a7ac9498e268873794309c06d7c47c63b))


### Bug Fixes

* **unique-skills:** moving tool out of experimental ([#1580](https://github.com/Unique-AG/ai/issues/1580)) ([bcedf9d](https://github.com/Unique-AG/ai/commit/bcedf9d61e44d787d304b105317555122ecf1207))
* **unique-toolkit:** using response API fpr GPT 55 ([#1556](https://github.com/Unique-AG/ai/issues/1556)) ([dd105e9](https://github.com/Unique-AG/ai/commit/dd105e97c5931b872beaa0905cb6e2ae433f345f))


### Miscellaneous

* arm release 2026.20.0 ([#1506](https://github.com/Unique-AG/ai/issues/1506)) ([0820dc9](https://github.com/Unique-AG/ai/commit/0820dc9a1c661470c2ef44ed2eed6830b508ca8d))

## [2026.18.0](https://github.com/Unique-AG/ai/compare/unique-orchestrator-v1.22.2...unique-orchestrator-v2026.18.0) (2026-04-23)


### Features

* **unique-orchestrator:** Increase max loops ([#1486](https://github.com/Unique-AG/ai/issues/1486)) ([c036e38](https://github.com/Unique-AG/ai/commit/c036e382c73abcc66a71ed50097322b31c2533b5))
* **unique-orchestrator:** skills tool ([#1485](https://github.com/Unique-AG/ai/issues/1485)) ([636db3d](https://github.com/Unique-AG/ai/commit/636db3d26f89f623793c43f157de8556911654d1))


### Miscellaneous

* arm release 2026.18.0 ([#1493](https://github.com/Unique-AG/ai/issues/1493)) ([bc435b2](https://github.com/Unique-AG/ai/commit/bc435b2c5838a9e16484fb054beb277b8262c136))

## [1.22.2] - 2026-04-22
- Align `SKIP_EXCEL_INGESTION` tests in `_configure_uploaded_search_tool` with the new `Content.is_ingested` semantics from `unique_toolkit` 1.80.1; also pin non-Excel behavior with a regression test.

## [1.22.1] - 2026-04-20
- Pass `selected_content_ids` to `OpenFileToolRuntimeConfig` so only user-selected uploaded PDFs are included
- Fix `filter_uploaded_documents_by_selection` call to handle missing `additional_parameters` gracefully

## [1.22.0] - 2026-04-16
- Add planning middleware support for Responses API

## [1.21.3] - 2026-04-15
- Chore: standardize pytest configuration across workspace packages

## [1.21.2] - 2026-04-14
- Chore: migrate pytest config from `pytest.ini` to `pyproject.toml` with `importlib` import mode
- Chore: update `exclude-newer-package` timestamps and lockfile refresh

## [1.21.1] - 2026-04-13
- Trigger `uploaded_content_tool` only if at least one file is ingested (and not expired)

## [1.21.0] - 2026-04-09
- Widen `openai` dependency upper bound from `<2` to `<3` to allow openai SDK v2.x (required for litellm security fix)

## [1.20.7] - 2026-04-09
- changing FF from enable_selected_uploaded_files_un_18470 to enable_selected_uploaded_files_un_18215

## [1.20.6] - 2026-04-08
- Including logic for selected uploaded files

## [1.20.5] - 2026-04-06
- Fix sync `modify_assistant_message` calls inside async `run()` and `_process_plan()` blocking the event loop — replaced with `modify_assistant_message_async`

## [1.20.4] - 2026-04-03
- Fix: skip hallucination evaluation when code interpreter is used, preventing false-positive assessments on code-execution-grounded answers

## [1.20.3] - 2026-04-02
- Chore: migrate to uv workspace; switch local dependency sources from path-based to workspace references

## [1.20.2] - 2026-04-01
- Removing `FEATURE_FLAG_ENABLE_TOOL_CALL_PERSISTENCE_UN_15977` and replace it with parameter in loop history config

## [1.20.1] - 2026-04-01
- Chore: uv `exclude-newer` (2 weeks) and lockfile refresh

## [1.20.0] - 2026-04-01
- Experimental open file tool

## [1.19.0] - 2026-03-31
- Resolve `AUTO_CONTAINER_ONLY` model capability in `_build_responses` and pass `force_auto_container` to `OpenAIBuiltInToolManager.build_manager`
- Bump `unique-toolkit` lower-bound to `>=1.67.0`

## [1.18.1] - 2026-03-30
- Revert experimental open file tool

## [1.18.0] - 2026-03-26
- Experimental open file tool

## [1.17.1] - 2026-03-26
- Gate tool call persistence and history reconstruction behind `FEATURE_FLAG_ENABLE_TOOL_CALL_PERSISTENCE_UN_15977`; both are disabled by default (UN-15977)
- Bump `unique-toolkit` lower-bound to `>=1.64.1`

## [1.17.0] - 2026-03-25
- Forward Responses API `include` params from `ResponsesApiToolManager.get_required_include_params()` via `ResponsesStreamingHandler` (UN-17972); gating lives in `unique_toolkit` — no FF logic in orchestrator
- Pass `company_id` into `ShowExecutedCodePostprocessor` so fence feature-flag checks match `DisplayCodeInterpreterFilesPostProcessor` (UN-17972)
- Bump `unique-toolkit` lower-bound to `>=1.64.0`

## [1.16.0] - 2026-03-25
- Persist tool calls and compacted responses to the database after each agentic loop via `_persist_tool_calls()` (UN-15977)
- Use `history_manager.get_content_chunks_for_backend()` for citation indexing so `searchContext[N]` correctly resolves `[sourceN]` across turns (UN-15977)
- Remove `percent_for_tool_call_history` from `InputTokenDistributionConfig` and `HistoryManagerConfig` wiring; history truncation now relies solely on `percent_for_history`
- Bump `unique-toolkit` dependency to `>=1.63.0`


## [1.15.1] - 2026-03-25
- Fix debug info

## [1.15.0] - 2026-03-23
- Add support for Code Execution in tool analytics (Debug Info)

## [1.14.3] - 2026-03-17
- Add execution timing tracking to the agentic loop: records per-iteration durations for planning/streaming, tool execution, post-processing, and evaluation
- Persist aggregated execution times (per-loop and total) into user message debug info

## [1.14.2] - 2026-03-16
- Remove unused code interpreter code

## [1.14.1] - 2026-03-13
- Fix uploaded file bootstrapping in the Responses API path by mirroring the `UploadedSearch` registration and forcing behavior used in the completions path

## [1.14.0] - 2026-03-10
- Refactor `build_loop_iteration_runner`: replace `is_qwen_model` check with inline `_get_model_family` helper and if/elif/else dispatch; add `MistralLoopIterationRunner` selection for Mistral models
- Update `UniqueAI._effective_max_loop_iterations`: replace `is_qwen_model` import with inline string check

## [1.13.07] - 2026-03-05
- Build: migrate from Poetry to uv

## [1.13.06] - 2026-03-03
- Fix cancellation polling: replace passive `is_cancelled` flag checks with active `check_cancellation_async()` calls so the orchestrator actually detects user aborts

## [1.13.05] - 2026-02-26
- Add system prompt instruction for image rendering: use `![image](unique://content/[content_id])` when referring to tool-returned images

## [1.13.04] - 2026-02-26
- Hide Responses API config from experimental section in UI (SkipJsonSchema); Code Interpreter is now configured via tools section only

## [1.13.03] - 2026-02-23
- Changing parameter name from `user_instruction` to `user_space_instruction`

## [1.13.02] - 2026-02-23
- Add flag-based cancellation support via `CancellationWatcher`

## [1.13.01] - 2026-02-23
- Fix code interpreter tool toggle: auto-enable Responses API and populate default `CodeInterpreterExtendedConfig` when an enabled `code_interpreter` tool is present and model supports Responses API
- Fix `_build_responses` to filter `tool_names` by `is_enabled` so a disabled tool entry does not block the builder from adding an enabled instance

## [1.13.00] - 2026-01-26
- Including functionality of user instruction in orchestrator

## [1.12.02] - 2026-01-26
- Adjust feature flag

## [1.12.01] - 2026-01-26
- Fix system prompt to enforce proper markdown list indentation for hierarchical formatting

## [1.12.00] - 2026-01-23
- Use responses api version of `LoopIterationHandler`

## [1.11.14] - 2026-01-21
- Add Qwen-specific loop iteration limits to reduce unnecessary agent runs

## [1.11.13] - 2026-01-20
- Fix configuration for backward compatibility

## [1.11.12] - 2026-01-16
- Add local CI testing commands via poethepoet (poe lint, poe test, poe ci-typecheck, etc.)

## [1.11.11] - 2026-01-16
- Config cleanup of orchestrator

## [1.11.10] - 2026-01-16
- Add unified type checking CI with basedpyright

## [1.11.9] - 2026-01-15
- Add `pytest-cov` dev dependency for coverage testing

## [1.11.8] - 2026-01-13
- Clean up dependencies and add deptry configuration for CI compliance

## [1.11.7] - 2026-01-13
- Removing unused and retired configuration parameters `max_review_steps`, `uploaded_content_config`, `tool_progress_reporter_config`, `force_checks_on_stream_response_references` and `thinking_steps_display`

## [1.11.6] - 2026-01-13
- Deprecate UniqueAIResponsesApi and use UniqueAI directly instead (type safety)

## [1.11.5] - 2026-01-12
- Include feature flag to have message logs compatible with new ChatUI

## [1.11.4] - 2025-12-29
- Fixes orchestrator tests and adds a ci test pipeline for it

## [1.11.3] - 2025-12-29
- Fix system prompt with priority rule

## [1.11.2] - 2025-12-18
- Improve bullet style for tool call message logs (for consistency)

## [1.11.1] - 2025-12-11
- Improving support for forced tool call for Qwen models

## [1.11.0] - 2025-12-11
- Add support for forced tool call for Qwen models

## [1.10.0] - 2025-12-08
- Upgrading swot tool

## [1.9.0] - 2025-12-05
- Add support for planning before every loop iteration

## [1.8.2] - 2025-12-04
- Fix logging tool calls when tool takes over control

## [1.8.1] - 2025-12-03
- Logging tool calls when tool takes over control

## [1.8.0] - 2025-12-02
- Add option to upload code interpreter generated files to the chat.

## [1.7.19] - 2025-12-01
- Systemprompt formatting update

## [1.7.18] - 2025-11-27
- Improvement of message log service to indicate number of tool calls per loop iteration

## [1.7.17] - 2025-11-27
- Fixed an issue where the orchestrator failed when the number of tool calls exceeded the maximum allowed as defined in the configuration.
- Increased default value of max parallel tool calls from 5 to 15

## [1.7.16] - 2025-11-26
- Removing log of Deep Research tool call while keeping messages generated within the Deep Research call

## [1.7.15] - 2025-11-24 
- Streamlining message log service for listing tools and being compatible with SWOT and DeepSearch

## [1.7.14] - 2025-11-20
- Add message log service

## [1.7.13] - 2025-11-20
- Fix bug of handling properly uploaded files that are expired

## [1.7.12] - 2025-11-19
- Bump Swot tool

## [1.7.11] - 2025-11-17
- Fix bug where forcing a tool still sends builtin tools to the LLM when using the responses api.

## [1.7.10] - 2025-11-14
- Move pytest to dev dependencies

## [1.7.9] - 2025-11-12
- Fix bug where Responses API config was not properly validated

## [1.7.8] - 2025-11-11
- Better display of Responses API config in the UI

## [1.7.7] - 2025-11-10
- Remove direct azure client config from responses api config
- Organize Responses API config better

## [1.7.6] - 2025-11-05
- Update default system prompt (including user metadata section)

## [1.7.5] - 2025-11-05
- Adding functionality to include user metadata into user/system prompts of the orchestrator

## [1.7.4] - 2025-11-04
- Update and adapt to toolkit 1.23.0 (refactor sub agents implementation)

## [1.7.3] - 2025-11-03
- Fixed an issue where new assistant messages were not properly generated during streaming outputs with tool calls; the orchestrator now correctly creates messages via `_create_new_assistant_message_if_loop_response_contains_content` when loop_response includes text and tool invocations.

## [1.7.2] - 2025-11-03
- Add Swot tool to the orchestrator

## [1.7.1] - 2025-10-30
- Fixing that system format info is only appended to system prompt if tool is called

## [1.7.0] - 2025-10-30
- Add option to customize the display of tool progress statuses.
- Make follow-questions postprocessor run last to make sure the follow up questions are displayed last.

## [1.6.1] - 2025-10-28
- Removing unused experimental config `full_sources_serialize_dump` in `history_manager`

## [1.6.0] - 2025-10-27
- Add temporary config option `sleep_time_before_update` to avoid rendering issues with sub agent responses`

## [1.5.2] - 2025-10-23
- Run evaluation and post processing in parallel

## [1.5.1] - 2025-10-17
- revert behavior of unique ai upload and chat to 
1. Add upload and chat tool to forced tools if there are tool choices
2. Simply force it if there are no tool choices.
3. Tool not available when no uploaded documents

## [1.5.0] - 2025-10-16
- Make code interpreter configurable through spaces 2.0.

## [1.4.3] - 2025-10-16
- Fix issue with openai base url

## [1.4.2] - 2025-10-16
- Update debug info for better tool call tracking

## [1.4.1] - 2025-10-16
- Temporarily make open ai env vars configurable

## [1.4.0] - 2025-10-14
- Add responses api and code execution support.

## [1.3.0] - 2025-10-14
- Re-organize sub-agents configuration for clarity.

## [1.2.4] - 2025-10-14
- Let control taking tool itself set the message state to completed

## [1.2.3] - 2025-10-13
- Fix bug where follow-up questions were being generated even if the number of questions is set to 0 in the config.

## [1.2.2] - 2025-10-09
- update loading path of `DEFAULT_GPT_4o` from `unique_toolkit`

## [1.2.1] - 2025-10-07
- upgrade to deep research 3.0.0

## [1.2.0] - 2025-10-07
- Add sub agent response referencing.

## [1.1.1] - 2025-10-03
- Adapt orchestrator to toolkit 1.8.0.

## [1.1.0] - 2025-09-29
- Add ability to display sub agent's answers in main agent.
- Add ability to consolidate sub agent's assessment's in main agent.

## [1.0.3] - 2025-09-29
- fix UniqueAI system prompt for not activated tools
- updated README

## [1.0.2] - 2025-09-29
- updated deep-research to v2

## [1.0.1] - 2025-09-18
- updated toolkit

## [1.0.0] - 2025-09-18
- Bump toolkit version to allow for both patch and minor updates 

## [0.0.4] - 2025-09-17
- Updated to latest toolkit

## [0.0.3] - 2025-09-16
- Cleaned configuration

## [0.0.2] - 2025-09-15
- Resolve dependency bug

## [0.0.1] - 2025-08-18
- Initial release of `orchestrator`.
