# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2026.52.3](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.52.2...unique-toolkit-v2026.52.3) (2026-12-29)


### Features

* **toolkit:** keep the permission of an MCP tool on the chat event [UN-31830] ([#2995](https://github.com/Unique-AG/ai/issues/2995)) ([f587cb0](https://github.com/Unique-AG/ai/commit/f587cb051b9b5a132e13d3e658894baf10392750))

## [2026.52.2](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.52.1...unique-toolkit-v2026.52.2) (2026-12-28)


### Bug Fixes

* **toolkit:** harden the pandoc docx export [UN-32461] ([#3024](https://github.com/Unique-AG/ai/issues/3024)) ([904635d](https://github.com/Unique-AG/ai/commit/904635d9cbf37762f334900b4ce8a92019a75c01))

## [2026.52.1](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.52.0...unique-toolkit-v2026.52.1) (2026-12-22)


### Features

* **toolkit:** add claude opus 5.6 and sonnet 5.6 model infos [UN-32278] ([#2987](https://github.com/Unique-AG/ai/issues/2987)) ([c04dd41](https://github.com/Unique-AG/ai/commit/c04dd41a4ad45edfdd4341d487348adbfbfdff4c))

## [2026.52.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.50.0...unique-toolkit-v2026.52.0) (2026-12-17)


### Features

* **sdk:** create harness subagent chats and write their prompt [UN-31414] ([#2947](https://github.com/Unique-AG/ai/issues/2947)) ([eab1494](https://github.com/Unique-AG/ai/commit/eab14945eec94505ccc09ca99d08d147420e051a))
* **toolkit:** add deepseek-v4-1-flash-1017 model info ([#2948](https://github.com/Unique-AG/ai/issues/2948)) ([48fa019](https://github.com/Unique-AG/ai/commit/48fa0191074db8f3e824a136d3beba18a801967e))
* **toolkit:** add gpt-6.3-astra model info [UN-31738] ([#2960](https://github.com/Unique-AG/ai/issues/2960)) ([f078b7d](https://github.com/Unique-AG/ai/commit/f078b7d95af3b547e0048559caa52388e22ec54b))
* **toolkit:** add native Claude model ids to model infos [UN-31661] ([#2963](https://github.com/Unique-AG/ai/issues/2963)) ([e9def7f](https://github.com/Unique-AG/ai/commit/e9def7fc4efea60430e6ae654f39434db8f60792))
* **toolkit:** add project memory fields to debug_info analytics [UN-31063] ([#2958](https://github.com/Unique-AG/ai/issues/2958)) ([b6d7de6](https://github.com/Unique-AG/ai/commit/b6d7de63786c1c8bfbd55cfcb70750081b46924c))
* **toolkit:** deliver activity records over GraphQL [UN-31185] ([#2939](https://github.com/Unique-AG/ai/issues/2939)) ([00623b0](https://github.com/Unique-AG/ai/commit/00623b0b11e5ba37d3790ca5e9736c1b2b87ba50))
* **toolkit:** wait for row reruns in wait_for_run [UN-30867] ([#2902](https://github.com/Unique-AG/ai/issues/2902)) ([3c7a423](https://github.com/Unique-AG/ai/commit/3c7a4239e3d9df6de475200f962c34762fae00d3))


### Bug Fixes

* **unique_toolkit:** keep literal numeric strings as strings in with_variables [UN-29701] ([#2938](https://github.com/Unique-AG/ai/issues/2938)) ([2338076](https://github.com/Unique-AG/ai/commit/233807685135062eec08c41f76a6fca68227359c))
* **unique_toolkit:** match backend on numeric contains values [UN-30108] ([#2891](https://github.com/Unique-AG/ai/issues/2891)) ([7a493ee](https://github.com/Unique-AG/ai/commit/7a493ee432995387dc30d42f11d364bec9135d5a))


### Miscellaneous

* arm release 2026.52.0 ([6b0fb7b](https://github.com/Unique-AG/ai/commit/6b0fb7b70277ce7d3317cc56c5f6ecb72fc42f95))

## [2026.50.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.48.0...unique-toolkit-v2026.50.0) (2026-12-04)


### Features

* **orchestrator:** add project memory to the system prompt of project chats [UN-29145] ([#2898](https://github.com/Unique-AG/ai/issues/2898)) ([5b370c8](https://github.com/Unique-AG/ai/commit/5b370c8cc23449ee23e7157ad468c475c584302b))
* **toolkit:** add amazon-ergo-1.0 model info [UN-31010] ([#2910](https://github.com/Unique-AG/ai/issues/2910)) ([fdedb8d](https://github.com/Unique-AG/ai/commit/fdedb8d166d63dcc2e927c34642f34e6b9367bbf))
* **toolkit:** add the experimental ProjectChats resource for project chat search [UN-29429] ([#2858](https://github.com/Unique-AG/ai/issues/2858)) ([5882107](https://github.com/Unique-AG/ai/commit/588210719d455644bad30c837b60dda8252e2d01))


### Bug Fixes

* **orchestrator:** limit, retry and cache skill file downloads [UN-30534] ([#2869](https://github.com/Unique-AG/ai/issues/2869)) ([b7cf94e](https://github.com/Unique-AG/ai/commit/b7cf94e3d55bd153faf4b49a9523e571c692df23))
* **toolkit:** cite MCP tool results without reference metadata [UN-30283] ([#2879](https://github.com/Unique-AG/ai/issues/2879)) ([f708ae0](https://github.com/Unique-AG/ai/commit/f708ae0acf9666bb0910210c8bb6dae38f7891a6))
* **toolkit:** cover wide tables, escaping and regeneration in the code interpreter PDF rules [UN-28750] ([#2834](https://github.com/Unique-AG/ai/issues/2834)) ([111cdb6](https://github.com/Unique-AG/ai/commit/111cdb69d5b14ce032a933619b981671f4ca308d))
* **toolkit:** let the hallucination check read MCP paging and warning text [UN-30283] ([#2916](https://github.com/Unique-AG/ai/issues/2916)) ([0b4b84b](https://github.com/Unique-AG/ai/commit/0b4b84b3eba4536e1e1ed4fcf1278ffd9ade26fd))


### Miscellaneous

* arm release 2026.50.0 ([32ba2fe](https://github.com/Unique-AG/ai/commit/32ba2fe1069cc772127bab1b2794318eb6d3d167))

## [2026.48.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.46.0...unique-toolkit-v2026.48.0) (2026-11-20)


### Features

* **toolkit:** add Activity Records AMQP and logging senders [UN-28050] ([#2800](https://github.com/Unique-AG/ai/issues/2800)) ([31cade1](https://github.com/Unique-AG/ai/commit/31cade1d8f398f3f27f584c32146ee8630936761))
* **toolkit:** add Activity Records event model [UN-28050] ([#2722](https://github.com/Unique-AG/ai/issues/2722)) ([fa8933f](https://github.com/Unique-AG/ai/commit/fa8933f25e0dff34fbe54417577908daad9b478d))
* **toolkit:** add Activity Records outbox relay and enqueue [UN-28050] ([#2728](https://github.com/Unique-AG/ai/issues/2728)) ([76c40a6](https://github.com/Unique-AG/ai/commit/76c40a6bb32129cc58274121de987cc22b85cabc))
* **toolkit:** add Activity Records outbox row preparation [UN-28050] ([#2726](https://github.com/Unique-AG/ai/issues/2726)) ([1100239](https://github.com/Unique-AG/ai/commit/11002391f9835b4d9ba1e33e1995df64719d5198))
* **toolkit:** add Activity Records outbox store and migration [UN-28050] ([#2727](https://github.com/Unique-AG/ai/issues/2727)) ([28d6e76](https://github.com/Unique-AG/ai/commit/28d6e76d45a88db59437908bad4fc56083d90653))
* **toolkit:** add gemini-4-hydrogen model info [UN-29622] ([#2778](https://github.com/Unique-AG/ai/issues/2778)) ([c73d50e](https://github.com/Unique-AG/ai/commit/c73d50e8f94a110be7a2926c46152633a4f9eae6))
* **toolkit:** add gpt-6.2-sol and gpt-6.2-astra model info [UN-29888] ([#2803](https://github.com/Unique-AG/ai/issues/2803)) ([6908eaf](https://github.com/Unique-AG/ai/commit/6908eaf99f6853f40482b2be1adf6d046adb6a84))
* **toolkit:** add the chat ui language to the event payload [UN-28174] ([#2724](https://github.com/Unique-AG/ai/issues/2724)) ([cf0d61b](https://github.com/Unique-AG/ai/commit/cf0d61b9abdf81ade1047f1207743bbbe81984e9))


### Bug Fixes

* **deps:** require pillow 13 or newer ([#2742](https://github.com/Unique-AG/ai/issues/2742)) ([84f61c0](https://github.com/Unique-AG/ai/commit/84f61c0668410d92bb2371c956904edb01e3cf5b))
* **toolkit:** add PDF layout rules to the code interpreter default prompts [UN-28750] ([#2801](https://github.com/Unique-AG/ai/issues/2801)) ([2c7136a](https://github.com/Unique-AG/ai/commit/2c7136afc2649102c9c391632ad4e5ba0f4befe0))
* **toolkit:** normalise citations before hallucination source selection ([#2703](https://github.com/Unique-AG/ai/issues/2703)) ([37743c3](https://github.com/Unique-AG/ai/commit/37743c36cba9f6fa1a413298a1f5b501ad074d2a))
* **toolkit:** use English for chat titles when the message language is unclear ([#2718](https://github.com/Unique-AG/ai/issues/2718)) ([39f27a2](https://github.com/Unique-AG/ai/commit/39f27a2267d9bfa5bb8bf9a762c1340529d1c475))


### Miscellaneous

* arm release 2026.48.0 ([5e94685](https://github.com/Unique-AG/ai/commit/5e946853ffddd477ce2af22aa5077a48e3a89c1f))

## [2026.46.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.44.0...unique-toolkit-v2026.46.0) (2026-11-06)


### Features

* **sdk, toolkit, orchestrator:** generate a short title for new chats ([#2651](https://github.com/Unique-AG/ai/issues/2651)) ([b157977](https://github.com/Unique-AG/ai/commit/b1579770d3390c1ec145fa1f56c978a52ee8623a))
* **toolkit:** add gemini-4-carbon model info [UN-28515] ([#2673](https://github.com/Unique-AG/ai/issues/2673)) ([eb132e0](https://github.com/Unique-AG/ai/commit/eb132e0b3e165715f4281c9da86a92d972158228))
* **toolkit:** add gpt-6.1-terra model info [UN-28622] ([#2684](https://github.com/Unique-AG/ai/issues/2684)) ([6bf8619](https://github.com/Unique-AG/ai/commit/6bf86198744660a79d80f3434a06023a94bbe972))
* **toolkit:** add kimi-k3.1-pro model info ([#2698](https://github.com/Unique-AG/ai/issues/2698)) ([c61b862](https://github.com/Unique-AG/ai/commit/c61b8625cf88bdd90fac2810b3c6386084bdaa9b))
* **toolkit:** mark assistant-generated chat uploads in content metadata [UN-28507] ([#2682](https://github.com/Unique-AG/ai/issues/2682)) ([b090262](https://github.com/Unique-AG/ai/commit/b0902628fae6350446645b3a8346d50084debf74))


### Bug Fixes

* **orchestrator:** validate prompt templates on config load ([#2667](https://github.com/Unique-AG/ai/issues/2667)) ([94033c6](https://github.com/Unique-AG/ai/commit/94033c6e68fc30030b551becbd055589a08dc2b8))
* **toolkit:** correct Kimi K3 and DeepSeek V4.1 Flash reasoning efforts [UN-28191] ([#2646](https://github.com/Unique-AG/ai/issues/2646)) ([bb59fe3](https://github.com/Unique-AG/ai/commit/bb59fe3d6531094ba2e4439ceecdac38ffffd5f6))
* **toolkit:** generate chat titles for scheduled runs in multi-segment chats ([#2705](https://github.com/Unique-AG/ai/issues/2705)) ([8b7ad94](https://github.com/Unique-AG/ai/commit/8b7ad94afe81bfccffae043638ed0271d0ecf7e5))
* **toolkit:** price cache reads and writes at their own rates [UN-28490] ([#2663](https://github.com/Unique-AG/ai/issues/2663)) ([3c43851](https://github.com/Unique-AG/ai/commit/3c438518189372af229a955abcc600593ce87685))
* **toolkit:** render configurable prompt templates in a jinja sandbox ([#2658](https://github.com/Unique-AG/ai/issues/2658)) ([87c67c7](https://github.com/Unique-AG/ai/commit/87c67c74384077953e88447a113614be7f701633))
* **toolkit:** show stored uploads outside the MIME catalog [UN-28414] ([#2652](https://github.com/Unique-AG/ai/issues/2652)) ([343c508](https://github.com/Unique-AG/ai/commit/343c5087c0d24c6161099e447e69797d6dc8190b))
* **toolkit:** stop logging generated file names [UN-28546] ([#2676](https://github.com/Unique-AG/ai/issues/2676)) ([0ec1f6f](https://github.com/Unique-AG/ai/commit/0ec1f6f83d9b1f97874f3ba3a85e558a8d219d85))


### Miscellaneous

* arm release 2026.46.0 ([0a6e2c9](https://github.com/Unique-AG/ai/commit/0a6e2c9b101fd5fa00919a5b2eb5b81994215fed))

## [2026.44.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.42.0...unique-toolkit-v2026.44.0) (2026-10-23)


### Features

* **sdk, toolkit:** raise LanguageModelCallError from the LLM error contract ([#2603](https://github.com/Unique-AG/ai/issues/2603)) ([f61ca2d](https://github.com/Unique-AG/ai/commit/f61ca2d94cd76978a00b81c6024ecea5736b41b2))
* **sdk:** add optional `excludeGptRequest` to `Message.list` and ([dd38954](https://github.com/Unique-AG/ai/commit/dd38954fce2063d7c243cb94223450cc8b49575f))
* **search:** add merge strategy and score options ([#2565](https://github.com/Unique-AG/ai/issues/2565)) ([5d71779](https://github.com/Unique-AG/ai/commit/5d71779b93aced9e08fed0a6222980c49b94fd16))
* **toolkit:** add claude-haiku-5-5 model info [UN-27193] ([#2546](https://github.com/Unique-AG/ai/issues/2546)) ([81252d1](https://github.com/Unique-AG/ai/commit/81252d1304d7882f49e9f2c95bf0b65a50c33c75))
* **toolkit:** add vertex-gemini-4-argon model info [UN-27413] ([#2562](https://github.com/Unique-AG/ai/issues/2562)) ([fcb9622](https://github.com/Unique-AG/ai/commit/fcb96223e4218a9f5acc6d406687c78279fbec79))
* **web-search:** gate Customized API proxy rollout [UN-26736] ([#2538](https://github.com/Unique-AG/ai/issues/2538)) ([6b85a0e](https://github.com/Unique-AG/ai/commit/6b85a0ef8b1ab15c2ae7a717c52ada7d2a84eeba))


### Bug Fixes

* **orchestrator:** prevent parallel tool context overflow [UN-27401] ([#2575](https://github.com/Unique-AG/ai/issues/2575)) ([95ec9ec](https://github.com/Unique-AG/ai/commit/95ec9ec8bc94033dea7e04c045fac6783327750f))
* **toolkit:** drop default reasoning effort for Claude Opus 4.5 [UN-27202] ([#2549](https://github.com/Unique-AG/ai/issues/2549)) ([91dac19](https://github.com/Unique-AG/ai/commit/91dac199344a62181f2d39825ce7dd72df5d2afe))
* **toolkit:** skip stored gptRequest when loading chat history [UN-27512] ([#2602](https://github.com/Unique-AG/ai/issues/2602)) ([dd38954](https://github.com/Unique-AG/ai/commit/dd38954fce2063d7c243cb94223450cc8b49575f))
* **toolkit:** stop overflow retry from resending an already-withheld batch [UN-27401] ([#2588](https://github.com/Unique-AG/ai/issues/2588)) ([2d88170](https://github.com/Unique-AG/ai/commit/2d881704e716068ad5291f77b6a1b39b27e686b0))


### Miscellaneous

* arm release 2026.44.0 ([4580110](https://github.com/Unique-AG/ai/commit/45801105f80b0faa89d69d19917913c7c6b093aa))

## [2026.42.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.40.0...unique-toolkit-v2026.42.0) (2026-10-09)


### Features

* **agentic_table:** support overwriting Answer Library rows in place [UN-26688] ([#2515](https://github.com/Unique-AG/ai/issues/2515)) ([6cf8f9c](https://github.com/Unique-AG/ai/commit/6cf8f9c8a7584a37a77e4bbc626570dd59b03d1c))
* **orchestrator:** improvement - list every chat upload with ingestion status and if searchable [UN-25228] ([#2526](https://github.com/Unique-AG/ai/issues/2526)) ([a25f47a](https://github.com/Unique-AG/ai/commit/a25f47afcf4cef78c3fd18066e60dfecd3154fe1))
* **toolkit:** add claude-sonnet-5-5 model info ([#2495](https://github.com/Unique-AG/ai/issues/2495)) ([884c946](https://github.com/Unique-AG/ai/commit/884c94672806beed1b0c6cc839df497bcd4d27f2))
* **toolkit:** add gemini-3-8-flash model info ([#2494](https://github.com/Unique-AG/ai/issues/2494)) ([2ce7577](https://github.com/Unique-AG/ai/commit/2ce7577fccf17d4c6aa2dceb56fedbbf253a0bb4))
* **toolkit:** add gemini-4-argon model info ([#2524](https://github.com/Unique-AG/ai/issues/2524)) ([44712ff](https://github.com/Unique-AG/ai/commit/44712ff36196b1397e37990c8f7585654bb6a617))
* **toolkit:** add GPT-6.1 Sol model info ([#2496](https://github.com/Unique-AG/ai/issues/2496)) ([e18ad7d](https://github.com/Unique-AG/ai/commit/e18ad7d24f556193edfa4055b0d8586a1551bd09))
* **toolkit:** add GPT-6.1 Sol model info ([#2496](https://github.com/Unique-AG/ai/issues/2496)) ([7d4e315](https://github.com/Unique-AG/ai/commit/7d4e315423ff1d12759dd07f096095f93d74570e))
* **toolkit:** add Phoeniqs GLM 5.3 Flash and Llama 4 Maverick [UN-26735] ([#2493](https://github.com/Unique-AG/ai/issues/2493)) ([8a04a9b](https://github.com/Unique-AG/ai/commit/8a04a9b5014f787c6d6e3a19bd950237c8ec815e))
* **toolkit:** keep the chat event thinking level ([#2505](https://github.com/Unique-AG/ai/issues/2505)) ([61a10d3](https://github.com/Unique-AG/ai/commit/61a10d3f5213cb0a3d9847bb4f5b5517f1762504))
* **toolkit:** record reasoning efforts for non-OpenAI models ([#2502](https://github.com/Unique-AG/ai/issues/2502)) ([81164b1](https://github.com/Unique-AG/ai/commit/81164b1b80d9f42f98cc2e6b21bd22e0c52eafb5))


### Bug Fixes

* **toolkit:** add layout rules to code interpreter prompt to stop overlapping text [UN-26625] ([#2531](https://github.com/Unique-AG/ai/issues/2531)) ([01fb01f](https://github.com/Unique-AG/ai/commit/01fb01fde778142ad1fbfe1da02c5a189d11f127))
* **toolkit:** drop hosted tools from forced Responses requests ([#2510](https://github.com/Unique-AG/ai/issues/2510)) ([d3510ce](https://github.com/Unique-AG/ai/commit/d3510ce7d90da10097205dd439dc22a517e4832c))
* **toolkit:** fail fast on code interpreter container file uploads [UN-25045] ([#2401](https://github.com/Unique-AG/ai/issues/2401)) ([1ecae59](https://github.com/Unique-AG/ai/commit/1ecae59392d2aef0b6514ca599d39886dc8a5aed))
* **toolkit:** revert hosted-tool drop on forced requests ([#2512](https://github.com/Unique-AG/ai/issues/2512)) ([402eca2](https://github.com/Unique-AG/ai/commit/402eca2474c78bead2608c822507ec2186aacbe9))


### Miscellaneous

* arm release 2026.42.0 ([da4063c](https://github.com/Unique-AG/ai/commit/da4063cd617b6c3cd03019735a1fc8d34a574538))

## [2026.40.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.38.0...unique-toolkit-v2026.40.0) (2026-09-24)


### Features

* **agentic_table:** support emitLibrarySheetVerifiedEvent on bulk row status updates [UN-26243] ([#2474](https://github.com/Unique-AG/ai/issues/2474)) ([25f90d7](https://github.com/Unique-AG/ai/commit/25f90d7fded0dd33028cca206e22e705fef6c332))
* **code-interpreter:** turn fence feature flag into config ([#2457](https://github.com/Unique-AG/ai/issues/2457)) ([2de750d](https://github.com/Unique-AG/ai/commit/2de750ddab97a44be3945a1eb26288793b4860ab))
* **code-interpreter:** turn HTML fence feature flag into config [UN-17927] ([#2459](https://github.com/Unique-AG/ai/issues/2459)) ([e2d1ec1](https://github.com/Unique-AG/ai/commit/e2d1ec15a7cc9774b2c99dd7af67183fa2a63aee))
* **toolkit:** add claude-opus-5-5 model info ([#2476](https://github.com/Unique-AG/ai/issues/2476)) ([904cea9](https://github.com/Unique-AG/ai/commit/904cea956f89eb749a0687ed5e28c1a02b2041e4))
* **toolkit:** add deepseek-v4-1-flash model info ([#2469](https://github.com/Unique-AG/ai/issues/2469)) ([53a2d21](https://github.com/Unique-AG/ai/commit/53a2d213b6d2eecc005b887cd1a578cbaeadb28e))
* **toolkit:** add gemini-3-8-flash model info ([#2483](https://github.com/Unique-AG/ai/issues/2483)) ([461084f](https://github.com/Unique-AG/ai/commit/461084fc53496a67f96050d05fd7b4cf84c010a5))
* **toolkit:** add gpt-6-luna and gpt-6-sol model info ([#2477](https://github.com/Unique-AG/ai/issues/2477)) ([d6daaa0](https://github.com/Unique-AG/ai/commit/d6daaa00f4ff472928e7546862e21b985e2ade0d))
* **toolkit:** add grok-4-7 model info ([#2468](https://github.com/Unique-AG/ai/issues/2468)) ([26aa02b](https://github.com/Unique-AG/ai/commit/26aa02b6cba9bd262432beeef55af4898546c501))
* **toolkit:** add system-interrupted turn marker and CANCELLED log status [UN-24137] ([#2455](https://github.com/Unique-AG/ai/issues/2455)) ([45ed838](https://github.com/Unique-AG/ai/commit/45ed83849b5cdcff50565da4ce7e783e43690294))
* **toolkit:** use generic code display enable label [UN-25902] ([#2449](https://github.com/Unique-AG/ai/issues/2449)) ([c3d4d1a](https://github.com/Unique-AG/ai/commit/c3d4d1a1f434853a649acf82d15f6ae0998caad3))


### Bug Fixes

* **evaluation:** omit the conversation section when there is no history ([#2447](https://github.com/Unique-AG/ai/issues/2447)) ([b6f94c1](https://github.com/Unique-AG/ai/commit/b6f94c1123e24a575f376d87ef41c621fe13c7e9))
* **orchestrator:** stop forcing tool_choice on Opus 5.5 ([#2487](https://github.com/Unique-AG/ai/issues/2487)) ([d788578](https://github.com/Unique-AG/ai/commit/d7885789a99e1ad1026e4809c91a0908d963aa8f))


### Miscellaneous

* arm release 2026.40.0 ([f4a6377](https://github.com/Unique-AG/ai/commit/f4a6377a9e39f6bf9da0289d790f8f80e1bb89ed))

## [2026.38.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.36.0...unique-toolkit-v2026.38.0) (2026-09-10)


### Features

* **toolkit:** add gpt-5.4-mini model info [UN-25639] ([#2426](https://github.com/Unique-AG/ai/issues/2426)) ([84bccb3](https://github.com/Unique-AG/ai/commit/84bccb33557424c23f6ea6f6b7714cfae4d9ef5f))
* **toolkit:** add GPT-6 Astra model info [UN-25480] ([#2420](https://github.com/Unique-AG/ai/issues/2420)) ([b69c19f](https://github.com/Unique-AG/ai/commit/b69c19fdebd6d3219fbaf155ca183461f26e9b9f))
* **toolkit:** add grok-4-6 model info [UN-24804] ([#2375](https://github.com/Unique-AG/ai/issues/2375)) ([b98be4d](https://github.com/Unique-AG/ai/commit/b98be4d8386fa077aa707f934324a81e04fc2653))
* **toolkit:** add optional userAbortedAt on magic table sheet [UN-25482] ([#2404](https://github.com/Unique-AG/ai/issues/2404)) ([5eb2ddc](https://github.com/Unique-AG/ai/commit/5eb2ddc0921abe2984f0746a95ed6dc6a867e498))
* **toolkit:** apply long-context pricing tier in invocation cost [UN-25193] ([#2391](https://github.com/Unique-AG/ai/issues/2391)) ([0379d67](https://github.com/Unique-AG/ai/commit/0379d67875aecfbbc7d20b5736ef3c5f67292929))
* **unique_toolkit:** add shared memory monitoring and TTL cache bounds ([#2379](https://github.com/Unique-AG/ai/issues/2379)) ([0a5112c](https://github.com/Unique-AG/ai/commit/0a5112c53aa9785a0003045e1833c5a9369665d7))


### Bug Fixes

* **toolkit:** AskUser confirmations rely on the Confirm button, not a boolean field ([#2429](https://github.com/Unique-AG/ai/issues/2429)) ([1bc48d5](https://github.com/Unique-AG/ai/commit/1bc48d5a2728d47ccff7b04c0e615c050b6a5c78))
* **toolkit:** await cancelled content-tree fan-out via TaskGroup ([#2382](https://github.com/Unique-AG/ai/issues/2382)) ([061e2f6](https://github.com/Unique-AG/ai/commit/061e2f61b1888668f13eda0b46ebc390872393fb))
* **toolkit:** await cancelled search fan-out via TaskGroup ([#2357](https://github.com/Unique-AG/ai/issues/2357)) ([ca7ea8b](https://github.com/Unique-AG/ai/commit/ca7ea8be5640a746a5df57360843be749b96f331))
* **toolkit:** map chat-completions verbosity/reasoning_effort to Responses API params ([#2390](https://github.com/Unique-AG/ai/issues/2390)) ([2cb722a](https://github.com/Unique-AG/ai/commit/2cb722abc14286d32841159b8ef0cae5f3cec47f))
* **toolkit:** recognise .msg/.eml chat uploads as documents ([#2386](https://github.com/Unique-AG/ai/issues/2386)) ([b256fcd](https://github.com/Unique-AG/ai/commit/b256fcdd4d719afa0ae6a162206016290d42389b))
* **toolkit:** set GPT-5.6 knowledge cutoff to 2026-02-16 [UN-25526] ([#2407](https://github.com/Unique-AG/ai/issues/2407)) ([e6604a5](https://github.com/Unique-AG/ai/commit/e6604a5cb2703989fc44f2ff67f70f27a754e296))
* **toolkit:** support xhigh reasoning effort for GPT-5.1 Codex models [UN-25265] ([#2395](https://github.com/Unique-AG/ai/issues/2395)) ([776ee80](https://github.com/Unique-AG/ai/commit/776ee80fbdd68fc581da3680394c0dcdc69326ab))
* **toolkit:** tolerate cache-pricing fields in model cost catalog ([#2365](https://github.com/Unique-AG/ai/issues/2365)) ([4523cf0](https://github.com/Unique-AG/ai/commit/4523cf0eff29d539b5a8be33b8b5cc691a871734))
* **unique_toolkit:** Fix code interpreter generated files failing ([#2367](https://github.com/Unique-AG/ai/issues/2367)) ([a575eb1](https://github.com/Unique-AG/ai/commit/a575eb1483b215bfda225680f386f3b981066c43))


### Miscellaneous

* arm release 2026.38.0 ([c827b03](https://github.com/Unique-AG/ai/commit/c827b03349c0f510c235b55762386a36f93910b1))

## [2026.36.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.34.0...unique-toolkit-v2026.36.0) (2026-08-31)


### Features

* **agentic:** promote MCP unique.app/reference into content_chunks [UN-24212] ([#2265](https://github.com/Unique-AG/ai/issues/2265)) ([a8d19ff](https://github.com/Unique-AG/ai/commit/a8d19ff5cf64e8f128f552abd9f2c3dedfc9a00e))
* **search-proxy:** default Bing market from environment ([#2352](https://github.com/Unique-AG/ai/issues/2352)) ([6862cad](https://github.com/Unique-AG/ai/commit/6862cad628d08f72517351875344429e8b5adc09))
* **toolkit:** add bulk library-sheet-row verified metadata [UN-24872] ([#2342](https://github.com/Unique-AG/ai/issues/2342)) ([ec43a7b](https://github.com/Unique-AG/ai/commit/ec43a7b067f0546f768633db88aa263b4c0d30f0))
* **toolkit:** add InvocationStatsCollector [UN-24486] ([#2302](https://github.com/Unique-AG/ai/issues/2302)) ([c6fbcb4](https://github.com/Unique-AG/ai/commit/c6fbcb46d12fe6a95887ca9b0b85c47f548f80af))
* **toolkit:** add magic-table bulk rerun-rows event schema [UN-24275] ([#2340](https://github.com/Unique-AG/ai/issues/2340)) ([16e8838](https://github.com/Unique-AG/ai/commit/16e88389bc58ea122fda5a86bd09961d6664173f))
* **toolkit:** add Phoeniqs GLM 5.2, DeepSeek V4 Flash, and Gemma 4 31B model info [UN-23688] ([#2336](https://github.com/Unique-AG/ai/issues/2336)) ([3dfca33](https://github.com/Unique-AG/ai/commit/3dfca33bf67012deb78a05acaaadeb588433631e))
* **toolkit:** forward x-assistant-message-id on attributed completions [UN-24452] ([#2286](https://github.com/Unique-AG/ai/issues/2286)) ([f85fbd3](https://github.com/Unique-AG/ai/commit/f85fbd3cb1c953e25e3cf019208aaeb559d15fe5))
* **toolkit:** walk visible content tree via folder listings ([#2311](https://github.com/Unique-AG/ai/issues/2311)) ([e903c44](https://github.com/Unique-AG/ai/commit/e903c445dc397700071bb7556e6ac452cfc91b3b))
* **unique-toolkit:** office PDF previews for code-interpreter artifacts [UN-23808] ([#2295](https://github.com/Unique-AG/ai/issues/2295)) ([f946460](https://github.com/Unique-AG/ai/commit/f9464600ed6e731cf8d8930ccd0bfae53ef39783))


### Bug Fixes

* **toolkit:** clamp LLM temperature in Python streaming [UN-23221] ([#2268](https://github.com/Unique-AG/ai/issues/2268)) ([cf97423](https://github.com/Unique-AG/ai/commit/cf974234a85f312f2a62a966f608fdf5cb736c0b))
* **toolkit:** send model value not enum name on responses API ([#2314](https://github.com/Unique-AG/ai/issues/2314)) ([fcee007](https://github.com/Unique-AG/ai/commit/fcee0075303deb60ee711e0bcdb9919468892f61))
* **unique_toolkit:** Log exceptions when failing to download images ([#2334](https://github.com/Unique-AG/ai/issues/2334)) ([9b54a6e](https://github.com/Unique-AG/ai/commit/9b54a6e6f79e49ad48f83146881f999fbd07305e))


### Miscellaneous

* arm release 2026.36.0 ([7882253](https://github.com/Unique-AG/ai/commit/788225328a78ebc31e264e085d3d843e145063fb))

## [2026.34.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.32.0...unique-toolkit-v2026.34.0) (2026-08-14)


### ⚠ BREAKING CHANGES

* **sdk:** `AgenticTable.get_sheet_data` no longer accepts `scopeToAssignedRows`; `AgenticTableService.get_sheet` no longer accepts `scope_to_assigned_rows`. Default behavior was already unscoped at the client; gateway-side scoping remains automatic.

### Features

* **agentic-table:** add row-metadata write to SDK and toolkit ([#2245](https://github.com/Unique-AG/ai/issues/2245)) ([eafb152](https://github.com/Unique-AG/ai/commit/eafb152c222ed3648d137707cdc1154f77c61734))
* **toolkit:** add opt-in OpenTelemetry tracing ([#2182](https://github.com/Unique-AG/ai/issues/2182)) ([1af41b9](https://github.com/Unique-AG/ai/commit/1af41b99c925b72c822134f7fed679f7c7668c55))
* **unique-toolkit:** adding grok 4.5 and gemini 3.6 flash to toolkit ([#2194](https://github.com/Unique-AG/ai/issues/2194)) ([b27e90f](https://github.com/Unique-AG/ai/commit/b27e90fb8592c75fffded2b2b6fc7de47ef515c6))
* **unique-toolkit:** use remote FeatureFlagClient with FeatureFlags settings fallback ([#1970](https://github.com/Unique-AG/ai/issues/1970)) ([2ddf869](https://github.com/Unique-AG/ai/commit/2ddf869a2f42f108547d6a3088f7fe7e316333fa))
* **web-search:** add elicitation outcomes in analytics ([#2225](https://github.com/Unique-AG/ai/issues/2225)) ([aadc5c8](https://github.com/Unique-AG/ai/commit/aadc5c8117d7184914b95ceca1748b5ce02060c3))


### Bug Fixes

* **agentic-table:** wait_for_artifacts must not pin on stale duplicate artifact records [UN-23742] ([#2192](https://github.com/Unique-AG/ai/issues/2192)) ([355c18d](https://github.com/Unique-AG/ai/commit/355c18d1523cf62707017607e9a6c8d3a569ee4f))
* claude tokenizer offset ([#2243](https://github.com/Unique-AG/ai/issues/2243)) ([80c4b49](https://github.com/Unique-AG/ai/commit/80c4b4943a6a85f3b649a98d72076c7127d3e7e0))
* **history_manager:** shrink tool content before dropping turns ([#2128](https://github.com/Unique-AG/ai/issues/2128)) ([47100bd](https://github.com/Unique-AG/ai/commit/47100bd9c5b7d0c79e2db31d764fef05607dc91b))
* **language-model:** translate max_tokens to max_completion_tokens for reasoning models ([#2252](https://github.com/Unique-AG/ai/issues/2252)) ([f5d2893](https://github.com/Unique-AG/ai/commit/f5d2893cc90c9f512c9c5013970ea57a985635de))
* **toolkit:** attribute secondary LLM usage [UN-20749] ([#2235](https://github.com/Unique-AG/ai/issues/2235)) ([e807508](https://github.com/Unique-AG/ai/commit/e80750874d6379b67ffefdb28e7857a923209ad1))
* **toolkit:** default ChatMessageAssessment.object to "message-assessment" (UN-24145) ([#2251](https://github.com/Unique-AG/ai/issues/2251)) ([1377656](https://github.com/Unique-AG/ai/commit/13776568ecd920ccf848bf9cf1de73f1a4d4f8e4))
* **toolkit:** skip /public prefix for unique-api base URLs ([#2233](https://github.com/Unique-AG/ai/issues/2233)) ([308fa6a](https://github.com/Unique-AG/ai/commit/308fa6ae7952df197ea13ef6e3cc42f859705783))
* **unique-toolkit:** Claude Sonnet 5 Token Counting Correction ([#2236](https://github.com/Unique-AG/ai/issues/2236)) ([9118b7a](https://github.com/Unique-AG/ai/commit/9118b7a2425b78205662a3711ee5e97895af2315))


### Miscellaneous

* arm release 2026.34.0 ([994fbe8](https://github.com/Unique-AG/ai/commit/994fbe88cd4873caa0c8319489e72bb25ac159dc))
* **sdk:** remove unused scopeToAssignedRows from sheet reads ([#2241](https://github.com/Unique-AG/ai/issues/2241)) ([08f1fb2](https://github.com/Unique-AG/ai/commit/08f1fb2ef2d55e12728bb829a4bd5b0112b18403))

## [2026.32.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.30.0...unique-toolkit-v2026.32.0) (2026-07-31)


### Features

* **cli:** agentic-table rerun-row for re-answering a single row [UN-22201] ([#2173](https://github.com/Unique-AG/ai/issues/2173)) ([2199613](https://github.com/Unique-AG/ai/commit/2199613af689e7dbed5fa822b7e273fa15146430))
* Pricing analytics ([#2146](https://github.com/Unique-AG/ai/issues/2146)) ([57cb3fc](https://github.com/Unique-AG/ai/commit/57cb3fc9ac5e0e09fe30ccf0e03fd694cde4122c))
* **search-proxy:** per-URL crawl outcome metrics with HTTP status ([#2132](https://github.com/Unique-AG/ai/issues/2132)) ([0665906](https://github.com/Unique-AG/ai/commit/066590624739ffa19e26579c6e542634073166d5))
* Token count analytics ([#2112](https://github.com/Unique-AG/ai/issues/2112)) ([f475dc4](https://github.com/Unique-AG/ai/commit/f475dc4606dd723e0fecfcdd09ace2f9c329e960))
* **unique_mcp:** async per-request identity resolver, OIDC scope advertisement ([#2123](https://github.com/Unique-AG/ai/issues/2123)) ([6434827](https://github.com/Unique-AG/ai/commit/643482760aacdffb270082b8a1d0b091985731d6))
* **unique-toolkit:** add Kimi K3 model info [UN-23208] ([#2177](https://github.com/Unique-AG/ai/issues/2177)) ([3b7fac6](https://github.com/Unique-AG/ai/commit/3b7fac6638389c40b32bb46fa1fd7c39e712c861))
* **unique-toolkit:** adding opus 5 to llm info ([#2159](https://github.com/Unique-AG/ai/issues/2159)) ([8f16e6c](https://github.com/Unique-AG/ai/commit/8f16e6c2d8ab4e64bc638fd89d35bbb1e6804295))


### Bug Fixes

* **security:** bump mcp and starlette via constraint-dependencies ([#2126](https://github.com/Unique-AG/ai/issues/2126)) ([aef8e10](https://github.com/Unique-AG/ai/commit/aef8e107a221d3df1579cad1fb9a78655ce16590))
* **toolkit:** allow MessageLogEvent type "Todo" with status field ([#2119](https://github.com/Unique-AG/ai/issues/2119)) ([2aa14f6](https://github.com/Unique-AG/ai/commit/2aa14f65c25b87c6a217632596d87e90288b54cf))
* user memory message logs ([#2160](https://github.com/Unique-AG/ai/issues/2160)) ([d8fb962](https://github.com/Unique-AG/ai/commit/d8fb962d4068103cbfb6d8b94f6be627fe73e7f0))


### Miscellaneous

* arm release 2026.32.0 ([6084f04](https://github.com/Unique-AG/ai/commit/6084f0413c8611f1493a00288e4b69797198c3cd))

## [2026.30.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.28.0...unique-toolkit-v2026.30.0) (2026-07-17)


### Features

* **agentic-table:** SDK + toolkit wrappers for the public sheet lifecycle (UBP CLI, R1) ([#2052](https://github.com/Unique-AG/ai/issues/2052)) ([6762d3e](https://github.com/Unique-AG/ai/commit/6762d3ec9a87624986e98487640742dba01d2b2a))
* **mcp:** config-driven reference mapping for MCP list-result citations ([#1994](https://github.com/Unique-AG/ai/issues/1994)) ([e05cb21](https://github.com/Unique-AG/ai/commit/e05cb21f8497b4755e114bfaa84ff1f51b1df0d3))
* **toolkit:** kimi k2.6 to llm info ([#2007](https://github.com/Unique-AG/ai/issues/2007)) ([2ece007](https://github.com/Unique-AG/ai/commit/2ece007a90092a32db983f87d6bc7e7ce4d65c6d))
* **unique_toolkit:** Adapt progress messages for code interpreter ([#1989](https://github.com/Unique-AG/ai/issues/1989)) ([052f143](https://github.com/Unique-AG/ai/commit/052f143910dfb2c0cadd3f8f7843c6c00b083aed))
* **unique_toolkit:** add analytics debug-info snapshot [UN-22110] ([#2055](https://github.com/Unique-AG/ai/issues/2055)) ([fbcbe72](https://github.com/Unique-AG/ai/commit/fbcbe72eef4bf0e697b4eb7acaed73bb7f055deb))
* **unique_toolkit:** add artifact output size analytics ([#2102](https://github.com/Unique-AG/ai/issues/2102)) ([a778134](https://github.com/Unique-AG/ai/commit/a7781340641854c7c36479d6390244be12a4f3d0)), closes [#2076](https://github.com/Unique-AG/ai/issues/2076)
* **unique_toolkit:** expose per-invocation LLM usage with model identity [UN-20907] (1/3) ([#2051](https://github.com/Unique-AG/ai/issues/2051)) ([9d2d89a](https://github.com/Unique-AG/ai/commit/9d2d89a379e2dcda3833d6fe5eaf4c488a50079b))
* **unique_toolkit:** populate artifact analytics fields [UN-22110] ([#2076](https://github.com/Unique-AG/ai/issues/2076)) ([fa31ec8](https://github.com/Unique-AG/ai/commit/fa31ec84d5ce8604fd4e48f4685ce7f129ff8c51))
* **unique_toolkit:** Reenable file content serialization ([#2048](https://github.com/Unique-AG/ai/issues/2048)) ([256fbda](https://github.com/Unique-AG/ai/commit/256fbdacd2c9545e6a4950eb0451d67c23a3c22b))
* **unique_toolkit:** Support lazy code interpreter loading ([#1997](https://github.com/Unique-AG/ai/issues/1997)) ([fb72d4c](https://github.com/Unique-AG/ai/commit/fb72d4c7afe88be9c0b7740b22818bab80c20acd))
* **unique-orchestrator:** adding analytics parameters to debug info ([#2063](https://github.com/Unique-AG/ai/issues/2063)) ([e42d6ce](https://github.com/Unique-AG/ai/commit/e42d6ce15e164cf4729794997c564462743d4cb5))
* **unique-toolkit:** expose config_error for demoted tool configs [UN-17197] ([#2012](https://github.com/Unique-AG/ai/issues/2012)) ([c33521f](https://github.com/Unique-AG/ai/commit/c33521f38bc50277e5572d6ace8f36215b96102f))
* **unique-toolkit:** GPT 56 models to llm info ([#2053](https://github.com/Unique-AG/ai/issues/2053)) ([f831f54](https://github.com/Unique-AG/ai/commit/f831f54e96f4761330cff2865f073f93c12e9d16))
* update logging and config of context memory ([#2098](https://github.com/Unique-AG/ai/issues/2098)) ([a38625e](https://github.com/Unique-AG/ai/commit/a38625efe25891a82e04ea6477113f43d94eaa62))


### Bug Fixes

* **chat:** resolve namespace-package KeyError for unique_toolkit.chat.deprecated ([#1862](https://github.com/Unique-AG/ai/issues/1862)) ([262723f](https://github.com/Unique-AG/ai/commit/262723fa54e3ef9148f4d7067b6ff1000b8a59ce))
* **toolkit:** correct input token glm52 ([#2006](https://github.com/Unique-AG/ai/issues/2006)) ([ae1f2e7](https://github.com/Unique-AG/ai/commit/ae1f2e7f9e7ae558d6d56d3974450729cb611208))
* **toolkit:** surface code-interpreter upload failures instead of silently dropping files [UN-23109] ([#2089](https://github.com/Unique-AG/ai/issues/2089)) ([6188f6a](https://github.com/Unique-AG/ai/commit/6188f6a63eb2c4ae8b12955e83f214090a7c488e))
* **unique_toolkit:** add OVERLAPS/NOT_OVERLAPS UniqueQL operators ([#2028](https://github.com/Unique-AG/ai/issues/2028)) ([bfc33db](https://github.com/Unique-AG/ai/commit/bfc33dbdc8a1d913c1d23c5fe31f15f9fc3bbe29))
* **unique_toolkit:** allow setting stoppedStreamingAt before post-processing ([#2046](https://github.com/Unique-AG/ai/issues/2046)) ([c121583](https://github.com/Unique-AG/ai/commit/c121583907c59ffbf47dd7bb8c5797f1f2463173))
* **unique_toolkit:** Handle large tool responses that are not search … ([#2061](https://github.com/Unique-AG/ai/issues/2061)) ([48ccbb0](https://github.com/Unique-AG/ai/commit/48ccbb0bf84985fd739fc0c1f64e56d0ab733c84))
* **unique_toolkit:** token-set fuzzy scoring + chat_id=None correctness fix ([#2026](https://github.com/Unique-AG/ai/issues/2026)) ([9a1ca85](https://github.com/Unique-AG/ai/commit/9a1ca8536f66e9bd4db433d6937125a88063a6f3))
* **unique_toolkit:** Use message event endpoint for streaming tokens ([#2017](https://github.com/Unique-AG/ai/issues/2017)) ([cde9b5c](https://github.com/Unique-AG/ai/commit/cde9b5cddaeae308ebdbac517df99a862d2e391d))
* **unique-toolkit:** retarget stop polling to active assistant segment [UN-22747] ([#2024](https://github.com/Unique-AG/ai/issues/2024)) ([67485a5](https://github.com/Unique-AG/ai/commit/67485a5c42235e49f0562f92ff56773994533ab4))
* **unique-toolkit:** UN-19154 chat_service _LOGGER not appearing in logs ([#1864](https://github.com/Unique-AG/ai/issues/1864)) ([4ac1a5c](https://github.com/Unique-AG/ai/commit/4ac1a5ca8898bbd921c078c499d2f84363525522))


### Miscellaneous

* arm release 2026.30.0 ([94e018f](https://github.com/Unique-AG/ai/commit/94e018fa010fb5a0ffd8f449cf078c604b7c12ee))

## [2026.28.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.26.0...unique-toolkit-v2026.28.0) (2026-07-03)


### ⚠ BREAKING CHANGES

* **unique_toolkit:** MagicTableEvent no longer subclasses ChatEvent—use AssistantWebhookEvent for the shared envelope; get_initial_debug_info is ChatEvent-only (AttributeError otherwise). MagicTableBasePayload no longer carries stub user_message/assistant_message defaults.

### Features

* carry MCP reference enrichment fields end to end [UN-22310] ([#1953](https://github.com/Unique-AG/ai/issues/1953)) ([ea4c147](https://github.com/Unique-AG/ai/commit/ea4c1477137fa01ee7c7f6ebc7043cbec37abdd8))
* **dci:** cite read-method taxonomy + multimodal hallucination context [UN-21765] ([#1895](https://github.com/Unique-AG/ai/issues/1895)) ([b02fdcb](https://github.com/Unique-AG/ai/commit/b02fdcb7eb3b625a9f8da4f006b548428d048542))
* **mcp:** reference + groundedness support for MCP tool results ([#1896](https://github.com/Unique-AG/ai/issues/1896)) ([84eb29d](https://github.com/Unique-AG/ai/commit/84eb29d309880fdf887be48902a77b46c587287e))
* Migrate search engine configuration from proxy core ([#1966](https://github.com/Unique-AG/ai/issues/1966)) ([6693d37](https://github.com/Unique-AG/ai/commit/6693d378b1d5626ec881b2f91ed490afb7cf4471))
* **sdk, toolkit:** allow segment_kind on message modify (UN-22153) ([#1992](https://github.com/Unique-AG/ai/issues/1992)) ([4c62b84](https://github.com/Unique-AG/ai/commit/4c62b84b68f61966784365be1744f564a9e53859))
* **toolkit:** add SDK connection probe for API reachability ([#1954](https://github.com/Unique-AG/ai/issues/1954)) ([0c6c09c](https://github.com/Unique-AG/ai/commit/0c6c09c7efdd7c12d64ca58a8b7dc058326e4386))
* **toolkit:** add segment_kind/response_turn_id params to create_assistant_message_async [UN-22064] ([#1948](https://github.com/Unique-AG/ai/issues/1948)) ([6784095](https://github.com/Unique-AG/ai/commit/6784095781676a034a4d0020b669e366f397e4e6))
* **toolkit:** adding fable 5, sonnet 5, deepseek v4, glm 5.1 & 5.2 to llm info ([#1985](https://github.com/Unique-AG/ai/issues/1985)) ([9c8037d](https://github.com/Unique-AG/ai/commit/9c8037d578cd6f2ef80623d45840c64ee9cf2b5c))
* **unique_toolkit:** Implement the `AskUser` tool ([#1653](https://github.com/Unique-AG/ai/issues/1653)) ([b2cec51](https://github.com/Unique-AG/ai/commit/b2cec513c6344e4582bb876384a260c2120ebb6b))


### Bug Fixes

* **toolkit:** inject shared ChatService into tools at construction ([#2000](https://github.com/Unique-AG/ai/issues/2000)) ([695697f](https://github.com/Unique-AG/ai/commit/695697f0ef487a3ccae4d1afea6c22944a1ccf7e))
* **unique_toolkit:** Fix parsing of tool calls in new streaming imple… ([#1922](https://github.com/Unique-AG/ai/issues/1922)) ([524aaab](https://github.com/Unique-AG/ai/commit/524aaabb8b14c15b3c99ec636acacc08de10d338))
* **unique_toolkit:** Fix setting of `completedAt` and `stoppedStreamingAt` flags when str… ([#1958](https://github.com/Unique-AG/ai/issues/1958)) ([6b1553d](https://github.com/Unique-AG/ai/commit/6b1553d5c21eec6ca10e12f3245ff8114e898532))
* **unique-toolkit:** graceful tool initialization [UN-17197] ([#1076](https://github.com/Unique-AG/ai/issues/1076)) ([09fbd91](https://github.com/Unique-AG/ai/commit/09fbd91e4742dbc47028cec7e0a8e43c0c38ab0b))
* **unique-toolkit:** preserve concrete config for valid disabled tools [UN-17197] ([#1979](https://github.com/Unique-AG/ai/issues/1979)) ([08dda03](https://github.com/Unique-AG/ai/commit/08dda03dad1e2b231e9d3bd42d0442eece621196))


### Miscellaneous

* arm release 2026.28.0 ([e890f5e](https://github.com/Unique-AG/ai/commit/e890f5ecc6217d885dbdb4a3d6f093237320e1bd))
* **unique_toolkit:** split ChatEvent and MagicTableEvent webhook types ([#1937](https://github.com/Unique-AG/ai/issues/1937)) ([ec75cda](https://github.com/Unique-AG/ai/commit/ec75cda5b3d79c74342f468ed3a9c61a639c76d9))

## [2026.26.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.24.0...unique-toolkit-v2026.26.0) (2026-06-22)


### Features

* Add llm info for Opus 4.8 ([#1843](https://github.com/Unique-AG/ai/issues/1843)) ([1b38057](https://github.com/Unique-AG/ai/commit/1b38057b1a0479a382cb508665ce74f7cf958059))
* **sdk:** add scopeToAssignedRows for magic table sheet reads ([#1808](https://github.com/Unique-AG/ai/issues/1808)) ([c7c4bc9](https://github.com/Unique-AG/ai/commit/c7c4bc9ef32ae210becdce71d150ce2e30699eb0))
* **toolkit:** preserve requestedByUserId on generate-artifact payload ([#1818](https://github.com/Unique-AG/ai/issues/1818)) ([68ac537](https://github.com/Unique-AG/ai/commit/68ac537d3c20f9bf7e3e063056e745dc4453597f))


### Bug Fixes

* **sdk:** filter nullable request headers ([#1906](https://github.com/Unique-AG/ai/issues/1906)) ([8d20580](https://github.com/Unique-AG/ai/commit/8d20580f2a3e0aff5d1915f5597e2a71e1efad16))
* **toolkit:** add configurable ApiType for UniqueApi base paths ([#1860](https://github.com/Unique-AG/ai/issues/1860)) ([4dcce2f](https://github.com/Unique-AG/ai/commit/4dcce2ff9410c4f0b97d8a24a8f1c4fbec2fd12b))
* **unique_toolkit:** Catch all exceptions when checking code executio… ([#1863](https://github.com/Unique-AG/ai/issues/1863)) ([419c089](https://github.com/Unique-AG/ai/commit/419c0892f8b11ccf09a4c3880e1ed1f67a76ff1a))


### Miscellaneous

* arm release 2026.26.0 ([d3c79b3](https://github.com/Unique-AG/ai/commit/d3c79b385f2714ab9c6237a545da21dea0cfb34a))

## [2026.24.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.22.0...unique-toolkit-v2026.24.0) (2026-06-04)


### Features

* Enable model picking ([#1735](https://github.com/Unique-AG/ai/issues/1735)) ([753eab5](https://github.com/Unique-AG/ai/commit/753eab56adc3097c269b5c62da4bd2e09d7f871f))
* **feature-flags:** add get_feature_flag_client / is_flag_enabled helpers (UN-20510) ([#1768](https://github.com/Unique-AG/ai/issues/1768)) ([def94ee](https://github.com/Unique-AG/ai/commit/def94ee621c79dc3c06d253980618f89ce6de23a))
* **kb-config:** replace loose metadata_filter type with validated UniqueQLDict ([#1696](https://github.com/Unique-AG/ai/issues/1696)) ([0915be3](https://github.com/Unique-AG/ai/commit/0915be3f1d263d87f7e873d1494b83ae61ada093))
* **unique_toolkit:** multiprocess-aware metrics + python_ prefix rename (UN-19849) ([#1652](https://github.com/Unique-AG/ai/issues/1652)) ([3a1b762](https://github.com/Unique-AG/ai/commit/3a1b762907dc054d7475b94712df10c08efcd256))
* **unique-toolkit:** add FeatureFlagClient to experimental/resources (UN-20510) ([#1715](https://github.com/Unique-AG/ai/issues/1715)) ([4601a4d](https://github.com/Unique-AG/ai/commit/4601a4dfd750bc2e45cf2354164d8ff3c5e2bb0d))
* **unique-toolkit:** allow sub-agents to take orchestrator control ([#1737](https://github.com/Unique-AG/ai/issues/1737)) ([cd711ce](https://github.com/Unique-AG/ai/commit/cd711ced727dc1f1c3440274c141da4b24337ad7))
* **unique-toolkit:** UN-20677 runnable doc examples via uv ([#1742](https://github.com/Unique-AG/ai/issues/1742)) ([7c7e058](https://github.com/Unique-AG/ai/commit/7c7e058575b10084233fa17249ec69c6580796ce))


### Bug Fixes

* **code-interpreter:** prevent Plotly header overlap in HTML artifacts (UN-21182) ([#1749](https://github.com/Unique-AG/ai/issues/1749)) ([d77ccce](https://github.com/Unique-AG/ai/commit/d77ccce92e4f0a42273dd65c0a59a8cacc3e4540))
* **deps:** resolve open Dependabot alerts via constraint-dependencies ([#1751](https://github.com/Unique-AG/ai/issues/1751)) ([f92b9f5](https://github.com/Unique-AG/ai/commit/f92b9f5d1c9d2145316d2bf1f9b91b8b359c2324))
* **short-term-memory:** return None instead of crashing on empty SDK response ([#1730](https://github.com/Unique-AG/ai/issues/1730)) ([3fa5bc0](https://github.com/Unique-AG/ai/commit/3fa5bc0e33d50dca26792eed5652409d695a03e7))
* **toolkit:** clarify code interpreter dangling-link UX (UN-21188) ([#1750](https://github.com/Unique-AG/ai/issues/1750)) ([9f4b836](https://github.com/Unique-AG/ai/commit/9f4b83671a522a93ae2ecfa9ea94da2671996e11))


### Miscellaneous

* arm release 2026.24.0 ([2b3ff5d](https://github.com/Unique-AG/ai/commit/2b3ff5d2e13c4c98cd0012f0306db10f980aa886))

## [2026.22.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.20.0...unique-toolkit-v2026.22.0) (2026-05-21)


### Features

* **toolkit:** Adopt settings to better manage hardcoded values ([#1626](https://github.com/Unique-AG/ai/issues/1626)) ([ebdb018](https://github.com/Unique-AG/ai/commit/ebdb018e9ff2c5f874d9d28d715ba14de142466b))
* **unique_toolkit:** Add display of code interpreter files to the co… ([#1665](https://github.com/Unique-AG/ai/issues/1665)) ([4d661da](https://github.com/Unique-AG/ai/commit/4d661dabb0269061b3833c36872ff70e9de49fd0))
* **unique-skill-tool:** add optional thinking level to skills ([#1692](https://github.com/Unique-AG/ai/issues/1692)) ([9aad730](https://github.com/Unique-AG/ai/commit/9aad730ac739bdd6f48a10c2f29fb602a052fab6))
* **web-search:** Expose query elicitation ([#1721](https://github.com/Unique-AG/ai/issues/1721)) ([3307b52](https://github.com/Unique-AG/ai/commit/3307b5245ea5579546e5b6162fa50b8be9ac70b3))


### Bug Fixes

* **toolkit:** add enable_html_with_fence_un_17927 FF to opt in to htmlWithSource for HTML files (UN-17927) ([#1695](https://github.com/Unique-AG/ai/issues/1695)) ([60b129a](https://github.com/Unique-AG/ai/commit/60b129ab1a31466fb17b4db031356f927268640c))
* **toolkit:** Add model config to camelize language model token limits attributes ([#1684](https://github.com/Unique-AG/ai/issues/1684)) ([522f29f](https://github.com/Unique-AG/ai/commit/522f29f9d760818f18d92bd963d534b98b1a5739))
* **unique-skills:** available skill parameter included ([#1691](https://github.com/Unique-AG/ai/issues/1691)) ([b8c35b4](https://github.com/Unique-AG/ai/commit/b8c35b41466ab23165ccde8e1bd6b5dc4a0f1c62))
* **unique-toolkit:** adding skill as capability ([#1705](https://github.com/Unique-AG/ai/issues/1705)) ([3167e86](https://github.com/Unique-AG/ai/commit/3167e86080dc88d71a5f5053305a05f5be7910b0))
* **unique-toolkit:** adding skill as capability ([#1707](https://github.com/Unique-AG/ai/issues/1707)) ([cab4d9e](https://github.com/Unique-AG/ai/commit/cab4d9efe8cf50c1199dee1fe346a0e3b004cbfc))
* **unique-toolkit:** enable chatupload of dotx ([#1709](https://github.com/Unique-AG/ai/issues/1709)) ([525c030](https://github.com/Unique-AG/ai/commit/525c030cbcaded2af463979997a24241672368f2))


### Miscellaneous

* arm release 2026.22.0 ([3fe07bd](https://github.com/Unique-AG/ai/commit/3fe07bdafc85a45f8275a18b72f6ebe766c15464))

## [2026.20.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v2026.18.0...unique-toolkit-v2026.20.0) (2026-05-08)


### Features

* Activate todo tool as experimental ([#1590](https://github.com/Unique-AG/ai/issues/1590)) ([f3541ad](https://github.com/Unique-AG/ai/commit/f3541ad5c6af2a384056e4c34d37e6f5ae56879b))
* **code_interpreter:** Add option to specify files that will be always available for code execution ([#1504](https://github.com/Unique-AG/ai/issues/1504)) ([f6e17fe](https://github.com/Unique-AG/ai/commit/f6e17fea86221097dcb88b9e5eaf03c3fda96ce7))
* **streaming:** add OpenAI streaming event-routing package ([#1395](https://github.com/Unique-AG/ai/issues/1395)) ([4f18e3f](https://github.com/Unique-AG/ai/commit/4f18e3f12770491dc1497980fa7c61fcc6b90f69))
* **toolkit:** add RetrieveSearchScope as experimental tool ([#1472](https://github.com/Unique-AG/ai/issues/1472)) ([d28a671](https://github.com/Unique-AG/ai/commit/d28a671b432bedcda5620bf05d0ef313f3ce8357))
* **toolkit:** harden fence code interpreter prompt for matplotlib vs plotly ([#1561](https://github.com/Unique-AG/ai/issues/1561)) ([aed4ed5](https://github.com/Unique-AG/ai/commit/aed4ed5179668e5cb91121414d2c6a9577b4b2c1))
* **toolkit:** improve rate-limit retry UX in Responses API ([#1545](https://github.com/Unique-AG/ai/issues/1545)) ([ab9ee7d](https://github.com/Unique-AG/ai/commit/ab9ee7df7b7ba44f68a40be39ed21e693c077450))
* **unique_toolkit:** add internal search service components [UN-19039] ([#1393](https://github.com/Unique-AG/ai/issues/1393)) ([15513e5](https://github.com/Unique-AG/ai/commit/15513e5f155865bf71bd9dd6f7b4df397d006e96))
* **unique-skill:** including skill choices to payload ([#1636](https://github.com/Unique-AG/ai/issues/1636)) ([36e8275](https://github.com/Unique-AG/ai/commit/36e82750e89d350e2293b8144035bac903829445))
* **unique-skills:** Skills config update with custom widget ([#1616](https://github.com/Unique-AG/ai/issues/1616)) ([2c8acfe](https://github.com/Unique-AG/ai/commit/2c8acfe666bd47a33df3fed3ef1f51839c2bee02))
* **unique-toolkit:** Adding gpt 5.5 to LLM infos ([#1529](https://github.com/Unique-AG/ai/issues/1529)) ([85d0833](https://github.com/Unique-AG/ai/commit/85d0833a70a959e41fd30a6ae9b7589a1eb06fdc))
* **unique-toolkit:** Adding Vertex Models to LLM Info ([#1586](https://github.com/Unique-AG/ai/issues/1586)) ([0a0ac5a](https://github.com/Unique-AG/ai/commit/0a0ac5a1cc1ef624daa6f4d30fcdbbb6b6e809ca))
* **uploaded_search:** Update logic of Uploaded files ([#1591](https://github.com/Unique-AG/ai/issues/1591)) ([7407c95](https://github.com/Unique-AG/ai/commit/7407c95a7ac9498e268873794309c06d7c47c63b))


### Bug Fixes

* **deps:** security maintenance — bump litellm, authlib, langchain-core, pytest ([#1575](https://github.com/Unique-AG/ai/issues/1575)) ([d9973c7](https://github.com/Unique-AG/ai/commit/d9973c759b75dd63f307ac156ea948ea8b115759))
* **toolkit:** correct "Unkown" typo to "Unknown" in two strings ([#1521](https://github.com/Unique-AG/ai/issues/1521)) ([9a1092b](https://github.com/Unique-AG/ai/commit/9a1092b452cad91b19ab8baf9568b834107bec39))
* **toolkit:** prefer RFC 5987 UTF-8 filename in Content-Disposition header (UN-20243) ([#1610](https://github.com/Unique-AG/ai/issues/1610)) ([34e35f5](https://github.com/Unique-AG/ai/commit/34e35f567724f8284487f95dee96240fc497acc9))
* **toolkit:** raise httpx timeouts for async KB blob uploads ([#1589](https://github.com/Unique-AG/ai/issues/1589)) ([20b95da](https://github.com/Unique-AG/ai/commit/20b95daa6c9a903ff10c1438ad826215e6ac3444))
* **unique_toolkit:** Fix sub agent progress message italic display ([#1650](https://github.com/Unique-AG/ai/issues/1650)) ([ce41a71](https://github.com/Unique-AG/ai/commit/ce41a71c7c2bc464a0245f4bd6b88e80fe17d788))
* **unique_toolkit:** Fix subagents postprocessor resetting reference list ([#1644](https://github.com/Unique-AG/ai/issues/1644)) ([da9b83e](https://github.com/Unique-AG/ai/commit/da9b83e21fc33b64e5e7e9a2b4f284813079c024))
* **unique-orchestrator:** include uploaded files when int. search is … ([#1615](https://github.com/Unique-AG/ai/issues/1615)) ([a9961b3](https://github.com/Unique-AG/ai/commit/a9961b3a909821856dfd4483d402129f7df1f678))


### Miscellaneous

* arm release 2026.20.0 ([#1506](https://github.com/Unique-AG/ai/issues/1506)) ([0820dc9](https://github.com/Unique-AG/ai/commit/0820dc9a1c661470c2ef44ed2eed6830b508ca8d))

## [2026.18.0](https://github.com/Unique-AG/ai/compare/unique-toolkit-v1.82.0...unique-toolkit-v2026.18.0) (2026-04-23)


### Bug Fixes

* **ci:** skip no-manual-release check on release-please PRs ([#1501](https://github.com/Unique-AG/ai/issues/1501)) ([c930672](https://github.com/Unique-AG/ai/commit/c930672e6f7b21317786c68f55eedfa1a446dde9))
* **planning:** Use tool calling for planning in responses api ([#1478](https://github.com/Unique-AG/ai/issues/1478)) ([4c2009e](https://github.com/Unique-AG/ai/commit/4c2009eac4db522965f26ed44f426c81ffeead0e))


### Miscellaneous

* arm release 2026.18.0 ([#1493](https://github.com/Unique-AG/ai/issues/1493)) ([bc435b2](https://github.com/Unique-AG/ai/commit/bc435b2c5838a9e16484fb054beb277b8262c136))

## [1.82.0] - 2026-04-22
### Added
- Add `Tool.tool_system_reminder_for_user_prompt()` hook returning a per-turn `<system-reminder>` string that the orchestrator can inject as its own `{"type": "text"}` part on the latest user message. Override in tools whose state changes between turns (e.g. the Skill tool's list of currently loaded skills). Defaults to `""`.
- Add `tool_system_reminder_for_user_prompt` field to `ToolPrompts`; populated automatically from the new hook in `Tool.prompts()`.

## [1.81.0] - 2026-04-22
### Added
- `AgenticTableService.update_row_verification_status`: optional `locked` argument, forwarded to SDK `bulk_update_status` (public `POST .../rows/bulk-update-status`).
- Re-export `MagicTableActivityResponse`, `MagicTableArtifactType`, and `MagicTableMetadataEntry` from `unique_toolkit.agentic_table`.
- Tests: `tests/test_agentic_table_get_sheet_row_metadata.py` and `tests/test_agentic_table_service_coverage.py` exercise agentic-table sheet row metadata, `set_artifact` extras, `get_sheet_metadata`, `get_num_rows` / `get_sheet` row-count validation, `update_row_verification_status` with and without `locked`, and the row-metadata batch helper (CI diff-cover on changed lines).

### Changed
- Require `unique-sdk>=0.11.12,<0.12` (aligns with public magic-table REST typings and `includeRowMetadata` / `includeSheetMetadata` on sheet GET).
- **Agentic table:** `get_sheet(..., include_row_metadata=True)` passes `includeRowMetadata` on batched `get_sheet_data` and skips per-row `get_cell` when cells already include `rowMetadata`; legacy `get_cell` hydration remains when the gateway omits row metadata on sheet cells.
- **Agentic table:** `ArtifactType` is now an alias of SDK `MagicTableArtifactType`; `ArtifactData.artifact_type` is typed as `MagicTableArtifactType`.
- **Agentic table:** `MagicTableSheet.chat_id` is optional (`str | None`) to match optional `chatId` on sheet payloads.
- **Agentic table:** `set_artifact` accepts optional `mime_type` and `name` (omitted on the wire when `None`, matching SDK `SetArtifact`).

## [1.80.3] - 2026-04-22
### Changed
- Code interpreter default tool description (`DEFAULT_TOOL_DESCRIPTION`) and default system-prompt descriptions (both `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT` and `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE`): explicitly instruct the model to always use code execution for Excel (`.xls`, `.xlsx`) and CSV uploads (UN-19449), pairing with the backend auto-switch to "skip ingestion for Excel" (UN-19448). Short description now also names file uploads, chart/dashboard/visualization intents explicitly and forbids ASCII-art answers for plotting requests.
- Code interpreter default system-prompt descriptions: return calculation, retrieval, and exploratory-analysis answers concisely as inline markdown in chat rather than emitting a separate artifact file, unless the user explicitly asked for a downloadable output (UN-19364).

## [1.80.2] - 2026-04-22
### Fixed
- Code interpreter fence system prompt (`DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE`): tighten HTML/CSS guidance for chat iframe rendering (UN-19711) — forbid viewport/percentage heights on `html`/`body`, require bounded measurable heights for chart/dashboard containers, discourage top-level `position: fixed`/`absolute` that break auto-height measurement, and require Plotly `write_html`/`to_html` to use `include_plotlyjs="cdn"` plus `default_height` so outputs stay uploadable and measurable in chat.

## [1.80.1] - 2026-04-22
- Fix is_ingested logic on `Content`. Specifically, when ingestion mode is `SKIP_EXCEL_INGESTION`, only returns `False` is mime type is excel or csv

## [1.80.0] - 2026-04-21
### Added
- Add experimental `unique_toolkit.experimental.content_tree` subpackage exposing `ContentTree` — a cached view of the KB content visible to the acting user — split into `schemas`, `functions`, and `service` modules. The API is experimental and may change between minor releases.
- Add `ContentTree.render_visible_tree_async` for directory-style rendering, `list_visible_files_async` and `filter_visible_files_async` for programmatic access, and `search_visible_files_fuzzy_async` for fuzzy search over file names and/or full paths using stdlib `difflib` (case-insensitive by default, tunable via `match_on`, `case_sensitive`, `min_score`, `limit`; returns ranked `FuzzyMatch` records). All four methods share the same cached snapshot so repeated queries hit the backend once.

## [1.79.0] - 2026-04-21
- Add experimental `unique_toolkit.experimental.content_folder` subpackage exposing `ContentFolder` — the knowledge-base folder (content scope) management service — split into `schemas`, `functions`, and `service` modules. Covers `create` / `read` / `delete` folder lifecycle and `create_access` / `delete_access` for READ/WRITE ACL management, with typed overloads for the two folder-creation shapes (`paths=` accepting `str` or `list[str]`, and `parent_scope_id=` + `relative_path_segments=`) and sync/async variants throughout. Import with `from unique_toolkit.experimental.content_folder import ContentFolder`. The class is **not** registered with `UniqueServiceFactory`; it lives under `experimental` while the API stabilises.
- Add `create_with_access` / `create_with_access_async` convenience methods on `ContentFolder` that create a folder chain and grant extra ACL entries on the leaf scope in one call, falling back to a minimal `FolderDetail` with the creator's READ+WRITE grants when no extra accesses are requested.

## [1.78.1] - 2026-04-21

### Added
- Add `UniqueSettings.with_chat(chat_context)` immutable copy method for composing chat context into settings without mutating the original instance
- Add `enable_mcp_metadata_fallback_un_19145` feature flag for gating backward-compatible flat camelCase `_meta` key parsing in MCP injectors
## [1.78.0] - 2026-04-21
### Added
- Add experimental `unique_toolkit.experimental.identity` with `Identity` service (Linux-inspired wrapper over `unique_sdk.User` and `unique_sdk.Group`) exposing `list_users` / `get_user` / `groups_of` / `is_member` / `create_group` / `rename_group` / `delete_group` / `add_members` / `remove_members` / `update_user_configuration` / `update_group_configuration`, with matching async variants
- Export `Identity` from `unique_toolkit.experimental`; expose typed schemas (`UserInfo`, `GroupInfo`, `UserGroupMembership`, `GroupMembership`, `GroupDeleted`, `UserWithConfiguration`) and low-level function wrappers in `unique_toolkit.experimental.identity.functions`
- Add `Identity.from_settings()` auto-loading constructor (matches `KnowledgeBaseService`) and enforce `@overload` contract that `get_user` / `groups_of` accept exactly one of `user_id` / `email` / `user_name`

## [1.77.3] - 2026-04-21
### Added
- Add experimental `unique_toolkit.experimental.scheduled_task` with `ScheduledTasks`, `Cron`, and low-level `create_scheduled_task` / `update_scheduled_task` / … function wrappers over `unique_sdk.ScheduledTask`
### Changed
- **Experimental:** `ScheduledTasks` uses `get` / `get_async` and `update` / `update_async` (replacing `retrieve` / `modify`), and a keyword-only `__init__(**, user_id=..., company_id=...)` constructor

## [1.77.2] - 2026-04-21
- Stop uploading orphan `code.txt` / `code_N.txt` artifacts when code interpreter runs without producing container files (UN-19770); inline assistant text is unchanged, real file outputs (charts, CSVs, etc.) are unchanged

## [1.77.1] - 2026-04-20
- Add `selected_content_ids` filtering to history construction and `OpenFileToolRuntime` so only user-selected uploaded images and files are attached when the `enable_selected_uploaded_files_un_18215` feature flag is active
- Add `get_selected_uploaded_content_ids` utility in `history_manager/utils.py`
- Thread `selected_content_ids` through `LoopTokenReducer`, `get_full_history_with_contents*`, and `_append_element_to_builder_async`
- Store `company_id` as instance attribute on `ShowExecutedCodePostprocessor`

## [1.77.0] - 2026-04-20
- Add experimental `TodoWriteTool` for agent-side task tracking with persistent short-term memory, configurable Jinja prompts (RJSF-tagged for admin UI), sequential-first execution mode with optional parallel, `active_form` for live status display, verification nudge, and Steps panel logging with status icons

## [1.76.0] - 2026-04-20
- Enable `basedpyright` type-checking at `recommended` mode with zero-error CI enforcement
- Fix type annotations across toolkit (type arguments, null guards, SDK parameter types)
- Widen `chat_id` from `str` to `str | None` in content search functions to match actual SDK usage

## [1.75.1] - 2026-04-17
- Fix responses api returning multiple json objects

## [1.75.0] - 2026-04-16
- Add `ContentChunk.to_reference()` method to convert a chunk into a `ContentReference` with page-number info, matching the backend streaming-path format for use with `modify_assistant_message`
- Harden `_generate_pages_postfix` to accept `None` page values (`start_page`/`end_page` are optional on `ContentChunk`), preventing `TypeError` on real API chunks
- Fix page-postfix dedup check to handle non-contiguous page sets after `merge_content_chunks`

## [1.74.2] - 2026-04-16
- Adding model `litellm:anthropic-claude-opus-4-7` to `language_model/info.py`

## [1.74.1] - 2026-04-16
- Use non-strict structured output for planning in responses api

## [1.74.0] - 2026-04-16
- Add configuration flag to disable display of executed code

## [1.73.0] - 2026-04-15
- Add support for the Planning Middleware when using responses api

## [1.72.0] - 2026-04-15
- Add async file tree resolution to `KnowledgeBaseService`: `resolve_visible_file_paths_async`, `display_path_tree`, `extract_scope_ids`, `get_content_infos_async`, `get_folder_info_async`
- Add concurrent scope ID translation via `_translate_scope_ids_async` with configurable `max_concurrent_requests`
- Remove sync `resolve_visible_file_tree` and `_resolve_visible_file_tree` methods (⚠️ breaking)

## [1.71.3] - 2026-04-15
- Fix `ChatEvent.filter()`: empty `assistant_ids` / `references_in_code` mean “do not filter by this criterion” 
- Move `find_env_file` / `EnvFileNotFoundError` to `unique_toolkit.app.find_env_file`; `find_env_file` is keyword-only (`filename=`)
- Freeze parts of the unique toolkit settings via feature flag `FEATURE_FLAG_UN_18894_FREEZE_UNIQUE_SETTING`

## [1.71.2] - 2026-04-15
- Chore: standardize pytest configuration across workspace packages

## [1.71.1] - 2026-04-14
- Chore: add `importlib` import mode to pytest config to prevent namespace collisions
- Chore: update `exclude-newer-package` timestamps and lockfile refresh

## [1.71.0] - 2026-04-14
- Add `is_ingested` helper method on `Content`

## [1.70.8] - 2026-04-13
### Fixed
- Code interpreter generated-files postprocessor (`generated_files.py`): coerce container-file uploads to KB-safe MIME types (e.g. `.py` as `text/plain`) so Unique GraphQL no longer rejects uploads with `Invalid file type` (UN-19267)
### Changed
- KB-safe MIME check uses `FileMimeType(mime)` / `ImageMimeType(mime)` (same catalog as `_common.utils.files`; path-based `is_valid_mime` is not used here because we already have a guessed MIME string)

## [1.70.7] - 2026-04-12
- Revert fallback `📎 [filename](unique://content/...)` links from PR #1418 — when the LLM omits a sandbox reference the file is silently skipped again (warn-only) instead of appending noisy download links to the message
- Revert `_warn_unmatched_code_blocks` return-value change; the function is fire-and-forget again
- Revert `has_superscript` guard on `ContentReference` creation; references are added whenever a file link is replaced

## [1.70.6] - 2026-04-10
- Code interpreter postprocessor (`generated_files.py`): dangling `sandbox:/mnt/data/...` markdown links are replaced with a per-file notice naming the file and suggesting regeneration, instead of the generic download-failure message
- Orphan code-execution runs (no container file output, fence feature flag `enable_code_execution_fence_un_17972`): uploaded `.txt` artifacts are attached as `ContentReference` entries in `message.references` instead of appending `fileWithSource` fences to `message.text`; remove unused `_build_orphan_fences` and `_get_next_fence_id`
- Code interpreter orphan `.txt` uploads (`_upload_orphan_code_as_txt`): file body is always the executed **source code**, not stdout from `code_interpreter_call.outputs`
- Remove dead `_collect_stdout` helper (no remaining production callers)

## [1.70.5] - 2026-04-10
- Code interpreter postprocessing: when the model generates a file but omits `sandbox:/mnt/data/...` in the assistant message, append a fallback line `📎 [filename](unique://content/<content_id>)` instead of silently dropping the file (image, HTML, and document paths)
- `_warn_unmatched_code_blocks` now returns `{filename: content_id}` for files with no code-block match; `apply_postprocessing_to_response` logs them when the code-execution fence feature flag is on
- Fix: prevent orphaned `ContentReference` when fallback document links have no matching `<sup>` tag

## [1.70.4] - 2026-04-10
- Fix: wrap code-interpreter `_upload_files_to_container` download and `containers.files.create` with tenacity exponential backoff (same pattern as generated-files postprocessor) so transient network or throttling does not leave the container without chat-uploaded files; log retries at WARNING and success at INFO

## [1.70.3] - 2026-04-10
- Add optional `default_string_empty_value` to `ui_schema_for_model` so bare `str` fields (and `str` items, dict values, union branches, nested models) can get `ui:emptyValue` without `Annotated[..., RJSFMetaTag]`
- Fix `RJSFMetaTag.StringWidget.textarea`: emit `ui:emptyValue` under the correct key (was `ui:emtpyValue`)

## [1.70.2] - 2026-04-10
- Fix (UN-17927): add `powerpoint` type mapping for `.pptx` / `.ppt` in `_file_frontend_type`; previously these emitted `type="document"` in `fileWithSource` fences instead of `type="powerpoint"`

## [1.70.1] - 2026-04-09
- Add three-state `supported_reasoning_efforts` per model: `None` (unknown — pass-through), `[]` (no reasoning), `[...]` (validated list incl. `xhigh`)
- Add `resolve_temp_and_reasoning` instance method centralising validation, defaults, and clamping for both API paths
- Add custom `ReasoningEffort` Literal type and `to_reasoning_effort` / `reasoning_effort_to_openai` helpers (OpenAI SDK type is outdated)
- Temperature fallback changed from `[0, 2]` to `[0, inf)` for models without declared bounds
- Fix: apply `reasoning_effort` validation, defaults, and temperature clamping in Chat Completions path (previously only Responses API)
- Fix: preserve extra `Reasoning` fields when updating effort; strip `effort` key when dropped

## [1.70.0] - 2026-04-09
- Widen `openai` dependency upper bound from `<2` to `<3` to allow openai SDK v2.x (required for litellm security fix)

## [1.69.8] - 2026-04-09
- Remove `ABC` / `@abstractmethod` from `LanguageModelMessage` so the base model can be instantiated again
- Add `LanguageModelMessageTypes` and `_language_model_message_to_subtype()` to map a plain message to the concrete type for its role
- Update `LanguageModelMessages.to_openai()` to coerce base `LanguageModelMessage` instances via that helper before calling `to_openai` (tool role raises unless `LanguageModelToolMessage` is used)

## [1.69.7] - 2026-04-09
- changing FF from enable_selected_uploaded_files_un_18470 to enable_selected_uploaded_files_un_18215

## [1.69.6] - 2026-04-09
- Update sub agent config

## [1.69.5] - 2026-04-09
- Add `ToolCall` class and `tool_calls`, `tool_call_id` fields to `ChatMessage` for tool call persistence
- Add `TOOL` role to `ChatMessageRole` enum
- Add `check_tool_call_ids_for_tool_role` validator to ensure `tool_call_id` is required when role is `tool`

## [1.69.4] - 2026-04-08
- Make `LanguageModelMessage` an abstract base class with `@abstractmethod` for `to_openai()` to prevent direct instantiation
- Move `LanguageModelMessageRole` enum to `language_model.schemas` (includes `TOOL` role, separate from `ChatMessageRole`)
- Simplify `ChatMessage`: remove unused `ToolCall` class and `tool_calls` field, make `id` required, remove `TOOL` role from `ChatMessageRole`
- Deprecate `map_to_chat_messages()` in favor of `ChatMessage.model_validate()`
- Add `to_openai()` method to `LanguageModelMessages` container for batch conversion
- Add `@override` decorators to concrete `to_openai` implementations
- Raise `ValueError` for unknown message roles instead of falling back to base class

## [1.69.3] - 2026-04-08
- Add number zero to allowed tool name pattern

## [1.69.2] - 2026-04-08
- Code interpreter (UN-17972 / UN-17927): remove dead `htmlWithSource` fence generation and regex handling; HTML stays on the unconditional `HtmlRendering` markdown path from #1361 (all prior `HtmlRendering` edge-case fixes remain on `main`)

## [1.69.1] - 2026-04-08
- Add async variants of history construction functions and use them in `get_history_from_db` (`get_full_history_async`, `get_message_tools_async`, `search_contents_async`, `download_content_to_bytes_async`) to avoid blocking the event loop
- Replace sync `modify_assistant_message` with async in Qwen runner
- Replace sync `MCP.call_tool` with `MCP.call_tool_async` in MCP wrapper

## [1.69.0] - 2026-04-07
- Add optional `[monitoring]` extra with Prometheus support: `MetricNamespace`, `track()`, `MetricsMiddleware`, `get_metrics()`

## [1.68.13] - 2026-04-06
- Add concurrency diagnostic logging to code interpreter postprocessor: chunk gap detection, `tracker.update()` blocking measurement, lock contention and publish timing in `_FileProgressTracker`, `modify_assistant_message_async` latency warnings, and SDK upload duration warnings

## [1.68.12] - 2026-04-05
- Disable OpenAI SDK built-in retries (`max_retries=0`) for container file downloads to eliminate silent double-retry compounding — only the manual retry loop with full logging now retries
- Add configurable `download_read_timeout` (default 120s) for container file downloads, down from the SDK default of 600s, to fail faster on stalled connections
- Add background elapsed-time ticker that publishes progress updates even when the OpenAI API is slow to return the first byte
- Add comprehensive timing instrumentation to all critical-path functions: `run()` phase breakdown (load_stm, download_upload, save_stm, orphan), per-file pipeline (download/upload split), first-byte latency, stream transfer time, and `apply_postprocessing` duration
- Log swallowed exceptions in `PersistentShortMemoryManager` — failed short-term memory lookups now log the exception type and message instead of being silently discarded

## [1.68.11] - 2026-04-05
- Add real-time file download/upload progress reporting to code interpreter postprocessor — users see inline progress (percentage or elapsed time), retry indicators, and a summary block while files are being prepared
- Switch container file downloads from buffered to streaming (`with_streaming_response`) to enable chunk-level progress tracking and percentage display when `content-length` is available
- Add `_FileProgressTracker` class with asyncio lock, throttled message updates, inline sandbox-link replacement, and an appended summary block
- Replace tenacity-based download retry with manual retry loop to support per-attempt progress and retry-count reporting to the tracker
- Add `progress_update_interval` and `download_chunk_size` config fields to `DisplayCodeInterpreterFilesPostProcessorConfig`

## [1.68.10] - 2026-04-05
- Add detailed structured logging throughout the code interpreter citation pipeline (`run()`, download/upload, `apply_postprocessing_to_response()`) for production transparency: file counts, per-file outcomes, replacement summaries, and dangling-link detection
- Add `_ChatLoggerAdapter` so all instance-method log messages are prefixed with `[chat_id=…]` for per-conversation traceability
- Improve user-facing error message when file generation permanently fails after retries — now reads "File could not be generated. Please try again." instead of generic "File download failed"

## [1.68.9] - 2026-04-04
- Fix intermittent sandbox URL replacement failures in code interpreter postprocessor caused by transient short-term memory errors crashing `run()` and preventing `apply_postprocessing_to_response()` from executing
- Add retry with exponential backoff to file upload calls (download already had retry)
- Extract `_build_retry()` helper to share retry policy across all I/O operations
- Fix `_replace_container_file_citation` missing `!?` prefix — LLM using `![label](sandbox:...)` syntax for non-image files caused false "download failed" error despite successful upload
- Wrap orphan code block upload in try/except to prevent failures from blocking file replacement

## [1.68.8] - 2026-04-04
- Always render HTML code interpreter files with `HtmlRendering` block, independent of feature flags (`enable_html_rendering_un_15131` and `enable_code_execution_fence_un_17972`)
- Exclude HTML files from fence injection (`imgWithSource`/`fileWithSource`) pipeline to avoid spurious warnings

## [1.68.7] - 2026-04-02
- Chore: migrate to uv workspace; switch local dependency sources from path-based to workspace references
- Update `langchain` optional extra to `>=1.0.0,<2` (was `>=0.3.27,<0.4`) and `langchain-core` to `>=1.0.0,<2`

## [1.68.6] - 2026-04-02
- Adding `uploaded_files` and `selected_uploaded_files` to additional parameters in payload
- Feature flag `FEATURE_FLAG_SELECTED_UPLOADED_FILES_UN_18470` added

## [1.68.5] - 2026-04-01
- Code interpreter (UN-17972): restore `htmlWithSource` fences for HTML when code-execution fence FF is on (legacy `HtmlRendering` path only when fence FF is off and HTML rendering FF is on)
- Extend fence regexes and `_get_next_fence_id` for `htmlWithSource`; include HTML in unmatched-code-block warnings when fences are used

## [1.68.4] - 2026-04-01
- Removing feature flag for tool call persistence (`FEATURE_FLAG_ENABLE_TOOL_CALL_PERSISTENCE_UN_15977`)

## [1.68.3] - 2026-04-01
- `DDMetadata`: add `rerun` (optional bool, default false), aligned with `MagicTableMetadata` in node-chat; accepts legacy `Rerun` key via `validation_alias`

## [1.68.2] - 2026-04-01
- Chore: uv `exclude-newer` (2 weeks) and lockfile refresh

## [1.68.1] - 2026-04-01
- Add retry on error when downloading code execution generated files

## [1.68.0] - 2026-04-01
- Adding experimental open pdf tool

## [1.67.3] - 2026-04-01
- Remove adding of extra references when Code Execution Fence FF is on

## [1.67.2] - 2026-03-31
- `forced_tools` and `tool_input_json_schema` were changed from their default values `None` to [] and "" respectively, to enable proper rendering in Space 2.0. Backwards compatibility is ensured.

## [1.67.1] - 2026-03-31
- Appending `chat_id`, `assistant_id`, and `display_name` to debug info for sub agent tool calls

## [1.67.0] - 2026-03-31
- Add `AUTO_CONTAINER_ONLY` model capability for models that require `container: {"type": "auto"}` instead of explicit container IDs (GPT-5.4 Pro)
- Add `force_auto_container` parameter to `OpenAICodeInterpreterTool.build_tool` and `OpenAIBuiltInToolManager.build_manager`/`_build_tool`
- Fix auto-container path dropping `is_exclusive` flag — now correctly forwarded to the constructor

## [1.66.1] - 2026-03-31
- Add Feature Flag `enable_web_search_argument_screening_un_18741`

## [1.66.0] - 2026-03-30
- Add `applied_ingestion_config` to `Content` schema

## [1.65.2] - 2026-03-30
- Remove experimental open pdf tool

## [1.65.1] - 2026-03-30
- Code interpreter (UN-17972): `get_tool_prompts()` now always uses the stored `tool_description_for_system_prompt` (no feature-flag substitution); UI and backend stay aligned when the config default is the fence prompt.
- Code interpreter (UN-18561): extend `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE` — sandbox has no internet; do not use `requests` / `httpx` / `urllib` for web fetches; use the web search tool first, then code interpreter.
- Code interpreter: RJSF textarea `rows` for `tool_description_for_system_prompt` is derived from `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE` so the widget height matches the default body (fixes undersized editor).

## [1.65.0] - 2026-03-29
- Adding experimental open pdf tool

## [1.64.7] - 2026-03-27
- Code interpreter (UN-17972): when the sandbox HTML link is the only content on its line (including indented list continuations), replace the full line so the `HtmlRendering` opening fence starts at column 0; match is anchored to line start so mid-line links still use the separate mid-line path.
- Code interpreter (UN-17972): strip runs of whitespace-only lines immediately preceding that link line so blank indented lines do not remain above the `HtmlRendering` block.
- Code interpreter (UN-17972): when the link is mid-line and the response continues immediately after the closing parenthesis with no newline, append a newline after the closing fence so following text does not adjoin the fence.

## [1.64.6] - 2026-03-27
- Code interpreter (UN-17972): fix `HtmlRendering` block format for fenced code-interpreter HTML — remove an extra blank line before the `unique://content/...` URL (template had `\n\n\n`, parser expected a single blank line; broke rendering when images/PDFs were in the same message).
- Code interpreter (UN-17972): when the model places the sandbox link mid-line (e.g. numbered list item), insert a leading newline before the `HtmlRendering` fence so it starts on its own line (same requirement as `imgWithSource` / `fileWithSource` standalone fences).

## [1.64.5] - 2026-03-27
- RJSF: Add `CustomWidgetName` values `folderScopePicker`, `selectionPolicy`, `toolIconSelect`, and `toggleSwitch` (aligned with TypeScript custom widgets).
- RJSF: `RJSFMetaTag.custom()` accepts `name: CustomWidgetName | str` so callers can pass string widget identifiers (e.g. custom icons) in addition to enum members.

## [1.64.4] - 2026-03-26
- Code interpreter (UN-17972): when fence FF is on, HTML artifacts use `HtmlRendering` blocks with `800px` / `600px` dimensions and `unique://content/...` (revert from `htmlWithSource` for product UX). Remove `htmlWithSource` from fence building and normalization regexes; skip HTML in unmatched-code-block warnings; update tests.

## [1.64.3] - 2026-03-26
- Config checker: CLI and validator improvements

## [1.64.2] - 2026-03-26
- Add `UniqueSettings.with_auth` to return a new settings instance with a given auth context while preserving app, api, chat, filter options, and env file reference (UN-18484)
- Add tests for `UniqueSettings`

## [1.64.1] - 2026-03-26
- Add `enable_tool_call_persistence_un_15977` feature flag; when disabled (default), `get_full_history_with_contents` is used instead of `get_full_history_with_contents_and_tool_calls` and `enable_tool_call_persistence` is threaded through `HistoryManagerConfig` and `LoopTokenReducer` (UN-15977)

## [1.64.0] - 2026-03-25
- Code interpreter (UN-17972): orphan code runs — synthesise a `.txt` artifact and `fileWithSource` fence when code produces no container files, gated on `enable_code_execution_fence_un_17972` (replaces legacy `<details>` for that case)
- Code interpreter (UN-17972): `OpenAICodeInterpreterTool.get_required_include_params()` returns `["code_interpreter_call.outputs"]` when the fence FF is on; add `OpenAIBuiltInTool.get_required_include_params()`, `OpenAIBuiltInToolManager.get_required_include_params()`, and `ResponsesApiToolManager.get_required_include_params()`; add `_collect_stdout` for `ResponseCodeInterpreterToolCall.outputs` (end-to-end `include` requires orchestrator PR)
- Code interpreter (UN-17972): when fence FF is on, `ShowExecutedCodePostprocessor` is a no-op; remove `strip_executed_code_blocks` and its use in `DisplayCodeInterpreterFilesPostProcessor`; add optional `company_id` on `ShowExecutedCodePostprocessor` (orchestrator should pass company id alongside generated-files postprocessor)
- Add unit test for `message.text is None` handling in `DisplayCodeInterpreterFilesPostProcessor.apply_postprocessing_to_response`

## [1.63.2] - 2026-03-25
- Code interpreter (UN-17972): emit `htmlWithSource` fences for `.html` artifacts when `enable_code_execution_fence_un_17972` is on; HTML uses the same sandbox-link → fence injection path as other files. Legacy `HtmlRendering` block is used only when the fence FF is off and `enable_html_rendering_un_15131` is on.
- Fence-mode system prompt (`DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE`): require HTML only as saved files under `/mnt/data/`, not inline in the assistant text; add UI-oriented best practices (HTML5 shell, self-contained CSS/JS, fluid layout, contrast, semantic elements, no parent-frame access).
- `get_tool_prompts()`: treat stored `tool_description_for_system_prompt` as the unmodified default when it equals either `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT` or `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE`, so spaces created across toolkit versions still receive the fence prompt when the FF is on.

## [1.63.1] - 2026-03-25
- Broaden internal API URL matching to include hostnames that contain `.svc.` or end with `.svc`

## [1.63.0] - 2026-03-24
- Globally unique source numbering across chat turns (UN-15977): source numbers now continue from the highest index persisted in the database, ensuring `[sourceN]` citations remain unique and stable across the entire conversation
- Add `get_content_chunks_for_backend()` to `HistoryManager`: builds a positional content-chunk list where `result[N]` contains the chunk for `[sourceN]`, including prior-turn sources reconstructed from the database
- Remove `percent_for_tool_call_history` from `HistoryManagerConfig` and `_limit_tool_call_tokens` from `LoopTokenReducer`; history truncation now relies solely on `percent_of_max_tokens_for_history` with whole-turn dropping
- Add `compute_max_source_number_from_tool_calls` and `build_source_map_from_tool_calls` utilities
- `get_full_history_with_contents_and_tool_calls` now returns `(messages, max_source_number, source_map)` tuple

## [1.62.4] - 2026-03-24
- Fix tool-history source serialization to preserve readable Unicode in LLM-facing JSON payloads
- Fix reduced tool responses to keep readable Unicode for standard source reduction and `TableSearch`

## [1.62.3] - 2026-03-24
- Add `content_id` to search result source dicts in tool call responses (`transform_chunks_to_string` and `_create_reduced_standard_sources_message`) so the LLM can associate each source with its content object

## [1.62.2] - 2026-03-24
- Code interpreter (UN-18375): harden `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT` and `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE` — require `plt.savefig` + `plt.close` for plots, forbid `sandbox:/mnt/data/` links unless the file was created by executed code in the same response, and use `<filename>` (not a literal `filename.png`) in savefig examples so multiple plots do not overwrite the same path

## [1.62.1] - 2026-03-23
- Base `Tool.__init__` accepts config only; optional overload for backward compatibility
- Tools not tied to chat can use `Tool(config)`; legacy tools use `Tool(config, event, tool_progress_reporter)`
- `MCPToolWrapper`, `SubAgentTool`, `DeepResearchTool`, `PMPositionsTool` create their own services when needed

## [1.62.0] - 2026-03-23
- Add `tool_manager` parameter to `DebugInfoManager.extract_builtin_tool_debug_info` and `_extract_tool_calls_from_stream_response`; each code interpreter call entry now includes `is_exclusive` and `is_forced` flags derived from the tool manager
## [1.61.0] - 2026-03-23
- Add option to include Code Execution in tool analytics (Debug Info)

## [1.60.0] - 2026-03-20
- Add `MessageTool` persistence and history reconstruction (UN-15977): after each agentic loop, tool calls and their responses are persisted to the database via `unique_sdk.MessageTool`. On subsequent turns, the full tool-call history is batch-loaded and interleaved into the LLM message history (parallel calls grouped into a single assistant message per round). New `ChatService` methods: `create_message_tools`, `create_message_tools_async`, `get_message_tools`, `get_message_tools_async`. New schema types: `ChatMessageTool`, `ChatMessageToolResponse`. New `HistoryManager` methods: `extract_message_tools`, `compact_message_tools`. Requires `unique-sdk>=0.10.85`.

## [1.59.1] - 2026-03-19
- Add `UniqueServiceFactory` for registry-based service creation via `UniqueContext` (UN-18236)
- Add `UniqueContext` with `from_chat_event` / `from_event` / `from_settings` factory methods
- Add `AuthContext`, `AuthContextProtocol`, `ChatContext`, `ChatContextProtocol` to `unique_settings`
- Add `ChatService.from_context` and `KnowledgeBaseService.from_context` constructors; deprecate old event-based constructors
- Deprecate `UniqueSettings.auth` property in favour of `UniqueSettings.authcontext`

## [1.59.0] - 2026-03-19
- Introduce `AuthContextProtocol` and `AuthContext` (Pydantic `BaseModel`) for unified auth typing across MCP services and apps (UN-18234)
- Add `ChatContextProtocol` and `ChatContext` (Pydantic `BaseModel`) for chat context (UN-18234)
- Add `UniqueEnvironment` class grouping env-only settings (`app` + `api`) (UN-18234)
- Add `UniqueContext` class grouping request/env context (`auth` + `chat`) (UN-18234)
- Enhance `UniqueAuth` with `get_confidential_company_id()`, `get_confidential_user_id()`, and `to_auth_context()` methods (UN-18234)
- Add `authcontext: AuthContextProtocol` property to `UniqueSettings`; deprecate `auth` (still returns `UniqueAuth`) (UN-18234)

## [1.58.1] - 2026-03-18
- Code interpreter fence injection (UN-17972): extend `_build_code_blocks` matching so generated images reliably map to their producing code block — secondary match on quoted filename or stem, plus last-resort assignment to the last code block when paths are fully dynamic (e.g. `f"/mnt/data/chart_{type}_{i}.png"`). Fixes bare `![image](unique://content/...)` instead of `imgWithSource` fences.
- Secondary matching now uses last-writer-wins across code blocks (aligned with primary); only Step 1a primary matches are frozen — earlier secondary logic incorrectly used first-writer-wins.

## [1.58] - 2026-03-18
- Re-apply 1.55.0 (ChatMessage/LanguageModelStreamResponseMessage breaking changes) and 1.56.0 (execution time tracking)

## [1.57] - 2026-03-18
- Revert 1.55.0 (ChatMessage/LanguageModelStreamResponseMessage breaking changes) and 1.56.0 (execution time tracking) — safe baseline for release/2026.12 deployments

## [1.56.0] - 2026-03-17
- Add execution time tracking to `EvaluationManager`, `PostprocessorManager`, and `ToolManager` with `get_execution_times()` accessors
- Add `get_debug_info()` / `get_debug_info_async()` to `ChatService` for retrieving debug info from the current user message

## [1.55.1] - 2026-03-17
- Add `AZURE_GPT_54_2026_0305` (`gpt-5.4-2026-03-05`): 922k input / 128k output, Chat Completions + Responses API, function calling, parallel function calling, reasoning, streaming, structured output, vision; temperature 0.0–1.0, default `reasoning_effort: "none"`
- Add `AZURE_GPT_54_PRO_2026_0305` (`gpt-5.4-pro-2026-03-05`): 922k input / 128k output, Responses API only (no Chat Completions), function calling, parallel function calling, reasoning, streaming, structured output, vision; temperature fixed at 1.0, default `reasoning_effort: "medium"`
- Add `LITELLM_OPENAI_GPT_54` (`litellm:openai-gpt-5-4`): same capabilities as `AZURE_GPT_54_2026_0305`
- Add `LITELLM_OPENAI_GPT_54_THINKING` (`litellm:openai-gpt-5-4-thinking`): Chat Completions + Responses API, temperature fixed at 1.0, default `reasoning_effort: "medium"`
- Fix `AZURE_GPT_51_2025_1113`: correct temperature bounds from 1.0–1.0 to 0.0–1.0 and `reasoning_effort` from `None` to `"none"`
- Fix `AZURE_GPT_52_2025_1211` and `LITELLM_OPENAI_GPT_52`: correct `token_limit_input` from 400k to 272k, temperature bounds from 1.0–1.0 to 0.0–1.0, and `reasoning_effort` from `None` to `"none"`
- Fix `LITELLM_OPENAI_GPT_52_THINKING`: correct `token_limit_input` from 400k to 272k

## [1.55.0] - 2026-03-16
- Align `ChatMessage` to `PublicMessageDto`: rename `original_content` → `original_text` (⚠️ breaking), add `started_streaming_at`, `stopped_streaming_at`, `assessment`, `previous_message_id` fields, change `references` default from `None` to `[]`, add `text` property as getter/setter alias for `content` (UN-18040)
- Remove `LanguageModelStreamResponseMessage` class — replaced with backward-compatible alias `= ChatMessage`; `id` and `content` are now `str | None` instead of required `str` (UN-18040)
- Consolidate `LanguageModelMessageRole` as a re-export of `ChatMessageRole` (same values, no runtime change) (UN-18040)
- Add `LanguageModelTokenUsage` model and `usage: LanguageModelTokenUsage | None` field to `LanguageModelStreamResponse`, matching `PublicStreamResultDto` (UN-18040)

## [1.54.1] - 2026-03-16
- Add reusable `NoneToDefault` `BeforeValidator` that replaces incoming `None` values with the field's declared default via `PydanticUseDefault`, enabling backward-compatible migration from nullable fields to non-nullable fields with defaults
- Apply `NoneToDefault` validator to `DocxGeneratorConfig.template_content_id`

## [1.54.0] - 2026-03-16
- Code interpreter (UN-17972 review fix): `get_tool_prompts()` now respects operator-customised `tool_description_for_system_prompt` when the fence FF is on. Previously the fence-aware prompt was applied unconditionally when the FF was enabled, silently ignoring any custom prompt. Now `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE` is only substituted when the operator is still using the unmodified default; a customised prompt is always used regardless of the FF.

## [1.53.4] - 2026-03-13
- Code interpreter (UN-17972 review fixes): `_warn_missing_content_ids` downgraded from WARNING to INFO. Dangling `sandbox:/mnt/data/` links are now replaced with the configured error message in addition to logging a warning. Fence prompt updated (example blank lines, component description, "files" not "images"). Consecutive fences normalised to exactly one newline between them (same-line, list-item, and blank-line cases).

## [1.53.3] - 2026-03-12
- Code interpreter (UN-17972 follow-up): prompt update — `DEFAULT_TOOL_DESCRIPTION_FOR_SYSTEM_PROMPT_FENCE` variant removes the "Descriptive Title" instruction; selected automatically in `get_tool_prompts()` when `FEATURE_FLAG_ENABLE_CODE_EXECUTION_FENCE_UN_17972` is on; legacy prompt (with title) used when flag is off, preserving exact pre-fence behaviour. `company_id` stored on `OpenAICodeInterpreterTool` to enable per-company FF evaluation at prompt-render time.
- Code interpreter: link/file validation — upgraded stage-1 replacement helpers (`_replace_container_*_citation`) from INFO to WARNING when no sandbox link is found for an uploaded file; added WARNING in `_inject_code_execution_fences` when a fence is discarded (no inline ref match); added `_warn_missing_content_ids` end-of-pipeline check that warns for any `content_id` absent from the final message text.
- Code interpreter: fence rendering fix — added `_ensure_fences_are_standalone` (strips markdown list-item prefix before a fence) and `_CONSECUTIVE_FENCES_RE` separator pass (ensures `\n\n` between two fences that land on the same line), so `imgWithSource`/`fileWithSource` blocks are always standalone blocks parseable by the frontend. FF=on prompt updated to instruct the LLM to place a blank line before and after every file reference link.
- Code interpreter: logging coverage — added `_warn_dangling_sandbox_links` (warns when a `sandbox:/mnt/data/` link survives into the final text, indicating a hallucinated or unmatched file) and `_warn_unmatched_code_blocks` (warns when an uploaded file could not be matched to any code block and will fall back to a plain download link without the artifact UI).

## [1.53.2] - 2026-03-11
- Code interpreter: replace all inline file refs in `message.text` with structured fences — `imgWithSource` for images (PNG etc.) and `fileWithSource` for documents (CSV, Excel, PDF, Word, HTML, Markdown). Each fence carries `id` (message-scoped counter), `contentId`, `title` (derived from filename), `type` (for fileWithSource), and the generating `code`. `<details>` blocks and trailing `</br>` from `ShowExecutedCodePostprocessor` are stripped when at least one fence is injected. Feature-flagged via `FEATURE_FLAG_ENABLE_CODE_EXECUTION_FENCE_UN_17972` (default off, safe to merge). `debugInfo.code_blocks` and the `code_blocks` field on `LanguageModelStreamResponseMessage` are removed (superseded by the fences). (UN-17972)
## [1.53.1] - 2026-03-11
- Fix RJSF `ui_schema_for_model` and `_unwrap_optional` to handle Python 3.10+ pipe union syntax (`A | B` / `types.UnionType`) in addition to `typing.Union`, so discriminated unions produce correct `anyOf` branches with per-branch metadata

## [1.53.0] - 2026-03-10
- Responses API: rate-limit retry via **tenacity** (new dependency). Default 1 retry with ~30s backoff for `too_many_requests`; config via `RATE_LIMIT_RETRY_*` env vars. When new answers UI feature flag (`enable_new_answers_ui_un_14411`) is active, a step is written to the message log during each retry wait so the user is informed.

## [1.52.1] - 2026-03-10
- Responses API: rate-limit retry via **tenacity** (new dependency). Exponential backoff (30s→60s→120s) for `too_many_requests`; config via `RATE_LIMIT_RETRY_*` env vars. When new answers UI feature flag (`enable_new_answers_ui_un_14411`) is active, a step is written to the message log during each retry wait.

## [1.52.0] - 2026-03-10
- Refactor loop runner architecture: make `BasicLoopIterationRunner` an extensible base class with overridable hooks (`_handle_forced_tools`, `_handle_last_iteration`, `_handle_normal_iteration`)
- Add `tool_choice_override` parameter to `run_forced_tools_iteration` for model-specific tool choice handling
- Add `MistralLoopIterationRunner` (subclass of `BasicLoopIterationRunner`) that forces `tool_choice="any"` for Mistral models during forced tool iterations
- Refactor `QwenLoopIterationRunner` to subclass `BasicLoopIterationRunner`; align constructor to accept `config: BasicLoopIterationRunnerConfig` instead of bare `max_loop_iterations`
- Remove model-detection helpers `is_qwen_model` and `is_mistral_model` from the toolkit; runner selection is now the orchestrator's responsibility

## [1.51.0] - 2026-03-10
- Make `ToolBuildConfig` generic over the configuration type. Enables downstream consumers to parameterize the configuration type without invariant-override type errors.

## [1.50.4] - 2026-03-05
- Add `INGESTION_UPLOAD_API_URL_INTERNAL` environment variable to override the ingestion upload URL. This can be used to upload content from within a private network like a Kubernetes cluster.

## [1.50.3] - 2026-03-04
- Docs: add minimal langchain example and langchain platform documentation
- Docs: move manual examples to dedicated folder
- Docs: fix missing and duplicated tags in generated examples

## [1.50.2] - 2026-03-03
- Build: migrate from Poetry to uv (PEP 621 metadata, uv_build backend, dependency-groups)

## [1.50.1] - 2026-03-02
- Security: upgrade pillow from 10.4.0 to 12.1.1 (CVE / Dependabot alert — out-of-bounds write in PSD loader)
- Security: upgrade starlette from 0.48.0 to 0.49.1 (Dependabot alert)

## [1.50.0] - 2026-03-02
- Add async download-to-bytes functions: `download_content_to_bytes_async` on `KnowledgeBaseService`, `ContentService`, and `download_chat_content_to_bytes_async` on `ChatService`

## [1.49.0] - 2026-03-02
- Make the code execution tool always available to the agent

## [1.48.1] - 2026-03-02
- Revert `DocxGeneratorConfig` and `DocxGeneratorService` additions from 1.47.11 (broke SWOT tool, pending further testing)

## [1.48.0] - 2026-02-26
- Add pandoc markdown to docx conversion utility

## [1.47.13] - 2026-02-26
- Added support for subagent file access to the ContentService and ChatService based on correlation component of the event.

## [1.47.12] - 2026-02-26
- Attach tool result images (MCP or internal) to the user message so the LLM can see them
- MCP image handling: hide_in_chat uploads, unique content names, small robustness fixes

## [1.47.10] - 2026-02-26
- Code interpreter: bound `expires_after_minutes` to 1–20 (OpenAI API max), add RJSF `NumberWidget.updown` for UI

## [1.47.9] - 2026-02-26
- Fixing bug with chunk relevancy sorter

## [1.47.8] - 2026-02-25
- Use `AliasGenerator` to create the sort keys in `ui_schema_for_model`

## [1.47.7] - 2026-02-25
- Additional `user_space_instructions` to `ChatEventAdditionalParameters`

## [1.47.6] - 2026-02-25
- Rename `cancelled_at` to `user_aborted_at` on `ChatMessage` and update `CancellationWatcher` to poll `userAbortedAt`

## [1.47.5] - 2026-02-25
- Code execution updates:
  - Always upload to chat. Remove ability to upload to scope.
  - Cleanup displayed config

## [1.47.4] - 2026-02-24
- Extend RJSF tags: add `CustomWidget.custom()` with `CustomWidgetName`, `ObjectWidget.collapsible()`, `SpecialWidget.hidden()`
- Add RJSF meta tags to `SubAgentToolConfig` text fields (textarea with rows=5 for tool descriptions and format info)

## [1.47.3] - 2026-02-24
- Add `mcp_server` name to debug info for analytics

## [1.47.2] - 2026-02-23
- Add HTML rendering documentation (inline HTML and content references)

## [1.47.1] - 2026-02-23
- Fix bug with OpenAIBuiltinToolManager

## [1.47.0] - 2026-02-23
- Move `CodeInterpreterExtendedConfig` to toolkit for validation in `ToolBuildConfig`

## [1.46.13] - 2026-02-23
- Add easy access to decoder from llm info

## [1.46.12] - 2026-02-21
- Add `litellm:gemini-3-1-pro-preview` to `info.py`

## [1.46.11] - 2026-02-20
- Add OpenAI-proxy direct streaming with Python-side reference injection (UN-17264)
- Add `stream_complete_with_references_openai()` using async OpenAI client and `chat.completions.stream()`
- Add stream transformation pipeline: `StreamTransform` protocol, `TextTransformPipeline`, `ReferenceInjectionTransform` (reuses `add_references_to_message`), `NormalizationTransform` placeholder
- Export `stream_complete_with_references_openai` and stream transform types from `unique_toolkit.language_model`

## [1.46.10] - 2026-02-19
- Add flag-based cancellation support via `CancellationWatcher` and `TypedEventBus`
- Expose `ChatService.cancellation` property for polling, event subscription, and `run_with_cancellation` helper
- Add `CancellationEvent`, `user_aborted_at` on `ChatMessage`, and `stopped_by_user` on `LanguageModelStreamResponse`

## [1.46.9] - 2026-02-19
- Add `litellm:anthropic-claude-sonnet-4-6` to `info.py`

## [1.46.8] - 2026-02-17
- Add Configuration Check utility as class, CLI and CI workflow

## [1.46.7] - 2026-02-13
- Add documentation versioning support using `mike`
- Add versioned documentation build and deploy workflows

## [1.46.6] - 2026-02-12
- Add `litellm:grok-4-1-fast-non-reasoning` and `litellm:grok-4-1-fast-non-reasoning` to `info.py`

## [1.46.5] - 2026-02-11
- Add `DEFAULT_LANGUAGE_MODEL` environment-based resolution with fallback support for invalid or missing values
- Allow default model configuration via both enum value strings and enum member names
- Export `DEFAULT_LANGUAGE_MODEL` and `DEFAULT_GPT_4o` from `unique_toolkit.language_model` for easier imports
- Keep `unique_toolkit._common.default_language_model.DEFAULT_GPT_4o` backward compatible via re-export
- Add unit tests for default language model resolution behavior

## [1.46.4] - 2026-02-10

- Fix: Add `union_mode="left_to_right"` to `encoder_name` field so Pydantic tries `EncoderName` enum before `str`,
  enabling bundled tokenizers when UI sends string values

## [1.46.3] - 2026-02-09
### Fixed

- Fix hallucination check crash when responses contain invalid source indices (e.g., from code blocks with array
  indexing)
- Use existing `context_text_from_stream_response()` utility with built-in bounds checking instead of manual extraction

### Removed
- Remove unused `regex` dependency (no longer needed after refactoring)

## [1.46.2] - 2026-02-09
- Add `litellm:anthropic-claude-opus-4-6` and `AZURE_MODEL_ROUTER_2025_1118` to `info.py`

## [1.46.1] - 2026-02-06
- Add model-agnostic token counting via `LanguageModelInfo.get_encoder()`
- Add bundled Qwen/DeepSeek tokenizers for accurate token counting
- Deprecate `content.utils.count_tokens()` in favor of `_common.token.count_tokens()`

## [1.46.0] - 2026-02-05
- Add `ElicitationService` to manage user elicitation requests with both sync and async methods
- Add elicitation schemas: `Elicitation`, `ElicitationMode`, `ElicitationAction`, `ElicitationStatus`,
  `ElicitationSource`
- Add elicitation exceptions: `ElicitationCancelledException`, `ElicitationDeclinedException`,
  `ElicitationExpiredException`, `ElicitationFailedException`
- Add `elicitation` property to `ChatService` for easy access to elicitation functionality
- Refactor feature flags system with new `FeatureFlag` class supporting both boolean and company-specific enablement
- Add feature flag `FEATURE_FLAG_ENABLE_ELICITATION_UN_15809` for elicitation support
- Add async methods to `MessageStepLogger`: `create_message_log_entry_async`, `update_message_log_entry_async`,
  `create_or_update_message_log_async`
- Add `Correlation` schema to `ChatEventPayload` for tracking parent message relationships across chats
- Add correlation support to sub-agent tool for better message tracking
- Update MCP tool wrapper and sub-agent tool to use new feature flag system

## [1.45.10] - 2026-02-05
- Add `RERUN_ROW` event type and `MagicTableRerunRowPayload` for targeted row re-execution in Agentic Tables

## [1.45.9] - 2026-02-03
- Add feature flag `FEATURE_FLAG_ENABLE_HTML_RENDERING_UN_15131` for HTML rendering support
- Put HTML rendering for code interpreter files behind the feature flag

## [1.45.8] - 2026-02-02
- Hallucination: Hide Source Selection Mode and Reference pattern from schema

## [1.45.7] - 2026-01-30
- Add JSON string parsing support for reasoning and text parameters in responses API (UI compatibility)
- Fix variable name bug in `_attempt_extract_verbosity_from_options` function
- Improve `other_options` handling to prevent overwriting explicitly set parameters

## [1.45.6] - 2026-01-30
- hallucination evaluator: Use original response to retrieve referenced chunk

## [1.45.5] - 2026-01-29
- Add HTML rendering support for code interpreter generated files

## [1.45.4] - 2026-01-26
- Add ArtifactType `AGENTIC_REPORT`

## [1.45.3] - 2026-01-26
- Include message log update in subagents and MCP tools

## [1.45.2] - 2026-01-26
- Make FileMimeType backwards compatible with legacy extensions

## [1.45.1] - 2026-01-26
- Add FileMimeType utility helpers

## [1.45.0] - 2026-01-23
- Remove unused code execution options from config

## [1.44.0] - 2026-01-23

- Add LoopIterationRunner abstraction for the responses api

## [1.43.11] - 2026-01-23
- Add `RESPONSES_API` Capablity to some models that were missing it

## [1.43.10] - 2026-01-21
- Lowering the max iterations of the main agents and hard blocking Qwen3 from using too many agent rounds

## [1.43.9] - 2026-01-20

- Fix system message role conversion in responses API mode (was incorrectly set to "user", now correctly set to "
  system")

## [1.43.8] - 2026-01-16
- Add local CI testing commands via poethepoet (poe lint, poe test, poe ci-typecheck, etc.)

## [1.43.7] - 2026-01-15
- Cleanup hallucination config that is displayed in space config

## [1.43.6] - 2026-01-14
- Update message execution pipeline functions and service

## [1.43.5] - 2026-01-14
- Add deptry to dev dependencies for CI dependency checks
- Fix missing base_settings fixture parameter in FastAPI test

## [1.43.4] - 2026-01-14
- chore(deps-dev): bump aiohttp from 3.13.2 to 3.13.3

## [1.43.3] - 2026-01-13
- Changing default `assessment_type` in `SubAgentEvaluationServiceConfig` to `HALLUCINATION`

## [1.43.2] - 2026-01-12
- `DocxGeneratorService`: Alignment need to be specified by the template rather than in code

## [1.43.1] - 2026-01-12
- Remove accidental example report.md from repo

## [1.43.0] - 2026-01-11
- Add `WriteUpAgent` as an experimental service

## [1.42.9] - 2026-01-11
- Include feature flag to have message logs compatible with new ChatUI

## [1.42.8] - 2026-01-08
- Add validator to `BaseMetadata` in case `additional_sheet_information` is empty
- Add more code snippets to create references and pull file metadata

## [1.42.7] - 2026-01-08
- Add aliases for endpoint secret env var.

## [1.42.6] - 2026-01-07
- Remove double redundant condition

## [1.42.5] - 2026-01-07
- Add Mapping of metadata to the `search_content` calls
- Remove additional indentation by the markdown to docx converter

## [1.42.4] - 2026-01-07
- Added `additionalSheetInformation` to magic table event.

## [1.42.3] - 2026-01-05
- Added example code for agentic table

## [1.42.2] - 2026-01-05
- Fix naming of code interpreter tool in its `ToolPrompts`.

## [1.42.1] - 2026-01-05
- Version bump of SDK

## [1.42.0] - 2026-01-05
- Add new params for elicitation to `call_tool` api

## [1.41.0] - 2025-12-29
- Add `AgenticTable` service to unique_toolkit

## [1.40.0] - 2025-12-22
- Add option to use retrieve referenced chunks from their order
- Add `hide_in_chat` parameter to `upload_to_chat_from_bytes` and `upload_to_chat_from_bytes_async`
- Hide code interpreter files in chat
- Code Interpreter files are now uploaded to chat by default

## [1.39.2] - 2025-12-18

- Add `litellm:gemini-3-flash-preview`, `litellm:openai-gpt-5-2` and `litellm:openai-gpt-5-2-thinking` to
  `language_model/info.py`

## [1.39.1] - 2025-12-17
- Add GPT-5.2, GPT-5.2_CHAT to supported models list

## [1.39.0] - 2025-12-17
- Adding simpler shortterm message abilities to chat service

## [1.38.4] - 2025-12-17
- Improving handling of tool calls with Qwen models

## [1.38.3] - 2025-12-17
- Move the failsafe exception to root folder of unique_toolkit from agentic tools

## [1.38.2] - 2025-12-17
- Fixing bug that language model infos were not loaded correctly

## [1.38.1] - 2025-12-16
- chore(deps): Bump urllib3 from 2.5.0 to 2.6.2 and unique_sdk from 0.10.48 to 0.10.58 to ensure urllib3 transitively

## [1.38.0] - 2025-12-15
- Including capability to load LanguageModelInfos in env variable

## [1.37.0] - 2025-12-15
- Adding a prompt appendix to enforce forced tool calls when using Qwen models

## [1.36.0] - 2025-12-11
- Add support for a sub agent tool system reminder when no references are present in the sub agent response.

## [1.35.4] - 2025-12-10
- Fix a potential stacktrace leak

## [1.35.3] - 2025-12-10
- Add option to ignore some options when calling the LLM for the planning step.

## [1.35.2] - 2025-12-05
- Increase speed of token reducer

## [1.35.1] - 2025-12-05
- Improve efficiency of token reducer if tool calls overshoot max token limit

## [1.35.0] - 2025-12-04
- Add `LoopIterationRunner` abstraction and support for planning before every loop iteration.

## [1.34.1] - 2025-12-02
- Update code interpreter tool instructions.

## [1.34.0] - 2025-12-02
- Add option to upload code interpreter generated files to the chat.

## [1.33.3] - 2025-12-02
- Fix serialization of ToolBuildConfig `configuration` field.

## [1.33.2] - 2025-12-01
- Upgrade numpy to >2.1.0 to ensure compatibility with langchain library

## [1.33.1] - 2025-12-01
- Add `data_extraction` to unique_toolkit

## [1.33.0] - 2025-12-01
- Add support for system reminders in sub agent responses.

## [1.32.1] - 2025-12-01
- Added documentation for the toolkit,some missing type hints and doc string fixes.

## [1.32.0] - 2025-11-28
- Add option to filter duplicate sub agent answers.

## [1.31.2] - 2025-11-27

- Added the function `filter_tool_calls_by_max_tool_calls_allowed` in `tool_manager` to limit the number of parallel
  tool calls permitted per loop iteration.

## [1.31.1] - 2025-11-27
- Various fixes to sub agent answers.

## [1.31.0] - 2025-11-26
- Adding model `litellm:anthropic-claude-opus-4-5` to `language_model/info.py`

## [1.30.0] - 2025-11-26
- Add option to only display parts of sub agent responses.

## [1.29.4] - 2025-11-25
- Add display name to openai builtin tools

## [1.29.3] - 2025-11-24
- Fix jinja utility helpers import

## [1.29.2] - 2025-11-21
- Add `jinja` utility helpers to `_common`

## [1.29.1] - 2025-11-21

- Add early return in `create_message_log_entry` if chat_service doesn't have assistant_message_id (relevant for agentic
  table)

## [1.29.0] - 2025-11-21
- Add option to force include references in sub agent responses even if unused by main agent response.

## [1.28.9] - 2025-11-21
- Remove `knolwedge_base_service` from DocXGeneratorService

## [1.28.8] - 2025-11-20
- Add query params to api operation
- Add query params to endpoint builder

## [1.28.7] - 2025-11-20
- Adding Message Step Logger Class to the agentic tools.

## [1.28.6] - 2025-11-20
- Adding tests for message role filtering in chat functions

## [1.28.5] - 2025-11-20
- Including `expired_at` parameter in content schema
- Including chatRole `SYSTEM` into chat schema

## [1.28.4] - 2025-11-20
- Bump tiktoken to 0.12.0

## [1.28.3] - 2025-11-20
- Add batch upload of files to knowledgebase
- Add create folders utilities

## [1.28.2] - 2025-11-20
- Adding model `litellm:gemini-3-pro-preview` to `language_model/info.py`

## [1.28.1] - 2025-11-19
- Remove `chat_service` from DocXGeneratorService
- Set review standards in pyright for toolkit
- Refactor type check pipeline

## [1.28.0] - 2025-11-19
- Add option to interpret sub agent responses as content chunks.
- Add option to specify a custom JSON schema for sub agent tool input.

## [1.27.2] - 2025-11-19
- Add test to token counting

## [1.27.1] - 2025-11-18
- Add missing `create_query_params_from_model` in experimental endoint_builder.py

## [1.27.0] - 2025-11-18
- Add `session_config` field to `ChatEventPayload` schema for chat session configuration support
- Add `ingestion_state` field to `Content` model for tracking content ingestion status
- Add `include_failed_content` parameter to content search functions in `KnowledgeBaseService`, `search_contents`, and
  `search_contents_async`
- Experimental:
    - Fix HTTP GET requests in `build_request_requestor` to use query parameters (`params`) instead of JSON body
    - `build_requestor` to properly pass kwargs to `build_request_requestor`

## [1.26.2] - 2025-11-17
- Adding tool format information for MCP tools

## [1.26.1] - 2025-11-17
- Fix bug where forcing a tool still sends builtin tools to the LLM when using the responses api.

## [1.26.0] - 2025-11-17

- Adding model `AZURE_GPT_51_2025_1113`, `AZURE_GPT_51_THINKING_2025_1113`, `AZURE_GPT_51_CHAT_2025_1113`,
  `AZURE_GPT_51_CODEX_2025_1113`,  `AZURE_GPT_51_CODEX_MINI_2025_1113` and `litellm:openai-gpt-51` and
  `litellm:openai-gpt-51-thinking` to `language_model/info.py`

## [1.25.2] - 2025-11-12
- Standardize paths in unique toolkit settings

## [1.25.1] - 2025-11-12
- Make pipeline steps reusable
- Add pipeline checks for type errors
- Add pipeline checks for coverage

## [1.25.0] - 2025-11-10
- Download files generated by code execution in parrallel.
- Better display of files in the chat while loading.

## [1.24.5] - 2025-11-10
- Fix bug where images were not properly converted to responses api format.

## [1.24.4] - 2025-11-07
- Add `user_id` to language service for tracking
- Track `user_id` in hallucination check

## [1.24.3] - 2025-11-07
- Adding litellm models `litellm:gemini-2-5-flash-lite`

## [1.24.2] - 2025-11-06
- Fix build_requestor typehints

## [1.24.1] - 2025-11-06
- Add IconChartBar Icon to ToolIcon

## [1.24.0] - 2025-11-04

- Introduce ability to include system reminders in tools to be appended when the response is included in the tool call
  history

## [1.23.0] - 2025-11-04
- Refactor sub agent tools implementation for clarity and testability.

## [1.22.2] - 2025-11-03

- Updated `unique_ai_how-it-works.md` and `plan_processing.md` to document how new assistant messages are generated when
  the orchestrator produces output text and triggers tool calls within the same loop iteration.

## [1.22.1] - 2025-11-03

- Add missing package required markdown-it-py

## [1.22.0] - 2025-10-31
- Add `DocxGeneratorService` for generating Word documents from markdown with template support
- Fix documentation for `update_message_execution`, `update_message_execution_async`,
  `update_assistant_message_execution`, and `update_assistant_message_execution_async` functions to correctly reflect
  that the `status` parameter is now optional

## [1.21.2] - 2025-10-30
- Fixing that system format info is only appended to system prompt if tool is called

## [1.21.1] - 2025-10-30
- Improve Spaces 2.0 display of tool progress reporter configuration.

## [1.21.0] - 2025-10-30
- Add option to customize the display of tool progress statuses.

## [1.20.1] - 2025-10-30
- Fix typing issues in `LanguageModelFunction`.

## [1.20.0] - 2025-10-30
- Fix bug where async tasks executed with `SafeTaskExecutor` did not log exceptions.
- Add option to customize sub agent response display title.
- Add option to display sub agent responses after the main agent response.
- Add option to specify postprocessors to run before or after the others in the `PostprocessorManager`.

## [1.19.3] - 2025-10-29
- More documentation on advanced rendering

## [1.19.2] - 2025-10-29
- Removing unused tool specific `get_tool_call_result_for_loop_history` function
- Removing unused experimental config `full_sources_serialize_dump` in `history_manager`

## [1.19.1] - 2025-10-29
- Make api operations more flexible
- Make verification button text adaptable

## [1.19.0] - 2025-10-28
- Enable additional headers on openai and langchain client

## [1.18.1] - 2025-10-28

- Fix bug where sub agent references were not properly displayed in the main agent response when the sub agent response
  was hidden.

## [1.18.0] - 2025-10-27
- Temporary fix to rendering of sub agent responses.
- Add config option `stop_condition` to `SubAgentToolConfig`
- Add config option `tool_choices` to `SubAgentToolConfig`
- Make sub agent evaluation use the name of the sub agent name if only one assessment is valid

## [1.17.3] - 2025-10-27
- Update Hallucination check citation regex parsing pattern

## [1.17.2] - 2025-10-23
- Adding model `AZURE_GPT_5_PRO_2025_1006` and `litellm:openai-gpt-5-pro` to `language_model/info.py`

## [1.17.1] - 2025-10-23
- Fix hallucination check input with all cited reference chunks.

## [1.17.0] - 2025-10-22
- Add more options to display sub agent answers in the chat.

## [1.16.5] - 2025-10-18
- Adding litellm models `litellm:anthropic-claude-haiku-4-5`

## [1.16.4] - 2025-10-18
- Fix bug with MCP tool parameters schema

## [1.16.3] - 2025-10-18
- Add logging of MCP tool schema and constructed parameters

## [1.16.2] - 2025-10-16
- Reduce operation dependency on path instead of full url

## [1.16.1] - 2025-10-16
- Update debug info for better tool call tracking

## [1.16.0] - 2025-10-16
- Add responses api support.
- Add utilities for code execution.

## [1.15.0] - 2025-10-15
- Enable to distinguish between environment and modifiable payload parameters in human verification

## [1.14.11] - 2025-10-13
- Introduce testing guidelines for AI
- Add AI tests to `tool_config` and `tool_factory.py`

## [1.14.10] - 2025-10-13
- Fix token counter if images in history

## [1.14.9] - 2025-10-13
- Fix removal of metadata

## [1.14.8] - 2025-10-13
- Use default tool icon on validation error

## [1.14.7] - 2025-10-13
- Update of token_limit parameters for Claude models

## [1.14.6] - 2025-10-10
- Fix circular import appearing in orchestrator

## [1.14.5] - 2025-10-09

- Move `DEFAULT_GPT_4o` constant from `_common/default_language_model.py` to `language_model/constants.py` and deprecate
  old import path

## [1.14.4] - 2025-10-09
- Small fixes when deleting content
- Fixes in documentation

## [1.14.3] - 2025-10-08

- Reorganizes documentation
- All service interface towards a single folder
- Add main imports to __init__

## [1.14.2] - 2025-10-08
- Add utilities for testing and fix external import issue

## [1.14.1] - 2025-10-08
- Add utilities for testing

## [1.14.0] - 2025-10-07
- Manipulate Metadata with knowledge base service

## [1.13.0] - 2025-10-07
- Delete contents with knowledge base service

## [1.12.1] - 2025-10-07
- Fix bug where failed evaluations did not show an error to the user.

## [1.12.0] - 2025-10-07
- Add the `OpenAIUserMessageBuilder` for complex user messages with images
- More examples with documents/images on the chat

## [1.11.4] - 2025-10-07
- Make newer `MessageExecution` and `MessageLog` method keyword only

## [1.11.3] - 2025-10-07
- Move smart rules to content
- Add to documentation

## [1.11.2] - 2025-10-07
- Fix for empty metadata filter at info retrieval

## [1.11.1] - 2025-10-07
- Fix bug where hallucination check was taking all of the chunks as input instead of only the referenced ones.

## [1.11.0] - 2025-10-07
- Add sub-agent response referencing.

## [1.10.0] - 2025-10-07
- Introduce future proof knowledgebase service decoupled from chat
- Extend chat service to download contents in the chat
- Update documentation

## [1.9.1] - 2025-10-06
- Switch default model used in evaluation service from `GPT-3.5-turbo (0125)` to `GPT-4o (1120)`

## [1.9.0] - 2025-10-04
- Define the RequestContext and add aihttp/httpx requestors

## [1.8.1] - 2025-10-03
- Fix bug where sub agent evaluation config variable `include_evaluation` did not include aliases for previous names.

## [1.8.0] - 2025-10-03
- Sub Agents now block when executing the same sub-agent multiple times with `reuse_chat` set to `True`.
- Sub Agents tool, evaluation and post-processing refactored and tests added.

## [1.7.0] - 2025-10-01
- Add functionality to remove text in `get_user_visible_chat_history`

## [1.6.0] - 2025-10-01

- revert and simplify 1.5.0

## [1.5.1] - 2025-10-01
- Fix filtering logic to raise a ConfigurationException if chat event filters are not specified

## [1.5.0] - 2025-10-01
- Allow history manager to fetch only ui visible text

## [1.4.4] - 2025-09-30

- Fix bugs with display of sub-agent answers and evaluations when multiple sub-agent from the same assistant run
  concurrently.

## [1.4.3] - 2025-09-30
- Fix bug with sub-agent post-processing reference numbers.

## [1.4.2] - 2025-09-30
- Adding litellm models `litellm:anthropic-claude-sonnet-4-5` and `litellm:anthropic-claude-opus-4-1`

## [1.4.1] - 2025-09-30
- Handle sub agent failed assessments better in sub agent evaluator.

## [1.4.0] - 2025-09-30
- Add ability to consolidate sub agent's assessments.

## [1.3.3] - 2025-09-30
- fix bug in exclusive tools not making them selectable

## [1.3.2] - 2025-09-29
- Auto-update unique settings on event arrival in SSE client

## [1.3.1] - 2025-09-29
- More documentation on referencing

## [1.3.0] - 2025-09-28
- Add utilitiy to enhance pydantic model with metadata
- Add capability to collect this metadata with same hierarchy as nested pydantic models

## [1.2.1] - 2025-09-28
- Fix bug where camel case arguments were not properly validated.

## [1.2.0] - 2025-09-24
- Add ability to display sub agent responses in the chat.

## [1.1.9] - 2025-09-24
- Fix bug in `LanguageModelFunction` to extend support mistral tool calling.

## [1.1.8] - 2025-09-23
- Revert last to version 1.1.6

## [1.1.7] - 2025-09-23
- Introduce keyword only functions in services for better backward compatibility
- Deprecatea functions that are using positional arguments in services

## [1.1.6] - 2025-09-23
- Fix model_dump for `ToolBuildConfig`

## [1.1.5] - 2025-09-23
- Fix a circular import and add tests for `ToolBuildConfig`

## [1.1.4] - 2025-09-23
- First version human verification on api calls

## [1.1.3] - 2025-09-23
- Updated LMI JSON schema input type to include annotated string field with title

## [1.1.2] - 2025-09-22
- Fixed bug tool selection for exclusive tools

## [1.1.1] - 2025-09-18
- Fixed bug on tool config added icon name

## [1.1.0] - 2025-09-18
- Enable chat event filtering in SSE event generator via env variables

## [1.0.0] - 2025-09-18
- Bump toolkit version to allow for both patch and minor updates

## [0.9.1] - 2025-09-17

- update to python 3.12 due to security

## [0.9.0] - 2025-09-14
- Moved agentic code into the `agentic` folder. This breaks imports of
  - `debug_info_amanager`
  - `evals`
  - `history_manager`
  - `post_processor`
  - `reference-manager`
  - `short_term_memory_manager`
  - `thinking_manager`
  - `tools`

## [0.8.57] - 2025-09-14
- Added more utils to commons

## [0.8.56] - 2025-09-12
- Fixed token counter in utils

## [0.8.55] - 2025-09-10
- Update documentation with agentic managers

## [0.8.54] - 2025-09-10
- HistoryManager: compute source numbering offset from prior serialized tool messages using `load_sources_from_string`
- LoopTokenReducer: serialize reduced tool messages as JSON arrays to keep offsets parsable

## [0.8.53] - 2025-09-09
- Add support for skip ingestion for only excel files.

## [0.8.52] - 2025-09-08
- Fix import error in token counting

## [0.8.51] - 2025-09-08
- Update token counter to latest version of monorepo.

## [0.8.50] - 2025-09-08
- Minor fix in documentation
- Updated examples

## [0.8.49] - 2025-09-05
- Fixed token reducer now has a safety margin of 10% less did not work.

## [0.8.48] - 2025-09-05
- Add documentation on language models to markdown

## [0.8.47] - 2025-09-05
- Removed old code
- Fixed small bugs in history manager & set the hallucination to use gpt4o as default.

## [0.8.46] - 2025-09-04
- Bugfix for hostname identification inside Unique cluster in `unique_settings.py`

## [0.8.45] - 2025-09-04
- Introduce handoff capability to tools. with the `takes_control()` function.

## [0.8.44] - 2025-09-03
- Refine `EndpointClass` and create `EndpointRequestor`

## [0.8.43] - 2025-09-03
- Add alias for `UniqueSettings` api base `API_BASE`

## [0.8.42] - 2025-09-02
- updated schema of `chunk_relevancy_sorter`

## [0.8.41] - 2025-09-02
- Make A2A tool auto register with tool factory

## [0.8.40] - 2025-09-02
- Add frontend compatible type for pydantic BaseModel types in pydantic BaseModels

## [0.8.39] - 2025-09-02
- include `get_async_openai_client`

## [0.8.38] - 2025-09-01
- Sanitize documentation

## [0.8.37] - 2025-09-01
- Adapt defaults and json-schema in `LanguageModelInfo`

## [0.8.36] - 2025-09-01
- Added dependency `Pillow` and `Platformsdir`

## [0.8.35] - 2025-09-01
- Initial toolkit documentation (WIP)

## [0.8.34] - 2025-09-01
- Automatic initializations of services and event generator

## [0.8.33] - 2025-08-31
- fixed tool for `web_search`

## [0.8.32] - 2025-08-30
- moved over general packages for `web_search`

## [0.8.31] - 2025-08-29
- Add various openai models to supported model list
  - o1
  - o3
  - o3-deep-research
  - o3-pro
  - o4-mini
  - o4-mini-deep-research
  - gpt-4-1-mini
  - gpt-4-1-nano

## [0.8.30] - 2025-08-28
- Added A2A manager

## [0.8.29] - 2025-08-28

- Include `MessageExecution` and `MessageLog` in toolkit

## [0.8.28] - 2025-08-28
- Fix paths for `sdk_url` and `openai_proxy` for localhost

## [0.8.27] - 2025-08-28
- Fixed function "create_async" in language_model.functions : "user_id" argument should be optional.

## [0.8.26] - 2025-08-27
- Optimized MCP manager

## [0.8.25] - 2025-08-27
- Load environment variables automatically from plattform dirs or environment
- General Endpoint definition utility
- Expose `LanguageModelToolDescription` and `LanguageModelName` directly
- Get initial debug information from chat payload

## [0.8.24] - 2025-08-27
- Optimized hallucination manager

## [0.8.23] - 2025-08-27
- Add MCP manager that handles MCP related logic

## [0.8.22] - 2025-08-26
- Add DeepSeek-R1, DeepSeek-V3.1, Qwen3-235B-A22B and Qwen3-235B-A22B-Thinking-2507 to supported model list

## [0.8.21] - 2025-08-26

- Fixed old (not used) function "create_async" in language_model.functions : The function always returns "
  Unauthorized" --> Added "user_id" argument to fix this.

## [0.8.20] - 2025-08-24
- Fixed forced-tool-calls
- Bump SDK version to support the latest features.

## [0.8.19] - 2025-08-24
- Enforce usage of ruff using pipeline

## [0.8.18] - 2025-08-22
- moved class variables into instance variables

## [0.8.17] - 2025-08-22
- fixed circular dependencies in tools

## [0.8.16] - 2025-08-19
- moved Hallucination evaluator into toolkit

## [0.8.15] - 2025-08-19
- Added history loading from database for History Manager

## [0.8.14] - 2025-08-19
- Including GPT-5 series deployed via LiteLLM into language model info

## [0.8.13] - 2025-08-18
- Adding initial versions of
  - Evaluation Manager
  - History Manager
  - Postprocessor Manager
  - Thinking Manager
- Updated tool manager

## [0.8.12] - 2025-08-18
- Fix no tool call respoonse in ChatMessage -> Open Ai messages translation
- Add simple append method to OpenAIMessageBuilder

## [0.8.11] - 2025-08-15
- Fix no tool call respoonse in ChatMessage -> Open Ai messages translation
- Add simple append method to OpenAIMessageBuilder

## [0.8.10] - 2025-08-15
- Add min and max temperature to `LanguageModelInfo`: temperature will be clamped to the min and max temperature
- Add default options to `LanguageModelInfo`: These are used by default

## [0.8.9] - 2025-08-15

- Reduce input token limits for `ANTHROPIC_CLAUDE_3_7_SONNET_THINKING`, `ANTHROPIC_CLAUDE_3_7_SONNET`,
  `ANTHROPIC_CLAUDE_OPUS_4` and `ANTHROPIC_CLAUDE_SONNET_4` to 180_000 from 200_000

## [0.8.8] - 2025-08-11

- Make chat service openai stream response openai compatible
- Make `ChatMessage` openai compatible

## [0.8.7] - 2025-08-11
- Make chat service openai compatible
- Fix some bugs
- Make OpenAIMessageBuilder more congruent to MessageBuilder

## [0.8.6] - 2025-08-11
- Add GPT-5, GPT-5_MINI, GPT-5_NANO, GPT-5_CHAT to supported models list

## [0.8.5] - 2025-08-06
- Refactored tools to be in the tool-kit

## [0.8.4] - 2025-08-06
- Make unique settings compatible with legacy environment variables

## [0.8.3] - 2025-08-05
- Expose threshold field for search.

## [0.8.2] - 2025-08-05
- Implement overloads for services for clearer dev experience
- Proper typing for SSE event handling
- Enhanced unique settings. Expose usage of default values in logs
- SDK Initialization from unique settings
- Add utilities for to run llm/agent flows for devs

## [0.8.1] - 2025-08-05
- Bump SDK version to support the latest features.

## [0.8.0] - 2025-08-04
- Add MCP support

## [0.7.42] - 2025-08-01
- Added tool definitions

## [0.7.41] - 2025-07-31
- Add new chat event attribute indicating tools disabled on a company level

## [0.7.40] - 2025-07-30
- Remove `GEMINI_2_5_FLASH_PREVIEW_0417` model

## [0.7.39] - 2025-07-28
- Implement utitilites to work with openai client
- Implement utitilites to work with langchain llm

## [0.7.38] - 2025-07-25
- Fix issues with secret strings in settings

## [0.7.36] - 2025-07-25
- Fix issues with settings
- Add testing to unique settings

## [0.7.35] - 2025-07-23
- Bump version of SDK to have access to the latest features and fixes

## [0.7.34] - 2025-06-25
- Fix incorrect mapping in `ContentService` for the `search_content` function when mapping into `ContentChunk` object

## [0.7.33] - 2025-06-25
- Update reference post-processing

## [0.7.32] - 2025-06-24
- Create `classmethod` for `LanguageModelMessages` to load raw messages to root

## [0.7.31] - 2025-06-20

- Add typings to references in payload from `LanguageModelStreamResponseMessage`
- Add `original_index` to the base reference to reflect updated api

## [0.7.30] - 2025-06-20

- Adding litellm models `litellm:gemini-2-5-flash`, `gemini-2-5-flash-lite-preview-06-17`, `litellm:gemini-2-5-pro`,
  `litellm:gemini-2-5-pro-preview-06-05`

## [0.7.29] - 2025-06-19
- Fix typehintin in services
- Error on invalid initialization

## [0.7.28] - 2025-06-17

- Revert default factory change on `ChatEventPayload` for attribute `metadata_filter` due to error in
  `backend-ingestion` on empty dict

## [0.7.27] - 2025-06-16
- Introduce a protocol for `complete_with_references` to enable testable services
- Rename/Create functions `stream_complete` in chat service and llm service accordingly

## [0.7.26] - 2025-06-05
- Add `scope_rules` to `ChatEventPayload`
- Added `UniqueQL` compiler and pydantic classes for `UniqueQL`. Note this is functionally equivalent but not identical
  to `UQLOperator` or `UQLCombinator` in `unique_sdk`.

## [0.7.25] - 2025-06-05
- Adding models `AZURE_GPT_41_MINI_2025_0414`, `AZURE_GPT_41_NANO_2025_0414`

## [0.7.24] - 2025-05-30
- Adding litellm model `gemini-2-5-flash-preview-05-20`, `anthropic-claude-sonnet-4` and `anthropic-claude-opus-4`

## [0.7.23] - 2025-05-22
- add encoder for `AZURE_GPT_4o_2024_1120` to be part of the encoder function returns.

## [0.7.22] - 2025-05-22

- `messages` are now always serialized by alias. This affects `LanguageModelService.complete` and
  `LanguageModelService.complete_async`.

## [0.7.21] - 2025-05-21
- Extend the update the `ChatMessage` object to include the `Reference` object introduced in the public api

## [0.7.20] - 2025-05-21
- Deprecate `LanguageModelTool` and associated models in favor of `LanguageModelToolDescription`

## [0.7.19] - 2025-05-20
- Extend the `MessageBuilder` to allow for appending any `LanguageModelMessage`

## [0.7.18] - 2025-05-20
- Add the possibility to specify metadata when creating or updating a Content.

## [0.7.17] - 2025-05-16
- Change inheritance hierarchy of events for easier deprecation

## [0.7.16] - 2025-05-16
- Add classmethods to create LanguageModelAssistatnMessage from functions and stream response
- Add completion like method to chat
- Add protocol for completion like method

## [0.7.15] - 2025-05-13
- Add the possibility to specify ingestionConfig when creating or updating a Content.

## [0.7.14] - 2025-05-08
- Fix bug not selecting the correct llm
- Add LMI type for flexible init of LanguageModelInfo
- Replace LanguageModel with LanguageModelInfo in hallucination check

## [0.7.13] - 2025-05-07

- Adding litellm models `litellm:anthropic-claude-3-7-sonnet`, `litellm:anthropic-claude-3-7-sonnet-thinking`,
  `litellm:gemini-2-0-flash`, `gemini-2-5-flash-preview-04-17` , `litellm:gemini-2-5-pro-exp-03-25`

## [0.7.12] - 2025-05-02
- add `AZURE_o3_2025_0416` and `AZURE_o4_MINI_2025_0416` as part of the models

## [0.7.11] - 2025-04-28

- Removing `STRUCTURED_OUTPUT` capability from `AZURE_GPT_35_TURBO_0125`, `AZURE_GPT_4_TURBO_2024_0409` and
  `AZURE_GPT_4o_2024_0513`

## [0.7.10] - 2025-04-22
- Deprecate internal variables of services

## [0.7.9] - 2025-04-17
- add `AZURE_GPT_41_2025_0414` as part of the models

## [0.7.8] - 2025-04-11
- add `AZURE_GPT_4o_2024_1120` as part of the models

## [0.7.7] - 2025-04-11
- Add tool choice parameter to chat event payload

## [0.7.6] - 2025-04-08
- De provisioning o1-preview

## [0.7.5] - 2025-04-07
- Skip None values when serializing to json schema for LanguageModelInfo

## [0.7.4] - 2025-03-20
- add `AZURE_GPT_45_PREVIEW_2025_0227` as part of the models

## [0.7.3] - 2025-03-20
- Enable handling tool calls in message builder

## [0.7.2] - 2025-03-17
- HotFix `ContentService.search_content_chunks` to use `chat_id` from event if provided.

## [0.7.1] - 2025-03-11

- Fix Breaking change: `ContentService.search_content_chunks` `ContentService.search_content_chunks` now accepts
  `chat_id` for the specific to handle chat_only instances

## [0.7.0] - 2025-03-11

- Fix the issue with `ShortTermMemoryService.create_memory_async` adding `self.chat_id` and `self.message_id` as part of
  the parameter.
- Breaking change: `ContentService.search_content_on_chat` now requires you pass in a `chat_id` for the specific chat
  instance

## [0.6.9] - 2025-03-11
- Add o1-preview as part of the language model info, make the name consistent across board.

## [0.6.8] - 2025-03-11
- Add `verify_request_and_construct_event` to `verification.py`

## [0.6.7] - 2025-03-10
- Extend language model message builder

## [0.6.6] - 2025-03-10
- Add o1, o1-mini and o3-mini models
- Remove deprecated gpt4 models
- Make token_limits and encoder a required attribute of LanguageModelInfo

## [0.6.5] - 2025-03-04
- Add `upload_content_from_bytes` to `ContentService`
- Add `download_content_to_bytes` to `ContentService`

## [0.6.3] - 2025-02-27

- Simplified imports for services. `from unique_toolkit.language_model import LanguageModelService` ->
  `from unique_toolkit import LanguageModelService` to reduce number of import lines.
- Add `builder` method to `LanguageModelMessages` class

## [0.6.2] - 2025-02-25
- Deprecate `LanguageModel` in favor of `LanguageModelInfo`
- `LanguageModelTokenLimits` properties become mandatory, initialization allows
  - init with `token_limit` and `fraction_input` or `input_token_limit` and `output_token_limit`
  - only `input_token_limit` and `output_token_limit` are members of model

## [0.6.1] - 2025-02-25

- [BREAKING] `LanguageModelService.stream_complete` and `LanguageModelService.stream_complete_async` are now moved to
  `ChatService.stream_complete` and `ChatService.stream_complete_async`. Correspondingly `assistant_message_id` and
  `user_message_id` are removed from `LanguageModelService`.
- Add `create_user_message` and `create_user_message_async` to `ChatService` (similar to `create_assistant_message` and
  `create_assistant_message_async`)

## [0.6.0] - 2025-02-21
- make for each domain, its base functionality accessible from `functions.py`
- make it possible to instantiate the domain services directly from different event types, inhereted from common
  `BaseEvent`
- extend the functionalities in the ShortTermMemoryService by adding the `find_latest_memory` and `create_memory`
  functions for sync and async usage
- remove logger dependency from service classes
- marked deprecated:
  - `from_chat_event` in ShortTermMemoryService, use `ShortTermMemoryService(event=event)` instead
  - `complete_async_util` in LanguageModelService, use `functions.complete_async` instead
  - `stream_complete_async` in LanguageModelService, use `stream_complete_to_chat_async` instead
  - `stream_complete` in LanguageModelService, use `stream_complete_to_chat` instead
  - `Event` and nested schemas in `app`, use `ChatEvent` and `ChatEventUserMessage`, `ChatEventAssistantMessage` and
    `ChatEventToolMessage` instead

## [0.5.56] - 2025-02-19
- Add `MessageAssessment` title field and change label values

## [0.5.55] - 2025-02-18
- Log `contentId` for better debugging

## [0.5.54] - 2025-02-10
- Add `created_at`, `completed_at`, `updated_at` and `gpt_request` to `ChatMessage` schema.

## [0.5.53] - 2025-02-01
- Correct `MessageAssessment` schemas

## [0.5.52] - 2025-02-01
- Add `MessageAssessment` schemas and functions to `ChatService` to handle message assessments.
- Fix `LanguageModelService.complete_async_util` to use the correct async method.

## [0.5.51] - 2025-01-30
- Add missing structured output arguments in complete_async

## [0.5.50] - 2025-01-30
- Add the possibility to define completion output structure through a pydantic class

## [0.5.49] - 2025-01-24
- Add `parsed` and `refusal` to `LanguageModelAssistantMessage` to support structured output

## [0.5.48] - 2025-01-19

- Added the possibility define tool parameters with a json schema (Useful when generating tool parameters from a
  pydantic object)

## [0.5.47] - 2025-01-07
- Added a message builder to build language model messages conveniently without importing all different messages.
- Move tool_calls to assistant message as not needed anywhere else.

## [0.5.46] - 2025-01-07

- Added `AZURE_GPT_35_TURBO_0125` as new model into toolkit.

## [0.5.45] - 2025-01-03
- Added `ShortTermMemoryService` class to handle short term memory.

## [0.5.44] - 2024-12-18
- Add `event_constructor` to `verify_signature_and_construct_event` to allow for custom event construction.

## [0.5.43] - 2024-12-13

- Add `Prompt` class to handle templated prompts that can be formatted into LanguageModelSystemMessage and
  LanguageModelUserMessage.

## [0.5.42] - 2024-12-11
- Update `LanguageModelTokenLimits` with fix avoiding floats for token

## [0.5.41] - 2024-12-11
- Update `LanguageModelTokenLimits` includes a fraction_input now to always have input/output token limits available.

## [0.5.40] - 2024-12-11

- Add `other_options` to `LanguageModelService.complete`, `LanguageModelService.complete_async`,
  `LanguageModelService.stream_complete` and `LanguageModelService.stream_complete_async`

## [0.5.39] - 2024-12-09
- Add `contentIds` to `Search.create` and `Search.create_async`
- Use `metadata_filter` from event in `ContentService.search_content_chunks` and
  `ContentService.async_search_content_chunks` as default.

## [0.5.38] - 2024-11-26
- Added string representation to `LanguageModelMessage` and `LanguageModelMessages` class

## [0.5.37] - 2024-11-26

- `content` parameter in `ChatService.modify_assistant_message` and `ChatService.modify_assistant_message_async` is now
  optional
- Added optional parameter `original_content` to `ChatService.modify_assistant_message` and
  `ChatService.modify_assistant_message_async`
- Added optional parameter `original_content` to `ChatService.create_assistant_message` and
  `ChatService.create_assistant_message_async`

## [0.5.36] - 2024-11-19
- Add possibility to return the response from the download file from chat request
- Add possibility to not specify a filename and use filename from response headers

## [0.5.35] - 2024-11-18

- Add the possibilty to upload files without triggering ingestion by setting `skip_ingestion` to `True` in
  `ContentService.upload_content`

## [0.5.34] - 2024-11-15
- Add `content_id_to_translate` to `EventAdditionalParameters`

## [0.5.33] - 2024-10-30
- Force randomizing tool_call_id. This is helpful to better identify the tool_calls.

## [0.5.32] - 2024-10-30
- Extending `LanguageModelName` with GPT-4o-2024-0806. This model is invoked using `AZURE_GPT_4o_2024_0806`.

## [0.5.31] - 2024-10-29

- Adding support for function calling. Assistant message for tool calls can be directly created with
  `LanguageModelFunctionCall.create_assistant_message_from_tool_calls`. Better separation of schemas for different types
  of `LanguageModelMessages`.

## [0.5.30] - 2024-10-28

- Correctly use `temperature` parameter in `LanguageModelService.complete` and `LanguageModelService.complete_async`
  methods

## [0.5.29] - 2024-10-28
- Allow numbers in `LanguageModelTool` name

## [0.5.28] - 2024-10-23

- Correctly use `temperature` parameter in `LanguageModelService.stream_complete` and
  `LanguageModelService.stream_complete_async` methods

## [0.5.27] - 2024-10-22
- Add encoder_name to to language model info
- Verify tool name for `LanguageModelTool` to conform with frontent requirements.
- Add `search_on_chat` to `ContentService`

## [0.5.26] - 2024-10-16
- Bump `unique_sdk` version

## [0.5.25] - 2024-09-26
- Add `evaluators` for hallucination and context relevancy evaluation

## [0.5.24] - 2024-09-26

- Add `originalText` to `_construct_message_modify_params` and `_construct_message_create_params`. This addition makes
  sure that the `originalText` on the database is populated with the `text`

## [0.5.23] - 2024-09-23

- Add `set_completed_at` as a boolen parameter to the following functions: `modify_user_message`,
  `modify_user_message_async`, `modify_assistant_message`, `modify_assistant_message_async`, `create_assistant_message`
  and `create_assistant_message`. This parameter allows the `completedAt` timestamp on the database to be updated when
  set to True.

## [0.5.22] - 2024-09-17
- Add `LanguageModelToolMessage` as additional `LanguageModelMessage`

## [0.5.21] - 2024-09-16
- Add `tool` as new role to `ChatMessage`, as well as `tool_calls` and `tool_call_id` as additional parameters

## [0.5.20] - 2024-09-16

- `LanguageModelService` now supports complete_util_async that can be called without instantiating the class, currently
  being used in the Hallucination service and evaluation API

## [0.5.19] - 2024-09-11

- `LanguageModelMessage` now supports content as a list of dictionary. Useful when adding image_url content along user
  message.

## [0.5.18] - 2024-09-03
- Adds option to use `metadata_filter` with search.
- Adds `user_metadata`, `tool_parameters` and `metadata_filter` to `EventPayload`.
- Adds `update_debug_info` and `modify_user_message` (and the corresponding `async` variants) to `ChatService`.

## [0.5.17] - 2024-08-30
- Add option to initiate `LanguageModel` with a string.
- Add option to call `LanguageModelService` functions also with a string instead of `LanguageModelName` enum for
  parameter `model_name`.

## [0.5.16] - 2024-08-29
- Fix `ContentService.upload_content` function.

## [0.5.15] - 2024-08-27
- Possibility to specify root directory in `ContentService.download_content`

## [0.5.14] - 2024-08-26
- Add AZURE_GPT_4o_MINI_2024_0718 to language model infos

## [0.5.13] - 2024-08-19
- Added `items` to `LanguageModelToolParameterProperty` schema to add support for parameters with list types.
- Added `returns` to `LanguageModelTool` schema to describe the return types of tool calls.

## [0.5.12] - 2024-08-7
- added `completedAt` datetime to `unique_sdk.Message.modify` and `unique_sdk.Message.modify_async`
- added `original_text` and `language` to `EventUserMessage`

## [0.5.11] - 2024-08-6
- made all domain specific functions and classes directly importable from `unique_toolkit.[DOMAIN_NAME]`
- renamed `RerankerConfig` to `ContentRerankerConfig`
- renamed `get_cosine_similarity` to `calculate_cosine_similarity` and moved it to `unique_toolkit.embedding.utils`
- moved `calculate_tokens` from `unique_toolkit.content.utils` to `unique_toolkit.embedding.utils`
- disabled deprecation warning in `LanguageModel`
- added `additional_parameters` to event
- removed `ChatState` and use `Event` instead

## [0.5.10] - 2024-08-6
- fix content schema

## [0.5.9] - 2024-08-6
- added `created_at` and `updated_at` to content schema

## [0.5.8] - 2024-08-1
- `RerankerConfig` serialization alias added

## [0.5.7] - 2024-07-31

- Replace mocked async service calls with async calls in `unique_sdk`
- Change async methods name from `async_*` to `*_async`
- Remove `chat_only` and `scope_ids` attributes from `ChatState` class
- Replace `AsyncExecutor` by simpler utility function `run_async_tasks_parallel`

## [0.5.6] - 2024-07-30

- Bug fix: `ContentService.search_content_chunks` and it's `async` equivalent now accept `None` as a valid parameter
  value for `scope_ids`.

## [0.5.5] - 2024-07-30
- Added parameters to `ContentService.search_content_chunks` and `ContentService.async_search_content_chunks`
  - `reranker_config` to optinally rerank the search results
  - `search_language` to specify a language for full-text-search

## [0.5.4] - 2024-07-26
- correct ChatMessage schema

## [0.5.3] - 2024-07-25
- downgrade numpy version to ^1.26.4 to be compatible with langchain libraries (require numpy<2.0)

## [0.5.2] - 2024-07-25
- correct event schema

## [0.5.1] - 2024-07-23
- correct documentation

## [0.5.0] - 2024-07-23
### Added
- Added `unique_toolkit.app` module with the following components:
  - `init_logging.py` for initializing the logger.
  - `init_sdk.py` for initializing the SDK with environment variables.
  - `schemas.py` containing the Event schema.
  - `verification.py` for verifying the endpoint secret and constructing the event.

- Added `unique_toolkit.chat` module with the following components:
  - `state.py` containing the `ChatState` class.
  - `service.py` containing the `ChatService` class for managing chat interactions.
  - `schemas.py` containing relevant schemas such as `ChatMessage`.
  - `utils.py` with utility functions for chat interactions.

- Added `unique_toolkit.content` module with the following components:
  - `service.py` containing the `ContentService` class for interacting with content.
  - `schemas.py` containing relevant schemas such as `Content` and `ContentChunk`.
  - `utils.py` with utility functions for manipulating content objects.

- Added `unique_toolkit.embedding` module with the following components:
  - `service.py` containing the `EmbeddingService` class for working with embeddings.
  - `schemas.py` containing relevant schemas such as `Embeddings`.

- Added `unique_toolkit.language_model` module with the following components:
  - `infos.py` containing information on language models deployed on the Unique platform.
  - `service.py` containing the `LanguageModelService` class for interacting with language models.
  - `schemas.py` containing relevant schemas such as `LanguageModelResponse`.
  - `utils.py` with utility functions for parsing language model output.

## [0.0.2] - 2024-07-10
- Initial release of `unique_toolkit`.
