import copy
import logging
import warnings
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Sequence, cast
from uuid import uuid4

if TYPE_CHECKING:
    from unique_toolkit.app.unique_settings import UniqueSettings

import humps
import unique_sdk
from openai.types.chat import ChatCompletionToolChoiceOptionParam
from openai.types.chat.chat_completion_message_param import ChatCompletionMessageParam
from pydantic import BaseModel

from unique_toolkit.chat.schemas import ChatMessage, ChatMessageRole
from unique_toolkit.content.schemas import ContentChunk, ContentReference
from unique_toolkit.language_model.errors import (
    _reraise_as_language_model_call_error,
)
from unique_toolkit.language_model.infos import (
    LanguageModelInfo,
    LanguageModelName,
    ModelCapabilities,
)
from unique_toolkit.language_model.provider_token_count import (
    build_provider_token_count_payload,
)
from unique_toolkit.language_model.reference import (
    add_references_to_message,
)
from unique_toolkit.language_model.schemas import (
    LanguageModelFunction,
    LanguageModelMessages,
    LanguageModelResponse,
    LanguageModelStreamResponse,
    LanguageModelTokenUsage,
    LanguageModelTool,
    LanguageModelToolDescription,
)
from unique_toolkit.language_model.settings import ModelFamily

from .constants import (
    DEFAULT_COMPLETE_TEMPERATURE,
    DEFAULT_COMPLETE_TIMEOUT,
)

logger = logging.getLogger(f"toolkit.language_model.{__name__}")


def _completion_headers(
    chat_id: str | None,
    assistant_id: str | None,
    assistant_message_id: str | None = None,
) -> dict[str, str] | None:
    headers: dict[str, str] = {}
    if chat_id:
        headers["x-chat-id"] = chat_id
    if assistant_id:
        headers["x-assistant-id"] = assistant_id
    if assistant_message_id:
        headers["x-assistant-message-id"] = assistant_message_id
    return headers or None


def complete(
    company_id: str,
    messages: LanguageModelMessages | list[ChatCompletionMessageParam],
    model_name: LanguageModelName | str,
    temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
    timeout: int = DEFAULT_COMPLETE_TIMEOUT,
    tools: list[LanguageModelTool | LanguageModelToolDescription] | None = None,
    other_options: dict[str, Any] | None = None,
    structured_output_model: type[BaseModel] | dict[str, Any] | None = None,
    structured_output_enforce_schema: bool = False,
    user_id: str | None = None,
    chat_id: str | None = None,
    assistant_id: str | None = None,
    assistant_message_id: str | None = None,
) -> LanguageModelResponse:
    """Call the completion endpoint synchronously without streaming the response.

    Args:
    ----
        company_id (str): The company ID associated with the request.
        messages (LanguageModelMessages): The messages to complete.
        model_name (LanguageModelName | str): The model name to use for the completion.
        temperature (float): The temperature setting for the completion. Defaults to 0.
        timeout (int): The timeout value in milliseconds. Defaults to 240_000.
        tools (Optional[list[LanguageModelTool | LanguageModelToolDescription ]]): Optional list of tools to include.
        other_options (Optional[dict]): Additional options to use. Defaults to None.

    Returns:
    -------
        LanguageModelResponse: The response object containing the completed result.

    """
    options, model, messages_dict, _ = _prepare_all_completions_params_util(
        messages=messages,
        model_name=model_name,
        temperature=temperature,
        tools=tools,
        other_options=other_options,
        structured_output_model=structured_output_model,
        structured_output_enforce_schema=structured_output_enforce_schema,
    )

    if not user_id:
        warnings.warn(
            "The user_id parameter is strongly recommended for tracking purposes.",
            DeprecationWarning,
        )

    try:
        headers = _completion_headers(chat_id, assistant_id, assistant_message_id)
        if headers is None:
            response = unique_sdk.ChatCompletion.create(
                company_id=company_id,
                user_id=user_id,
                model=model,  # pyright: ignore[reportArgumentType]
                messages=messages_dict,  # pyright: ignore[reportArgumentType]
                timeout=timeout,
                options=options,
            )
        else:
            response = unique_sdk.ChatCompletion.create(
                company_id=company_id,
                user_id=user_id,
                headers=headers,
                model=model,  # pyright: ignore[reportArgumentType]
                messages=messages_dict,  # pyright: ignore[reportArgumentType]
                timeout=timeout,
                options=options,
            )
        return LanguageModelResponse(**response)
    except Exception as e:
        logger.error(f"Error completing: {e}")
        _reraise_as_language_model_call_error(e)


async def complete_async(
    company_id: str,
    messages: LanguageModelMessages | list[ChatCompletionMessageParam],
    model_name: LanguageModelName | str,
    user_id: str | None = None,
    temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
    timeout: int = DEFAULT_COMPLETE_TIMEOUT,
    tools: list[LanguageModelTool | LanguageModelToolDescription] | None = None,
    other_options: dict[str, Any] | None = None,
    structured_output_model: type[BaseModel] | dict[str, Any] | None = None,
    structured_output_enforce_schema: bool = False,
    chat_id: str | None = None,
    assistant_id: str | None = None,
    assistant_message_id: str | None = None,
) -> LanguageModelResponse:
    """Call the completion endpoint asynchronously without streaming the response.

    This method sends a request to the completion endpoint using the provided messages, model name,
    temperature, timeout, and optional tools. It returns a `LanguageModelResponse` object containing
    the completed result.

    Args:
    ----
        company_id (str): The company ID associated with the request.
        messages (LanguageModelMessages): The messages to complete.
        model_name (LanguageModelName | str): The model name to use for the completion.
        temperature (float): The temperature setting for the completion. Defaults to 0.
        timeout (int): The timeout value in milliseconds for the request. Defaults to 240_000.
        tools (Optional[list[LanguageModelTool | LanguageModelToolDescription ]]): Optional list of tools to include in the request.
        other_options (Optional[dict]): The other options to use. Defaults to None.

    Returns:
    -------
        LanguageModelResponse: The response object containing the completed result.

    Raises:
    ------
        LanguageModelCallError: The API returned the LLM error contract.
        Exception: Any other request failure is logged and re-raised.

    """
    if not user_id:
        warnings.warn(
            "The user_id parameter is strongly recommended for tracking purposes.",
            DeprecationWarning,
        )

    options, model, messages_dict, _ = _prepare_all_completions_params_util(
        messages=messages,
        model_name=model_name,
        temperature=temperature,
        tools=tools,
        other_options=other_options,
        structured_output_model=structured_output_model,
        structured_output_enforce_schema=structured_output_enforce_schema,
    )

    try:
        headers = _completion_headers(chat_id, assistant_id, assistant_message_id)
        if headers is None:
            response = await unique_sdk.ChatCompletion.create_async(
                company_id=company_id,
                user_id=user_id,
                model=model,  # pyright: ignore[reportArgumentType]
                messages=messages_dict,  # pyright: ignore[reportArgumentType]
                timeout=timeout,
                options=options,
            )
        else:
            response = await unique_sdk.ChatCompletion.create_async(
                company_id=company_id,
                user_id=user_id,
                headers=headers,
                model=model,  # pyright: ignore[reportArgumentType]
                messages=messages_dict,  # pyright: ignore[reportArgumentType]
                timeout=timeout,
                options=options,
            )
        return LanguageModelResponse(**response)
    except Exception as e:
        logger.exception(f"Error completing: {e}")
        _reraise_as_language_model_call_error(e)


def _add_tools_to_options(
    options: dict[str, Any],
    tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None,
) -> dict[str, Any]:
    if tools:
        options["tools"] = [
            {
                "type": "function",
                "function": tool.model_dump(exclude_none=True),
            }
            for tool in tools
        ]
    return options


SearchContext = list[unique_sdk.Integrated.SearchResult]


def _to_search_context(
    chunks: list[ContentChunk],
) -> SearchContext | None:
    if not chunks:
        return None
    return [
        unique_sdk.Integrated.SearchResult(  # pyright: ignore[reportCallIssue]
            id=chunk.id,
            chunkId=chunk.chunk_id or "",
            key=chunk.key,
            title=chunk.title,
            url=chunk.url,
            startPage=chunk.start_page,
            endPage=chunk.end_page,
            order=chunk.order,
            object=chunk.object,
            **({"description": chunk.description} if chunk.description else {}),
        )
        for chunk in chunks
    ]


def _add_response_format_to_options(
    options: dict[str, Any],
    structured_output_model: type[BaseModel] | dict[str, Any],
    structured_output_enforce_schema: bool = False,
) -> dict[str, Any]:
    if isinstance(structured_output_model, dict):
        name = structured_output_model.get("title", "DefaultName")
        options["responseFormat"] = {
            "type": "json_schema",
            "json_schema": {
                "name": name,
                "strict": structured_output_enforce_schema,
                "schema": structured_output_model,
            },
        }
        return options

    options["responseFormat"] = {
        "type": "json_schema",
        "json_schema": {
            "name": structured_output_model.__name__,
            "strict": structured_output_enforce_schema,
            "schema": structured_output_model.model_json_schema(),
        },
    }
    return options


def _prepare_completion_params_util(
    messages: LanguageModelMessages,
    model_name: LanguageModelName | str,
    temperature: float,
    tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
    other_options: dict[str, Any] | None = None,
    content_chunks: list[ContentChunk] | None = None,
    structured_output_model: type[BaseModel] | dict[str, Any] | None = None,
    structured_output_enforce_schema: bool = False,
) -> tuple[dict[str, Any], str, dict[str, Any], SearchContext | None]:
    """Prepare common parameters for completion requests.

    Returns
    -------
        tuple containing:
        - options (dict): Combined options including tools and temperature
        - model (str): Resolved model name
        - messages_dict (dict): Processed messages
        - search_context (dict | None): Processed content chunks if provided

    """
    options = _add_tools_to_options({}, tools)

    if structured_output_model:
        options = _add_response_format_to_options(
            options,
            structured_output_model,
            structured_output_enforce_schema,
        )
    options["temperature"] = temperature
    if other_options:
        options.update(other_options)

    model = (
        model_name.value if isinstance(model_name, LanguageModelName) else model_name
    )

    messages_dict = messages.model_dump(
        exclude_none=True,
        by_alias=True,
    )

    search_context = (
        _to_search_context(content_chunks) if content_chunks is not None else None
    )

    return options, model, messages_dict, search_context


def _prepare_openai_completion_params_util(
    model_name: LanguageModelName | str,
    temperature: float,
    tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
    other_options: dict[str, Any] | None = None,
    content_chunks: list[ContentChunk] | None = None,
    structured_output_model: type[BaseModel] | dict[str, Any] | None = None,
    structured_output_enforce_schema: bool = False,
) -> tuple[dict[str, Any], str, SearchContext | None]:
    """Prepare common parameters for completion requests.

    Returns
    -------
        tuple containing:
        - options (dict): Combined options including tools and temperature
        - model (str): Resolved model name
        - messages_dict (dict): Processed messages
        - search_context (dict | None): Processed content chunks if provided

    """
    options = _add_tools_to_options({}, tools)

    if structured_output_model:
        options = _add_response_format_to_options(
            options,
            structured_output_model,
            structured_output_enforce_schema,
        )
    options["temperature"] = temperature
    if other_options:
        options.update(other_options)

    model = (
        model_name.value if isinstance(model_name, LanguageModelName) else model_name
    )

    search_context = (
        _to_search_context(content_chunks) if content_chunks is not None else None
    )

    return options, model, search_context


def __camelize_keys(data):
    """Recursively camelize dictionary keys using humps."""
    if isinstance(data, dict):
        return {humps.camelize(k): __camelize_keys(v) for k, v in data.items()}
    if isinstance(data, list):
        return [__camelize_keys(item) for item in data]
    return data


def _prepare_other_options(
    other_options: dict[str, Any] | None,
    default_options: dict[str, Any],
) -> dict[str, Any]:
    options = default_options
    if other_options is not None:
        options.update(other_options)
    return options


def _translate_max_tokens_option(
    options: dict[str, Any],
    model_info: LanguageModelInfo,
) -> dict[str, Any]:
    """Rename `max_tokens` to `max_completion_tokens` for OpenAI reasoning models.

    OpenAI reasoning models (GPT-5, o-series) reject the deprecated `max_tokens`
    parameter on the Chat Completions API. A caller-supplied
    `max_completion_tokens` always wins; `max_tokens` is dropped in that case.
    """
    if "max_tokens" not in options:
        return options
    if model_info.family != ModelFamily.OPENAI:
        return options
    if ModelCapabilities.REASONING not in model_info.capabilities:
        return options

    max_tokens = options.pop("max_tokens")
    if "max_completion_tokens" not in options:
        options["max_completion_tokens"] = max_tokens
    return options


def _prepare_all_completions_params_util(
    messages: LanguageModelMessages | list[ChatCompletionMessageParam],
    model_name: LanguageModelName | str,
    temperature: float,
    tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
    other_options: dict[str, Any] | None = None,
    content_chunks: list[ContentChunk] | None = None,
    tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
    structured_output_model: type[BaseModel] | dict[str, Any] | None = None,
    structured_output_enforce_schema: bool = False,
) -> tuple[
    dict[str, Any],
    str,
    list[unique_sdk.Integrated.ChatCompletionRequestMessage],
    SearchContext | None,
]:
    model_info = None

    other_options = copy.deepcopy(other_options)

    if tool_choice is not None:
        if other_options is None:
            other_options = {}
        if "toolChoice" not in other_options:
            other_options["toolChoice"] = tool_choice  # Backend expects CamelCase

    if isinstance(model_name, LanguageModelName):
        model_info = LanguageModelInfo.from_name(model_name)
        other_options = _prepare_other_options(
            other_options, model_info.default_options
        )

    if isinstance(messages, LanguageModelMessages):
        options, model, messages_dict, search_context = _prepare_completion_params_util(
            messages=messages,
            model_name=model_name,
            temperature=temperature,
            tools=tools,
            content_chunks=content_chunks,
            other_options=other_options,
            structured_output_model=structured_output_model,
            structured_output_enforce_schema=structured_output_enforce_schema,
        )
    else:
        options, model, search_context = _prepare_openai_completion_params_util(
            model_name=model_name,
            temperature=temperature,
            tools=tools,
            content_chunks=content_chunks,
            other_options=other_options,
            structured_output_model=structured_output_model,
            structured_output_enforce_schema=structured_output_enforce_schema,
        )
        messages_dict = __camelize_keys(messages.copy())

    if model_info is not None:
        reasoning_effort = options.get("reasoning_effort")
        resolved_temp, resolved_effort = model_info.resolve_temp_and_reasoning(
            temperature, reasoning_effort=reasoning_effort
        )
        options["temperature"] = resolved_temp
        if resolved_effort is not None:
            options["reasoning_effort"] = resolved_effort
        elif reasoning_effort is not None:
            options.pop("reasoning_effort", None)
        options = _translate_max_tokens_option(options, model_info)

    (model_info or LanguageModelInfo.from_name(model_name)).drop_unsupported_options(
        options
    )

    integrated_messages = cast(
        "list[unique_sdk.Integrated.ChatCompletionRequestMessage]",
        messages_dict,
    )

    return options, model, integrated_messages, search_context


def complete_with_references(
    company_id: str,
    messages: LanguageModelMessages,
    model_name: LanguageModelName | str,
    user_id: str | None = None,
    content_chunks: list[ContentChunk] | None = None,
    debug_dict: dict[str, Any] = {},
    temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
    timeout: int = DEFAULT_COMPLETE_TIMEOUT,
    tools: list[LanguageModelTool | LanguageModelToolDescription] | None = None,
    start_text: str | None = None,
    other_options: dict[str, Any] | None = None,
    chat_id: str | None = None,
    assistant_id: str | None = None,
    assistant_message_id: str | None = None,
) -> LanguageModelStreamResponse:
    # Use toolkit language model functions for chat completion

    response = complete(
        company_id=company_id,
        user_id=user_id,
        model_name=model_name,
        messages=messages,
        temperature=temperature,
        timeout=timeout,
        tools=tools,
        other_options=other_options,
        chat_id=chat_id,
        assistant_id=assistant_id,
        assistant_message_id=assistant_message_id,
    )

    return _create_language_model_stream_response_with_references(
        response=response,
        content_chunks=content_chunks,
        start_text=start_text,
    )


async def complete_with_references_async(
    company_id: str,
    user_id: str,
    messages: LanguageModelMessages,
    model_name: LanguageModelName | str,
    content_chunks: list[ContentChunk] | None = None,
    debug_dict: dict[str, Any] | None = None,
    temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
    timeout: int = DEFAULT_COMPLETE_TIMEOUT,
    tools: list[LanguageModelTool | LanguageModelToolDescription] | None = None,
    start_text: str | None = None,
    other_options: dict[str, Any] | None = None,
    chat_id: str | None = None,
    assistant_id: str | None = None,
    assistant_message_id: str | None = None,
) -> LanguageModelStreamResponse:
    # Use toolkit language model functions for chat completion
    response = await complete_async(
        company_id=company_id,
        user_id=user_id,
        model_name=model_name,
        messages=messages,
        temperature=temperature,
        timeout=timeout,
        tools=tools,
        other_options=other_options,
        chat_id=chat_id,
        assistant_id=assistant_id,
        assistant_message_id=assistant_message_id,
    )

    return _create_language_model_stream_response_with_references(
        response=response,
        content_chunks=content_chunks,
        start_text=start_text,
    )


def _create_language_model_stream_response_with_references(
    response: LanguageModelResponse,
    content_chunks: list[ContentChunk] | None = None,
    start_text: str | None = None,
):
    content = response.choices[0].message.content
    content_chunks = content_chunks or []

    if content is None:
        raise ValueError("Content is None, which is not supported")
    if isinstance(content, list):
        raise ValueError("Content is a list, which is not supported")
    content = start_text or "" + str(content)

    message = ChatMessage(
        id="msg_unknown",
        text=copy.deepcopy(content),
        role=ChatMessageRole.ASSISTANT,
        created_at=datetime.now(UTC),
        chat_id="chat_unknown",
    )

    message, __ = add_references_to_message(
        message=message,
        search_context=content_chunks,
    )

    stream_response_message = ChatMessage(
        id="stream_unknown",
        previous_message_id=None,
        role=ChatMessageRole.ASSISTANT,
        text=message.content or "",
        original_text=content,
        chat_id="stream_unknown",
        references=[
            ContentReference(**u.model_dump()) for u in message.references or []
        ],
    )

    tool_calls = [r.function for r in response.choices[0].message.tool_calls or []]
    tool_calls = tool_calls if len(tool_calls) > 0 else None

    return LanguageModelStreamResponse(
        message=stream_response_message,
        tool_calls=tool_calls,
    )


async def stream_complete_with_references_openai(
    messages: list[ChatCompletionMessageParam] | LanguageModelMessages,
    model_name: LanguageModelName | str,
    content_chunks: list[ContentChunk] | None = None,
    temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
    start_text: str | None = None,
    tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
    tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
    unique_settings: "UniqueSettings | None" = None,  # noqa: F821
    message_id: str | None = None,
) -> LanguageModelStreamResponse:
    """Stream a chat completion via the OpenAI proxy, apply reference injection, and return a LanguageModelStreamResponse."""
    from unique_toolkit.framework_utilities.openai.client import (
        get_async_openai_client,
    )
    from unique_toolkit.language_model.stream_transform import (
        ReferenceInjectionTransform,
        TextTransformPipeline,
    )

    # prepare variables
    client = get_async_openai_client(unique_settings=unique_settings)
    model_name_: str = (
        model_name.value if isinstance(model_name, LanguageModelName) else model_name
    )
    messages_: list[ChatCompletionMessageParam] = (
        messages.model_dump(
            exclude_none=True,
            by_alias=False,
        )
        if isinstance(messages, LanguageModelMessages)
        else list(messages)
    )
    tools_ = (
        []
        if tools is None
        else [
            tool.to_openai(mode="completions")
            if isinstance(tool, LanguageModelToolDescription)
            else {"type": "function", "function": tool.model_dump(exclude_none=True)}
            for tool in tools
        ]
    )

    # pipeline
    pipeline = TextTransformPipeline()
    # pipeline.add(NormalizationTransform()) # no-op for now
    pipeline.add(
        ReferenceInjectionTransform(
            content_chunks=content_chunks or [], model=model_name_
        )
    )

    stream_kwargs: dict[str, Any] = {
        "messages": messages_,
        "model": model_name_,
        "temperature": temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tool_choice is not None:
        stream_kwargs["tool_choice"] = tool_choice
    if tools_:
        stream_kwargs["tools"] = tools_
    LanguageModelInfo.from_name(model_name_).drop_unsupported_options(stream_kwargs)

    full_text: str = start_text or ""
    tool_calls_fragments: dict[int, dict[str, Any]] = {}
    usage: LanguageModelTokenUsage | None = None
    try:
        stream = await client.chat.completions.create(**stream_kwargs)
        async with stream:
            async for chunk in stream:
                # stream_options.include_usage sends one terminal chunk with the
                # final cumulative totals, not a per-chunk delta -- overwrite, don't sum.
                if chunk.usage is not None:
                    usage = LanguageModelTokenUsage.model_validate(chunk.usage)
                if not chunk.choices:
                    continue
                choice_ = chunk.choices[0]
                # text
                delta_ = choice_.delta
                if delta_.content is not None:
                    full_text += delta_.content
                    pipeline.feed_delta(delta_.content)  # does nothing right now
                # tools
                for tool_call in delta_.tool_calls or []:
                    idx_ = tool_call.index
                    if idx_ not in tool_calls_fragments.keys():
                        tool_calls_fragments[idx_] = {
                            "id": tool_call.id or "",
                            "name": "",
                            "arguments": "",
                        }
                    if tool_call.function is not None:
                        tool_calls_fragments[idx_]["name"] += (
                            tool_call.function.name or ""
                        )
                        tool_calls_fragments[idx_]["arguments"] += (
                            tool_call.function.arguments or ""
                        )
        # run on full text
        text_, references_ = pipeline.run(full_text)
        # construct tool calls
        tool_calls_list = None
        if len(tool_calls_fragments) > 0:
            tool_calls_list = [
                LanguageModelFunction(
                    id=tool_call["id"],
                    name=tool_call["name"],
                    arguments=tool_call["arguments"] or None,
                )
                for tool_call in tool_calls_fragments.values()
            ]

        return LanguageModelStreamResponse(
            message=ChatMessage(
                id=message_id or uuid4().hex,
                chat_id="",
                previous_message_id=None,
                role=ChatMessageRole.ASSISTANT,
                text=text_,
                original_text=full_text,
                references=references_,
            ),
            tool_calls=tool_calls_list,
            usage=usage,
        )
    except Exception as e:
        logger.error("Error streaming completion (model=%s): %s", model_name_, e)
        raise


async def count_tokens_with_provider_async(
    *,
    company_id: str,
    user_id: str,
    messages: LanguageModelMessages | list[ChatCompletionMessageParam],
    model_name: LanguageModelName | str,
    temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
    tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
    other_options: dict[str, Any] | None = None,
) -> int:
    """Count the completion payload with LiteLLM's provider-backed counter."""
    options, model, messages_dict, _ = _prepare_all_completions_params_util(
        messages=messages,
        model_name=model_name,
        temperature=temperature,
        tools=tools,
        other_options=other_options,
    )
    raw_tools = options.get("tools")
    payload = build_provider_token_count_payload(
        model=model,
        messages=messages_dict,
        tools=raw_tools if isinstance(raw_tools, list) else None,
    )
    response = await unique_sdk.Integrated.count_tokens_async(
        user_id=user_id,
        company_id=company_id,
        **payload,
    )
    return response["input_tokens"]
