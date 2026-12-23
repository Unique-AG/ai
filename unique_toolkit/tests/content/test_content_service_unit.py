import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import ANY, AsyncMock, Mock, patch

import pytest
import unique_sdk

from tests.test_obj_factory import get_event_obj
from unique_toolkit.app.schemas import (
    BaseEvent,
    Event,
    EventAssistantMessage,
    EventName,
    EventPayload,
    EventUserMessage,
)
from unique_toolkit.content.schemas import (
    Content,
    ContentChunk,
    ContentSearchType,
)
from unique_toolkit.content.service import ContentService


class TestContentServiceUnit:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.event = get_event_obj(
            user_id="test_user",
            company_id="test_company",
            assistant_id="test_assistant",
            chat_id="test_chat",
            metadata_filter={
                "path": ["key"],
                "operator": "equals",
                "value": "test_key",
            },
        )
        self.service = ContentService(self.event)

    def test_search_content_chunks(self):
        with patch.object(unique_sdk.Search, "create") as mock_create:
            mock_create.return_value = [
                {
                    "id": "1",
                    "text": "Test chunk",
                    "startPage": 1,
                    "endPage": 1,
                    "order": 1,
                }
            ]

            result = self.service.search_content_chunks(
                search_string="test",
                search_type=ContentSearchType.COMBINED,
                limit=10,
                scope_ids=["scope1", "scope2"],
            )

            assert isinstance(result, list)
            assert all(isinstance(chunk, ContentChunk) for chunk in result)
            assert len(result) == 1
            assert result[0].id == "1"
            assert result[0].text == "Test chunk"

            mock_create.assert_called_once_with(
                user_id="test_user",
                company_id="test_company",
                chatId="test_chat",
                searchString="test",
                searchType="COMBINED",
                scopeIds=["scope1", "scope2"],
                limit=10,
                reranker=None,
                language="english",
                chatOnly=None,
                metaDataFilter={
                    "path": ["key"],
                    "operator": "equals",
                    "value": "test_key",
                },
                contentIds=None,
                scoreThreshold=None,
                mergeStrategy=None,
                includeScores=None,
            )

    def test_search_contents(self):
        with patch.object(unique_sdk.Content, "search") as mock_search:
            mock_search.return_value = [
                {
                    "id": "1",
                    "key": "test_key",
                    "title": "Test Content",
                    "url": "http://test.com",
                    "chunks": [
                        {
                            "id": "chunk1",
                            "text": "Test chunk",
                            "startPage": 1,
                            "endPage": 1,
                            "order": 1,
                        }
                    ],
                    "createdAt": "2021-01-01T00:00:00Z",
                    "updatedAt": "2021-01-01T00:00:00Z",
                }
            ]

            result = self.service.search_contents(where={"key": "test_key"})

            assert isinstance(result, list)
            assert all(isinstance(content, Content) for content in result)
            assert len(result) == 1
            assert result[0].id == "1"
            assert result[0].key == "test_key"
            assert len(result[0].chunks) == 1
            assert result[0].chunks[0].id == "1"
            assert result[0].chunks[0].chunk_id == "chunk1"

            mock_search.assert_called_once_with(
                user_id="test_user",
                company_id="test_company",
                chatId="test_chat",
                where={"key": "test_key"},
                includeFailedContent=False,
            )

    def test_error_handling_search_content_chunks(self):
        with patch.object(
            unique_sdk.Search, "create", side_effect=Exception("API Error")
        ):
            with pytest.raises(Exception, match="API Error"):
                self.service.search_content_chunks(
                    "test", ContentSearchType.COMBINED, 10
                )

    def test_error_handling_search_contents(self):
        with patch.object(
            unique_sdk.Content, "search", side_effect=Exception("API Error")
        ):
            with pytest.raises(Exception, match="API Error"):
                self.service.search_contents({"key": "test_key"})

    @pytest.mark.asyncio
    async def test_search_content_chunks_async(self):
        with patch.object(unique_sdk.Search, "create_async") as mock_create:
            mock_create.return_value = [
                {
                    "id": "1",
                    "text": "Test chunk",
                    "startPage": 1,
                    "endPage": 1,
                    "order": 1,
                }
            ]

            result = await self.service.search_content_chunks_async(
                search_string="test",
                search_type=ContentSearchType.COMBINED,
                limit=10,
                scope_ids=["scope1", "scope2"],
            )

            assert isinstance(result, list)
            assert all(isinstance(chunk, ContentChunk) for chunk in result)
            assert len(result) == 1
            assert result[0].id == "1"
            assert result[0].text == "Test chunk"

            mock_create.assert_called_once_with(
                user_id="test_user",
                company_id="test_company",
                chatId="test_chat",
                searchString="test",
                searchType="COMBINED",
                scopeIds=["scope1", "scope2"],
                limit=10,
                reranker=None,
                language="english",
                chatOnly=None,
                metaDataFilter={
                    "path": ["key"],
                    "operator": "equals",
                    "value": "test_key",
                },
                contentIds=None,
                scoreThreshold=None,
                mergeStrategy=None,
                includeScores=None,
            )

    @pytest.mark.asyncio
    async def test_search_contents_async(self):
        with patch.object(unique_sdk.Content, "search_async") as mock_search:
            mock_search.return_value = [
                {
                    "id": "1",
                    "key": "test_key",
                    "title": "Test Content",
                    "url": "http://test.com",
                    "chunks": [
                        {
                            "id": "chunk1",
                            "text": "Test chunk",
                            "startPage": 1,
                            "endPage": 1,
                            "order": 1,
                        }
                    ],
                    "createdAt": "2021-01-01T00:00:00Z",
                    "updatedAt": "2021-01-01T00:00:00Z",
                }
            ]

            result = await self.service.search_contents_async(where={"key": "test_key"})

            assert isinstance(result, list)
            assert all(isinstance(content, Content) for content in result)
            assert len(result) == 1
            assert result[0].id == "1"
            assert result[0].key == "test_key"
            assert len(result[0].chunks) == 1
            assert result[0].chunks[0].id == "1"
            assert result[0].chunks[0].chunk_id == "chunk1"

            mock_search.assert_called_once_with(
                user_id="test_user",
                chatId="test_chat",
                company_id="test_company",
                where={"key": "test_key"},
                includeFailedContent=False,
            )

    @pytest.mark.asyncio
    async def test_error_handling_search_content_chunks_async(self):
        with patch.object(
            unique_sdk.Search, "create_async", side_effect=Exception("API Error")
        ):
            with pytest.raises(Exception, match="API Error"):
                await self.service.search_content_chunks_async(
                    "test", ContentSearchType.COMBINED, 10
                )

    def test_error_handling_incommensurate_use_of_chat_id_and_chat_only_sync(self):
        with pytest.raises(ValueError):
            # This should raise an exception due to invalid search type
            self.service._chat_id = None
            self.service.search_content_chunks(
                search_string="test",
                search_type=ContentSearchType.COMBINED,
                limit=10,
                chat_only=True,
                scope_ids=[""],
            )

    @pytest.mark.asyncio
    async def test_error_handling_incommensurate_use_of_chat_id_and_chat_only_async(
        self,
    ):
        self.service._chat_id = None
        with pytest.raises(ValueError):
            # This should raise an exception due to invalid search type
            await self.service.search_content_chunks_async(
                search_string="test",
                search_type=ContentSearchType.COMBINED,
                limit=10,
                chat_only=True,
                scope_ids=[""],
            )

    @patch("requests.put")
    def test_upload_content(self, mock_put):
        with patch.object(unique_sdk.Content, "upsert") as mock_upsert:
            mock_upsert.return_value = {
                "id": "test_content_id",
                "key": "test.txt",
                "title": "test.txt",
                "mimeType": "text/plain",
                "byteSize": 100,
                "writeUrl": "http://test-write-url.com",
                "readUrl": "http://test-read-url.com",
            }
            # Create a temporary file for testing
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                temp_file.write(b"Test content")
                temp_content_path = temp_file.name

            ingestion_config = {
                "chunkStrategy": "default",
                "uniqueIngestionMode": "standard",
            }
            metadata = {
                "folderIdPath": "uniquepathid://scope_id",
            }

            mock_upsert.side_effect = [
                {
                    "id": "test_content_id",
                    "key": "test.txt",
                    "title": "test.txt",
                    "mimeType": "text/plain",
                    "byteSize": 100,
                    "writeUrl": "http://test-write-url.com",
                    "readUrl": "http://test-read-url.com",
                },
                {
                    "id": "test_content_id",
                    "key": "test.txt",
                    "title": "test.txt",
                    "mimeType": "text/plain",
                    "byteSize": 100,
                    "writeUrl": "http://test-write-url.com",
                    "readUrl": "http://test-read-url.com",
                    "ingestionConfig": ingestion_config,
                    "metadata": {
                        "folderIdPath": "uniquepathid://scope_id",
                    },
                },
            ]

            result = self.service.upload_content(
                path_to_content=temp_content_path,
                content_name="test.txt",
                mime_type="text/plain",
                scope_id="test_scope",
                ingestion_config=ingestion_config,
                metadata=metadata,
            )

            assert isinstance(result, Content)
            assert result.id == "test_content_id"
            assert result.write_url == "http://test-write-url.com"
            assert result.read_url == "http://test-read-url.com"

            mock_put.assert_called_once_with(
                url="http://test-write-url.com",
                data=ANY,
                headers={
                    "X-Ms-Blob-Content-Type": "text/plain",
                    "X-Ms-Blob-Type": "BlockBlob",
                },
            )

            # Clean up the temporary file
            os.unlink(temp_content_path)

    @patch("requests.put")
    def test_upload_content_from_bytes(self, mock_put):
        with patch.object(unique_sdk.Content, "upsert") as mock_upsert:
            mock_upsert.return_value = {
                "id": "test_content_id",
                "key": "test.txt",
                "title": "test.txt",
                "mimeType": "text/plain",
                "byteSize": 100,
                "writeUrl": "http://test-write-url.com",
                "readUrl": "http://test-read-url.com",
            }
            # Create a temporary file for testing
            content = b"Test content"

            ingestion_config = {
                "chunkStrategy": "default",
                "uniqueIngestionMode": "standard",
            }

            metadata = {
                "folderIdPath": "uniquepathid://scope_id",
            }

            mock_upsert.side_effect = [
                {
                    "id": "test_content_id",
                    "key": "test.txt",
                    "title": "test.txt",
                    "mimeType": "text/plain",
                    "byteSize": 100,
                    "writeUrl": "http://test-write-url.com",
                    "readUrl": "http://test-read-url.com",
                },
                {
                    "id": "test_content_id",
                    "key": "test.txt",
                    "title": "test.txt",
                    "mimeType": "text/plain",
                    "byteSize": 100,
                    "writeUrl": "http://test-write-url.com",
                    "readUrl": "http://test-read-url.com",
                    "ingestionConfig": ingestion_config,
                    "metadata": {
                        "folderIdPath": "uniquepathid://scope_id",
                    },
                },
            ]

            result = self.service.upload_content_from_bytes(
                content=content,
                content_name="test.txt",
                mime_type="text/plain",
                scope_id="test_scope",
                ingestion_config=ingestion_config,
                metadata=metadata,
            )

            assert isinstance(result, Content)
            assert result.id == "test_content_id"
            assert result.write_url == "http://test-write-url.com"
            assert result.read_url == "http://test-read-url.com"

            mock_put.assert_called_once_with(
                url="http://test-write-url.com",
                data=ANY,
                headers={
                    "X-Ms-Blob-Content-Type": "text/plain",
                    "X-Ms-Blob-Type": "BlockBlob",
                },
            )

    @patch("requests.put")
    def test_upload_with_skip_ingestion_content(self, mock_put):
        with patch.object(unique_sdk.Content, "upsert") as mock_upsert:
            # Create a temporary file for testing
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                temp_file.write(b"Test content")
                temp_content_path = temp_file.name
                temp_file_size = temp_file.tell()

            mock_upsert.side_effect = [
                {
                    "id": "test_content_id",
                    "key": "test.txt",
                    "title": "test.txt",
                    "mimeType": "text/plain",
                    "byteSize": temp_file_size,
                    "writeUrl": "http://test-write-url.com",
                    "readUrl": "http://test-read-url.com",
                },
                {
                    "id": "test_content_id",
                    "key": "test.txt",
                    "title": "test.txt",
                    "mimeType": "text/plain",
                    "byteSize": temp_file_size,
                    "writeUrl": "http://test-write-url.com",
                    "readUrl": "http://test-read-url.com",
                    "ingestionConfig": {
                        "chunkStrategy": "default",
                        "uniqueIngestionMode": "SKIP_INGESTION",
                    },
                },
            ]

            ingestion_config = {
                "chunkStrategy": "default",
            }

            result = self.service.upload_content(
                path_to_content=temp_content_path,
                content_name="test.txt",
                mime_type="text/plain",
                scope_id="test_scope",
                skip_ingestion=True,
                ingestion_config=ingestion_config,
            )

            assert isinstance(result, Content)
            assert result.id == "test_content_id"
            assert result.write_url == "http://test-write-url.com"
            assert result.read_url == "http://test-read-url.com"

            # First upsert call
            first_upsert_call = mock_upsert.call_args_list[0]
            assert first_upsert_call[1]["user_id"] == "test_user"
            assert first_upsert_call[1]["company_id"] == "test_company"
            assert first_upsert_call[1]["input"] == {
                "key": "test.txt",
                "title": "test.txt",
                "mimeType": "text/plain",
            }
            assert first_upsert_call[1]["scopeId"] == "test_scope"

            # PUT call check
            mock_put.assert_called_once_with(
                url="http://test-write-url.com",
                data=ANY,
                headers={
                    "X-Ms-Blob-Content-Type": "text/plain",
                    "X-Ms-Blob-Type": "BlockBlob",
                },
            )

            # Second upsert call
            second_upsert_call = mock_upsert.call_args_list[1]
            assert second_upsert_call[1]["user_id"] == "test_user"
            assert second_upsert_call[1]["company_id"] == "test_company"
            assert second_upsert_call[1]["input"] == {
                "key": "test.txt",
                "title": "test.txt",
                "mimeType": "text/plain",
                "byteSize": temp_file_size,
                "ingestionConfig": {
                    "chunkStrategy": "default",
                    "uniqueIngestionMode": "SKIP_INGESTION",
                },
                "metadata": None,
            }
            assert second_upsert_call[1]["fileUrl"] == "http://test-read-url.com"
            assert second_upsert_call[1]["scopeId"] == "test_scope"

            # Clean up the temporary file
            os.unlink(temp_content_path)

    @patch("requests.get")
    def test_download_content(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b"Test content"
        mock_get.return_value = mock_response

        result = self.service.download_content(
            content_id="test_content_id",
            content_name="test.txt",
            chat_id="test_chat_id",
        )

        assert isinstance(result, Path)
        assert result.exists()
        assert result.name == "test.txt"
        assert result.read_bytes() == b"Test content"

        # Clean up the temporary file
        result.unlink()
        result.parent.rmdir()

    @patch("requests.get")
    def test_download_content_to_memory(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b"Test content"
        mock_get.return_value = mock_response

        result = self.service.download_content_to_bytes(
            content_id="test_content_id",
            chat_id="test_chat_id",
        )

        assert isinstance(result, bytes)
        assert result == b"Test content"

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_download_content_to_bytes_async__returns_bytes__with_explicit_chat_id(
        self,
    ) -> None:
        """
        Purpose: Verify async download delegates to the function layer with explicit chat_id.
        Why this matters: Ensures the service correctly forwards user-supplied chat_id.
        Setup summary: Mock download function, call service with explicit chat_id, assert delegation args.
        """
        with patch(
            "unique_toolkit.content.service.download_content_to_bytes_async"
        ) as mock_download:
            # Arrange
            mock_download.return_value = b"Test content"

            # Act
            result = await self.service.download_content_to_bytes_async(
                content_id="test_content_id",
                chat_id="test_chat_id",
            )

            # Assert
            assert isinstance(result, bytes)
            assert result == b"Test content"
            mock_download.assert_called_once_with(
                user_id="test_user",
                company_id="test_company",
                content_id="test_content_id",
                chat_id="test_chat_id",
                timeout=None,
            )

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_download_content_to_bytes_async__uses_default_chat_id__when_no_chat_id_provided(
        self,
    ) -> None:
        """
        Purpose: Verify async download falls back to the event's chat_id when none is provided.
        Why this matters: Prevents None chat_id from breaking downstream API calls.
        Setup summary: Mock download function, call service without chat_id, assert event chat_id used.
        """
        with patch(
            "unique_toolkit.content.service.download_content_to_bytes_async"
        ) as mock_download:
            # Arrange
            mock_download.return_value = b"Test content"

            # Act
            result = await self.service.download_content_to_bytes_async(
                content_id="test_content_id",
            )

            # Assert
            assert isinstance(result, bytes)
            assert result == b"Test content"
            mock_download.assert_called_once_with(
                user_id="test_user",
                company_id="test_company",
                content_id="test_content_id",
                chat_id="test_chat",
                timeout=None,
            )

    @patch("requests.get")
    def test_download_content_with_dir(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b"Test content"
        mock_get.return_value = mock_response

        root_dir = Path("./tmp_root_dir")
        root_dir.mkdir(parents=True, exist_ok=True)

        result = self.service.download_content(
            content_id="test_content_id",
            content_name="test.txt",
            dir_path=root_dir,
        )

        assert isinstance(result, Path)
        assert result.exists()
        assert result.name == "test.txt"
        assert result.read_bytes() == b"Test content"
        assert (
            result.parent.parent.absolute().as_posix() == root_dir.absolute().as_posix()
        )

        result = self.service.download_content(
            content_id="test_content_id",
            content_name="test.txt",
            dir_path=root_dir.as_posix(),
        )

        assert isinstance(result, Path)
        assert result.exists()
        assert result.name == "test.txt"
        assert result.read_bytes() == b"Test content"
        assert (
            result.parent.parent.absolute().as_posix() == root_dir.absolute().as_posix()
        )

        # Clean up the temporary file
        result.unlink()
        shutil.rmtree(root_dir)

    def test_search_content_on_chat(self):
        with patch.object(unique_sdk.Content, "search") as mock_search:
            mock_search.return_value = [
                {
                    "id": "1",
                    "key": "test_key",
                    "title": "Test Content",
                    "url": "http://test.com",
                    "chunks": [],
                    "createdAt": "2021-01-01T00:00:00Z",
                    "updatedAt": "2021-01-01T00:00:00Z",
                }
            ]

            result = self.service.search_content_on_chat(chat_id="chat_id")

            assert isinstance(result, list)
            assert len(result) == 1
            assert result[0].id == "1"

            mock_search.assert_called_once_with(
                user_id="test_user",
                company_id="test_company",
                chatId="chat_id",
                where={"ownerId": {"equals": "chat_id"}},
                includeFailedContent=False,
            )

    @patch("requests.get")
    def test_download_content_to_file_by_id(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {
            "Content-Disposition": 'attachment; filename="test.txt"'
        }
        mock_response.content = b"Test content"
        mock_get.return_value = mock_response

        result = self.service.download_content_to_file_by_id(
            content_id="test_content_id"
        )

        assert isinstance(result, Path)
        assert result.exists()
        assert result.name == "test.txt"
        assert result.read_bytes() == b"Test content"

        mock_get.assert_called_once_with(
            f"{unique_sdk.api_base}/content/test_content_id/file?chatId=test_chat",
            headers={
                "x-api-version": unique_sdk.api_version,
                "x-app-id": unique_sdk.app_id,
                "x-user-id": "test_user",
                "x-company-id": "test_company",
                "Authorization": "Bearer %s" % (unique_sdk.api_key,),
            },
        )

    @patch("requests.get")
    def test_request_content_by_id(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b"Test content"
        mock_get.return_value = mock_response

        result = self.service.request_content_by_id(
            content_id="test_content_id", chat_id="test_chat_id"
        )

        assert result.status_code == 200
        assert result.content == b"Test content"

        mock_get.assert_called_once_with(
            f"{unique_sdk.api_base}/content/test_content_id/file?chatId=test_chat_id",
            headers={
                "x-api-version": unique_sdk.api_version,
                "x-app-id": unique_sdk.app_id,
                "x-user-id": "test_user",
                "x-company-id": "test_company",
                "Authorization": "Bearer %s" % (unique_sdk.api_key,),
            },
        )

    @patch("requests.get")
    def test_request_content_by_id_invalid_id(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.content = b"Not Found"
        mock_get.return_value = mock_response

        result = self.service.request_content_by_id(
            content_id="invalid_id", chat_id="test_chat_id"
        )

        assert result.status_code == 404
        assert result.content == b"Not Found"

        mock_get.assert_called_once_with(
            f"{unique_sdk.api_base}/content/invalid_id/file?chatId=test_chat_id",
            headers={
                "x-api-version": unique_sdk.api_version,
                "x-app-id": unique_sdk.app_id,
                "x-user-id": "test_user",
                "x-company-id": "test_company",
                "Authorization": "Bearer %s" % (unique_sdk.api_key,),
            },
        )

    @patch("requests.get")
    def test_request_content_by_id_server_error(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.content = b"Internal Server Error"
        mock_get.return_value = mock_response

        result = self.service.request_content_by_id(
            content_id="test_content_id", chat_id="test_chat_id"
        )

        assert result.status_code == 500
        assert result.content == b"Internal Server Error"

        mock_get.assert_called_once_with(
            f"{unique_sdk.api_base}/content/test_content_id/file?chatId=test_chat_id",
            headers={
                "x-api-version": unique_sdk.api_version,
                "x-app-id": unique_sdk.app_id,
                "x-user-id": "test_user",
                "x-company-id": "test_company",
                "Authorization": "Bearer %s" % (unique_sdk.api_key,),
            },
        )

    @patch("requests.get")
    def test_request_content_by_id_without_chat_id(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b"Test content"
        mock_get.return_value = mock_response

        result = self.service.request_content_by_id(content_id="test_content_id")

        assert result.status_code == 200
        assert result.content == b"Test content"

        mock_get.assert_called_once_with(
            f"{unique_sdk.api_base}/content/test_content_id/file?chatId=test_chat",
            headers={
                "x-api-version": unique_sdk.api_version,
                "x-app-id": unique_sdk.app_id,
                "x-user-id": "test_user",
                "x-company-id": "test_company",
                "Authorization": "Bearer %s" % (unique_sdk.api_key,),
            },
        )

    @patch("requests.get")
    def test_download_content_to_file_by_id_with_filename(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {
            "Content-Disposition": 'attachment; filename="custom_name.txt"'
        }
        mock_response.content = b"Test content"
        mock_get.return_value = mock_response

        result = self.service.download_content_to_file_by_id(
            content_id="test_content_id", filename="report..final v2.pdf"
        )

        assert isinstance(result, Path)
        assert result.exists()
        assert result.name == "report..final v2.pdf"
        assert result.read_bytes() == b"Test content"

        mock_get.assert_called_once_with(
            f"{unique_sdk.api_base}/content/test_content_id/file?chatId=test_chat",
            headers={
                "x-api-version": unique_sdk.api_version,
                "x-app-id": unique_sdk.app_id,
                "x-user-id": "test_user",
                "x-company-id": "test_company",
                "Authorization": "Bearer %s" % (unique_sdk.api_key,),
            },
        )

    @patch("requests.get")
    def test_download_content_to_file_by_id_exception(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.content = b"Not Found"
        mock_get.return_value = mock_response

        with pytest.raises(Exception, match="Error downloading file: Status code 404"):
            self.service.download_content_to_file_by_id(content_id="test_content_id")

        mock_get.assert_called_once_with(
            f"{unique_sdk.api_base}/content/test_content_id/file?chatId=test_chat",
            headers={
                "x-api-version": unique_sdk.api_version,
                "x-app-id": unique_sdk.app_id,
                "x-user-id": "test_user",
                "x-company-id": "test_company",
                "Authorization": "Bearer %s" % (unique_sdk.api_key,),
            },
        )

    def test_init_with_chat_event(self):
        """Test initialization with ChatEvent"""
        chat_event = get_event_obj(
            user_id="test_user",
            company_id="test_company",
            chat_id="test_chat",
            assistant_id="test_assistant",
            metadata_filter={
                "path": ["key"],
                "operator": "equals",
                "value": "test_key",
            },
        )
        service = ContentService(chat_event)

        assert service.company_id == "test_company"
        assert service.user_id == "test_user"
        assert service.metadata_filter == {
            "path": ["key"],
            "operator": "equals",
            "value": "test_key",
        }

    def test_init_with_base_event(self):
        """Test initialization with BaseEvent"""
        base_event = BaseEvent(
            id="test-id",
            company_id="base_company",
            user_id="base_user",
            event=EventName.EXTERNAL_MODULE_CHOSEN,
        )
        service = ContentService(base_event)

        assert service.company_id == "base_company"
        assert service.user_id == "base_user"
        assert not hasattr(service, "chat_id")

    def test_init_with_direct_params(self):
        """Test initialization with direct parameters"""
        service = ContentService(company_id="direct_company", user_id="direct_user")

        assert service.company_id == "direct_company"
        assert service.user_id == "direct_user"
        assert hasattr(service, "chat_id")
        assert service.metadata_filter is None

    def test_init_with_no_params(self):
        """Test initialization with no parameters should raise error"""
        with pytest.raises(ValueError) as exc_info:
            ContentService()
        assert "Required values cannot be None" in str(exc_info.value)

    def test_init_with_partial_params(self):
        """Test initialization with partial parameters should raise error"""
        with pytest.raises(ValueError) as exc_info:
            ContentService(company_id="test_company")
        assert "Required values cannot be None" in str(exc_info.value)

    def test_init_with_event(self):
        """Test initialization with Event"""
        event = Event(
            id="test-id",
            company_id="test_company",
            user_id="test_user",
            event=EventName.EXTERNAL_MODULE_CHOSEN,
            payload=EventPayload(
                name="module",
                description="description",
                configuration={},
                assistant_message=EventAssistantMessage(
                    id="asst_msg_id",
                    created_at="2021-01-01T00:00:00Z",
                ),
                user_message=EventUserMessage(
                    id="user_msg_id",
                    text="Hello user",
                    original_text="Hello user",
                    created_at="2021-01-01T00:00:00Z",
                    language="english",
                ),
                chat_id="test_chat",
                assistant_id="test_assistant",
                metadata_filter={
                    "path": ["key"],
                    "operator": "equals",
                    "value": "test_key",
                },
            ),
        )
        service = ContentService(event)

        assert service.company_id == "test_company"
        assert service.user_id == "test_user"
        assert service.metadata_filter == {
            "path": ["key"],
            "operator": "equals",
            "value": "test_key",
        }


@pytest.mark.ai
class TestGetDocumentsUploadedToChatAsync:
    """Tests for ContentService.get_documents_uploaded_to_chat_async."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.event = get_event_obj(
            user_id="test_user",
            company_id="test_company",
            assistant_id="test_assistant",
            chat_id="test_chat",
        )
        self.service = ContentService(self.event)

    @pytest.mark.asyncio
    async def test__returns_only_file_content__when_mixed_keys_returned(self) -> None:
        """
        Purpose: Verify get_documents_uploaded_to_chat_async keeps stored uploads
                 that are not images, including types outside the old MIME catalog.
        Why this matters: The platform stores types outside the old MIME catalog.
                          Dropping them here hides the upload from search and the
                          orchestrator. Images stay on the image path.
        Setup summary: Mock search_async with a PDF, a PNG, and a non-catalog
                       upload. Assert the PDF and the non-catalog upload are
                       returned and the PNG is not.
        """
        file_content_raw = {
            "id": "content_file_1",
            "key": "report.pdf",
            "title": "Q2 Report",
            "url": "http://test.com/report.pdf",
            "chunks": [],
            "createdAt": "2024-01-01T00:00:00Z",
            "updatedAt": "2024-01-01T00:00:00Z",
        }
        image_content_raw = {
            "id": "content_image_1",
            "key": "screenshot.png",
            "title": "Screenshot",
            "url": "http://test.com/screenshot.png",
            "chunks": [],
            "createdAt": "2024-01-01T00:00:00Z",
            "updatedAt": "2024-01-01T00:00:00Z",
        }
        webm_content_raw = {
            "id": "content_video_1",
            "key": "clip.webm",
            "title": "Clip",
            "url": "http://test.com/clip.webm",
            "chunks": [],
            "createdAt": "2024-01-01T00:00:00Z",
            "updatedAt": "2024-01-01T00:00:00Z",
        }

        with patch.object(
            unique_sdk.Content, "search_async", new_callable=AsyncMock
        ) as mock_search_async:
            mock_search_async.return_value = [
                file_content_raw,
                image_content_raw,
                webm_content_raw,
            ]

            result = await self.service.get_documents_uploaded_to_chat_async()

        assert isinstance(result, list)
        assert [item.id for item in result] == ["content_file_1", "content_video_1"]
        assert all(isinstance(item, Content) for item in result)
        assert [item.key for item in result] == ["report.pdf", "clip.webm"]

        mock_search_async.assert_called_once_with(
            user_id="test_user",
            company_id="test_company",
            chatId="test_chat",
            where={"ownerId": {"equals": "test_chat"}},
            includeFailedContent=False,
        )

    @pytest.mark.asyncio
    async def test__returns_empty_list__when_no_content_in_chat(self) -> None:
        """
        Purpose: Verify get_documents_uploaded_to_chat_async returns an empty list
                 when the chat has no associated content.
        Why this matters: Callers must not crash on an empty result; the method must
                          handle the zero-document case gracefully.
        Setup summary: Mock search_async to return []; assert empty list returned.
        """
        with patch.object(
            unique_sdk.Content, "search_async", new_callable=AsyncMock
        ) as mock_search_async:
            mock_search_async.return_value = []

            result = await self.service.get_documents_uploaded_to_chat_async()

        assert result == []

    @pytest.mark.asyncio
    async def test__returns_all_file_entries__when_all_keys_are_files(self) -> None:
        """
        Purpose: Verify get_documents_uploaded_to_chat_async returns every entry when
                 all returned content has file keys.
        Why this matters: Ensures no valid file documents are accidentally dropped when
                          there are no non-file entries to filter out.
        Setup summary: Mock search_async with two file entries (PDF, DOCX);
                       assert both are returned.
        """
        raw_entries = [
            {
                "id": "file_a",
                "key": "alpha.pdf",
                "title": "Alpha",
                "url": "http://test.com/alpha.pdf",
                "chunks": [],
                "createdAt": "2024-01-01T00:00:00Z",
                "updatedAt": "2024-01-01T00:00:00Z",
            },
            {
                "id": "file_b",
                "key": "beta.docx",
                "title": "Beta",
                "url": "http://test.com/beta.docx",
                "chunks": [],
                "createdAt": "2024-01-01T00:00:00Z",
                "updatedAt": "2024-01-01T00:00:00Z",
            },
        ]

        with patch.object(
            unique_sdk.Content, "search_async", new_callable=AsyncMock
        ) as mock_search_async:
            mock_search_async.return_value = raw_entries

            result = await self.service.get_documents_uploaded_to_chat_async()

        assert len(result) == 2
        returned_ids = {c.id for c in result}
        assert returned_ids == {"file_a", "file_b"}


class TestContentServiceFromContext:
    @pytest.mark.ai
    def test_from_context__uses_parent_chat_when_correlated(self) -> None:
        from pydantic import SecretStr

        from unique_toolkit.app.unique_settings import (
            AuthContext,
            ChatContext,
            UniqueContext,
        )

        ctx = UniqueContext(
            auth=AuthContext(
                company_id=SecretStr("company-1"),
                user_id=SecretStr("user-1"),
            ),
            chat=ChatContext(
                chat_id="sub-chat",
                assistant_id="asst-1",
                parent_chat_id="parent-chat",
                metadata_filter={"k": "v"},
            ),
        )
        service = ContentService.from_context(ctx)
        assert service._chat_id == "parent-chat"
        assert service._metadata_filter == {"k": "v"}
