"""Unit tests for ChatService.from_settings."""

from unittest.mock import AsyncMock, patch

import pytest
from pydantic import SecretStr

from unique_toolkit.app.unique_settings import (
    AuthContext,
    ChatContext,
    UniqueContext,
)
from unique_toolkit.chat.cancellation import CancellationWatcher
from unique_toolkit.services.chat_service import ChatService

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def auth() -> AuthContext:
    return AuthContext(user_id=SecretStr("user-1"), company_id=SecretStr("company-1"))


@pytest.fixture
def chat() -> ChatContext:
    return ChatContext(
        chat_id="chat-1",
        assistant_id="assistant-1",
        last_assistant_message_id="amsg-1",
        last_user_message_id="umsg-1",
        last_user_message_text="",
    )


@pytest.fixture
def context(auth: AuthContext, chat: ChatContext) -> UniqueContext:
    return UniqueContext(auth=auth, chat=chat)


@pytest.fixture
def auth_only_context(auth: AuthContext) -> UniqueContext:
    return UniqueContext(auth=auth)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestChatServiceFromContext:
    @pytest.mark.ai
    def test_from_context__returns_chat_service_instance(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify that from_settings returns a ChatService instance.
        Why this matters: Callers depend on receiving the correct type to access chat methods.
        Setup summary: Full context; assert isinstance check.
        """
        svc = ChatService.from_context(context)
        assert isinstance(svc, ChatService)

    @pytest.mark.ai
    def test_from_context__sets_company_id__from_auth(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _company_id is extracted from the auth context.
        Why this matters: Wrong company_id would route API calls to the wrong tenant.
        Setup summary: Auth with company-1; assert _company_id == "company-1".
        """
        svc = ChatService.from_context(context)
        assert svc._company_id == "company-1"

    @pytest.mark.ai
    def test_from_context__sets_user_id__from_auth(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _user_id is extracted from the auth context.
        Why this matters: Wrong user_id would attribute messages to the wrong user.
        Setup summary: Auth with user-1; assert _user_id == "user-1".
        """
        svc = ChatService.from_context(context)
        assert svc._user_id == "user-1"

    @pytest.mark.ai
    def test_from_context__sets_chat_id__from_chat_context(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _chat_id is taken from the chat context.
        Why this matters: All message operations are scoped to the chat_id.
        Setup summary: Chat with chat_id="chat-1"; assert _chat_id matches.
        """
        svc = ChatService.from_context(context)
        assert svc._chat_id == "chat-1"

    @pytest.mark.ai
    def test_from_context__sets_assistant_id__from_chat_context(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _assistant_id is taken from the chat context.
        Why this matters: Incorrect assistant_id silently sends replies to the wrong assistant.
        Setup summary: Chat with assistant_id="assistant-1"; assert _assistant_id matches.
        """
        svc = ChatService.from_context(context)
        assert svc._assistant_id == "assistant-1"

    @pytest.mark.ai
    def test_from_context__sets_assistant_message_id__from_last_assistant_message_id(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _assistant_message_id maps to last_assistant_message_id.
        Why this matters: Message edits use this id; a wrong value corrupts the reply thread.
        Setup summary: Chat with last_assistant_message_id="amsg-1"; assert _assistant_message_id matches.
        """
        svc = ChatService.from_context(context)
        assert svc._assistant_message_id == "amsg-1"

    @pytest.mark.ai
    def test_from_context__sets_user_message_id__from_chat_context(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _user_message_id is taken from the chat context.
        Why this matters: Needed to retrieve and update the triggering user message.
        Setup summary: Chat with last_user_message_id="umsg-1"; assert _user_message_id matches.
        """
        svc = ChatService.from_context(context)
        assert svc._user_message_id == "umsg-1"

    @pytest.mark.ai
    def test_from_context__sets_user_message_text__to_empty_string(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _user_message_text is initialised to an empty string.
        Why this matters: Context-based construction has no event to pull text from; callers must not see stale data.
        Setup summary: Full context; assert _user_message_text == "".
        """
        svc = ChatService.from_context(context)
        assert svc._user_message_text == ""

    @pytest.mark.ai
    def test_from_context__event_is_none(self, context: UniqueContext) -> None:
        """
        Purpose: Verify _event is None when constructed from a context (not an event).
        Why this matters: The deprecated event property must not leak a stale event object.
        Setup summary: Full context; assert _event is None.
        """
        svc = ChatService.from_context(context)
        assert svc._event is None

    @pytest.mark.ai
    def test_from_context__cancellation_watcher_is_initialized(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify the CancellationWatcher is set up by from_settings.
        Why this matters: Missing watcher means cancellation checks silently do nothing.
        Setup summary: Full context; assert _cancellation_watcher is a CancellationWatcher.
        """
        svc = ChatService.from_context(context)
        assert isinstance(svc._cancellation_watcher, CancellationWatcher)

    @pytest.mark.ai
    def test_from_context__content_scope_falls_back_to_chat_id__when_no_parent(
        self, context: UniqueContext
    ) -> None:
        """
        Purpose: Verify _content_scope_chat_id defaults to chat_id when parent_chat_id is absent.
        Why this matters: Content search must still work in a non-subagent scenario.
        Setup summary: Chat with no parent_chat_id; assert _content_scope_chat_id == chat_id.
        """
        svc = ChatService.from_context(context)
        assert svc._content_scope_chat_id == "chat-1"

    @pytest.mark.ai
    def test_from_context__content_scope_uses_parent_chat_id__when_set(
        self, auth: AuthContext
    ) -> None:
        """
        Purpose: Verify _content_scope_chat_id is set to parent_chat_id in subagent scenarios.
        Why this matters: Subagents must search the parent session's uploaded files, not their own.
        Setup summary: Chat with parent_chat_id="parent-99"; assert _content_scope_chat_id == "parent-99".
        """
        chat_with_parent = ChatContext(
            chat_id="chat-1",
            assistant_id="assistant-1",
            last_assistant_message_id="amsg-1",
            last_user_message_id="umsg-1",
            last_user_message_text="",
            parent_chat_id="parent-99",
        )
        svc = ChatService.from_context(UniqueContext(auth=auth, chat=chat_with_parent))
        assert svc._content_scope_chat_id == "parent-99"

    @pytest.mark.ai
    def test_from_context__raises_value_error__when_chat_is_none(
        self, auth_only_context: UniqueContext
    ) -> None:
        """
        Purpose: Verify a clear ValueError is raised when no chat context is provided.
        Why this matters: ChatService cannot function without chat ids; a silent failure would be hard to debug.
        Setup summary: Auth-only context (chat=None); assert ValueError.
        """
        with pytest.raises(ValueError, match="context.chat is None"):
            ChatService.from_context(auth_only_context)

    @pytest.mark.ai
    def test_from_context__raises_value_error__when_user_message_id_is_none(
        self, auth: AuthContext
    ) -> None:
        """
        Purpose: Verify a clear ValueError is raised when last_user_message_id is missing.
        Why this matters: Without a user_message_id the service cannot reference the triggering message.
        Setup summary: Chat without last_user_message_id set; assert ValueError.
        """
        chat_no_user_msg = ChatContext(
            chat_id="chat-1",
            assistant_id="assistant-1",
            last_assistant_message_id="amsg-1",
        )
        with pytest.raises(ValueError):
            ChatService.from_context(UniqueContext(auth=auth, chat=chat_no_user_msg))


class TestAssistantMessageIdRetargeting:
    @pytest.mark.ai
    @patch(
        "unique_toolkit.services.chat_service.create_message_async",
        new_callable=AsyncMock,
    )
    @pytest.mark.asyncio
    async def test_create_assistant_message_async__retargets_cancellation_watcher(
        self,
        mock_create_message_async: AsyncMock,
        context: UniqueContext,
    ) -> None:
        from unique_toolkit.chat.schemas import ChatMessage, ChatMessageRole

        mock_create_message_async.return_value = ChatMessage(
            id="segment-2",
            role=ChatMessageRole.ASSISTANT,
            content="",
            chat_id="chat-1",
        )
        svc = ChatService.from_context(context)

        await svc.create_assistant_message_async(content="")

        assert svc._assistant_message_id == "segment-2"
        assert svc._cancellation_watcher.assistant_message_id == "segment-2"


class TestFilterImagesAndDocuments:
    @pytest.mark.ai
    def test_filter_images_and_documents__classifies_email_uploads_as_documents(
        self,
    ) -> None:
        """
        Purpose: Verify chat uploads are split into images and documents without
        an extension allowlist.
        Why this matters: The platform stores types outside the old MIME catalog.
        Dropping them here made the orchestrator report that no file was attached.
        Setup summary: Run the static filter over a mixed content list and
        compare the resulting keys.
        """
        from unique_toolkit.content.schemas import Content

        contents = [
            Content(id="cont_pdf", key="report.pdf"),
            Content(id="cont_docx", key="contract.docx"),
            Content(id="cont_txt", key="notes.txt"),
            Content(id="cont_msg", key="mail.msg"),
            Content(id="cont_eml", key="mail.eml"),
            Content(id="cont_webm", key="clip.webm"),
            Content(id="cont_png", key="photo.png"),
            Content(id="cont_exe", key="run.exe"),
        ]

        images, documents = ChatService._filter_images_and_documents(contents)

        assert [c.key for c in documents] == [
            "report.pdf",
            "contract.docx",
            "notes.txt",
            "mail.msg",
            "mail.eml",
            "clip.webm",
            "run.exe",
        ]
        assert [c.key for c in images] == ["photo.png"]

    @pytest.mark.ai
    @patch(
        "unique_toolkit.services.chat_service.search_contents_async",
        new_callable=AsyncMock,
    )
    @pytest.mark.asyncio
    async def test_download_chat_images_and_documents_async__keeps_msg_upload(
        self,
        mock_search_contents_async: AsyncMock,
        context: UniqueContext,
    ) -> None:
        """
        Purpose: Verify the async chat-upload discovery path surfaces an
        ingested `.msg` as an uploaded document.
        Why this matters: UN-24575 — this is the exact call UniqueAI's builder
        uses to decide whether UploadedSearch is registered/forced.
        Setup summary: Stub the content search to return one `.msg`; assert it
        comes back in the documents list and not in images.
        """
        from unique_toolkit.content.schemas import Content

        msg_content = Content(
            id="cont_msg",
            key="mail.msg",
            mime_type="application/vnd.ms-outlook",
            applied_ingestion_config={"uniqueIngestionMode": "INGESTION"},
        )
        mock_search_contents_async.return_value = [msg_content]
        svc = ChatService.from_context(context)

        images, documents = await svc.download_chat_images_and_documents_async()

        assert documents == [msg_content]
        assert images == []
        assert documents[0].is_ingested()

    @pytest.mark.ai
    @patch(
        "unique_toolkit.services.chat_service.search_contents_async",
        new_callable=AsyncMock,
    )
    @pytest.mark.asyncio
    async def test_download_chat_images_and_documents_async__without_ids_filters_by_chat_owner(
        self,
        mock_search_contents_async: AsyncMock,
        context: UniqueContext,
    ) -> None:
        """
        Purpose: Verify that without content ids the search only matches
        contents owned by the content-scope chat.
        Why this matters: Chats without a project must keep the previous query.
        Setup summary: Call without content_ids; assert the where filter.
        """
        mock_search_contents_async.return_value = []
        svc = ChatService.from_context(context)

        await svc.download_chat_images_and_documents_async()

        where = mock_search_contents_async.await_args.kwargs["where"]
        assert where == {"ownerId": {"equals": svc._content_scope_chat_id}}

    @pytest.mark.ai
    @patch(
        "unique_toolkit.services.chat_service.search_contents_async",
        new_callable=AsyncMock,
    )
    @pytest.mark.asyncio
    async def test_download_chat_images_and_documents_async__with_ids_includes_project_uploads(
        self,
        mock_search_contents_async: AsyncMock,
        context: UniqueContext,
    ) -> None:
        """
        Purpose: Verify that content ids are OR-ed with the chat-owner filter
        and that the returned project uploads are split into images and documents.
        Why this matters: UN-30950 — project uploads are owned by the project's
        scope, so the chat-owner filter alone never returns them.
        Setup summary: Pass two ids; stub the search to return a scope-owned
        PDF and PNG; assert the where filter and the split.
        """
        from unique_toolkit.content.schemas import Content

        pdf = Content(id="cont_pdf", key="project.pdf")
        png = Content(id="cont_png", key="diagram.png")
        mock_search_contents_async.return_value = [pdf, png]
        svc = ChatService.from_context(context)

        images, documents = await svc.download_chat_images_and_documents_async(
            content_ids=["cont_pdf", "cont_png"]
        )

        where = mock_search_contents_async.await_args.kwargs["where"]
        assert where == {
            "OR": [
                {"ownerId": {"equals": svc._content_scope_chat_id}},
                {"id": {"in": ["cont_pdf", "cont_png"]}},
            ]
        }
        assert documents == [pdf]
        assert images == [png]
