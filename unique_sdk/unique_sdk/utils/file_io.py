import asyncio
import os
import tempfile
from pathlib import Path
from typing import Any, TypedDict
from urllib.parse import urlparse

import requests

import unique_sdk
from unique_sdk.api_resources._content import Content


class _PreviewKwargs(TypedDict, total=False):
    """Subset of ``Content.UpsertParams`` that we conditionally forward
    to ``upsert``. Typing it as a ``total=False`` TypedDict lets us
    expand ``**preview_kwargs`` without basedpyright assuming the dict
    could collide with non-string params like ``headers``."""

    previewPdfFileName: str


class _VersioningKwargs(TypedDict, total=False):
    """Subset of ``Content.UpsertParams`` carrying ``versioningEnabled``,
    forwarded conditionally for the same reason as ``_PreviewKwargs``.

    Forwarding ``versioningEnabled=None`` would serialize as JSON
    ``null``, which node-ingestion rejects (the Prisma
    ``Content.versioningEnabled`` column is a non-null boolean). Omitting
    the key entirely lets the backend apply its own default, preserving
    the legacy upload behavior for callers that never opt into
    versioning."""

    versioningEnabled: bool


# Streaming chunk size for blob downloads. Downloads MUST stream to disk:
# buffering whole files via ``response.content`` peaks at ~2x the file size
# in RAM and has OOM'd memory-limited runtimes downloading many large chat
# files concurrently (UN-24862).
_DOWNLOAD_CHUNK_BYTES = 1024 * 1024


def _stream_response_to_file(response: requests.Response, file_path: Path) -> None:
    """Write the response body to *file_path* chunk by chunk.

    Removes the partially written file when the transfer fails mid-stream so
    callers never observe a truncated download at the destination path.
    """
    # open() outside the cleanup scope: if it fails (permissions, EMFILE) the
    # destination was never truncated, and a pre-existing complete file there
    # must not be deleted.
    file = open(file_path, "wb")
    try:
        with file:
            for chunk in response.iter_content(chunk_size=_DOWNLOAD_CHUNK_BYTES):
                file.write(chunk)
    except BaseException:
        file_path.unlink(missing_ok=True)
        raise


def _check_bare_filename(filename: str) -> None:
    """Raise ValueError unless *filename* (possibly from remote metadata) is a plain
    file name, since anything else can leave the temp directory."""
    if filename in ("", "..") or Path(filename).name != filename:
        raise ValueError(f"filename must be a plain file name, got {filename!r}")


def download_file(url: str, filename: str):
    """Download *url* to *filename* in a new directory under /tmp and return the path.
    Raises ValueError if *url* is not a string or *filename* is not a plain file name."""
    # Guard for callers without a type checker: fail fast with a clear error before reaching requests.
    if not isinstance(url, str):  # pyright: ignore[reportUnnecessaryIsInstance]
        raise ValueError("URL must be a string.")  # pyright: ignore[reportUnreachable]
    _check_bare_filename(filename)
    with requests.get(
        url, timeout=unique_sdk.blob_transfer_timeout, stream=True
    ) as response:
        if response.status_code != 200:
            raise Exception(
                f"Error downloading file: Status code {response.status_code}"
            )

        random_dir = tempfile.mkdtemp(dir="/tmp")
        file_path = Path(random_dir) / filename
        _stream_response_to_file(response, file_path)

    return file_path


_PREVIEW_PDF_MIME_TYPE = "application/pdf"


def _apply_ingestion_upload_url_override(write_url: str) -> str:
    """Rewrite the host+path of *write_url* to the in-cluster ingestion
    base when ``unique_sdk.ingestion_upload_api_url_internal`` is set.

    The platform mints a public upload URL shaped like
    ``<host>/scoped/ingestion/upload?key=<id>``. Pods running inside
    the same cluster can short-circuit the public ingress by PUTting
    to the in-cluster service URL instead — only the host+path swaps,
    the original query string (which carries the upload ``key``) is
    preserved verbatim because the service identifies the target blob
    by that key.

    A ``None`` or empty/whitespace override (the wiring layer in
    ``cli/config.py`` already collapses those to ``None``, but we
    re-check here so direct ``unique_sdk.ingestion_upload_api_url_internal = ""``
    assignments outside the CLI also no-op) leaves *write_url*
    unchanged.
    """
    base = unique_sdk.ingestion_upload_api_url_internal
    if not base or not base.strip():
        return write_url
    # Strip trailing slashes so an operator who sets
    # ``INGESTION_UPLOAD_API_URL_INTERNAL=http://node-ingestion/upload/``
    # does not end up PUTting to ``…/upload/?key=…`` (which the
    # ingestion service routes differently from ``…/upload?key=…``).
    # Mirrors ``unique_toolkit.content.utils`` so SDK and toolkit agree.
    base = base.rstrip("/")
    query = urlparse(write_url).query
    return f"{base}?{query}" if query else base


def _put_preview_pdf(write_url: str, preview_pdf_path: str) -> None:
    """PUT *preview_pdf_path* bytes to the SAS URL returned by upsert."""
    with open(preview_pdf_path, "rb") as preview_file:
        response = requests.put(
            write_url,
            data=preview_file,
            headers={
                "X-Ms-Blob-Content-Type": _PREVIEW_PDF_MIME_TYPE,
                "X-Ms-Blob-Type": "BlockBlob",
            },
            timeout=unique_sdk.blob_transfer_timeout,
        )
    if response.status_code >= 400:
        raise RuntimeError(
            f"Preview PDF upload failed with status {response.status_code}: "
            f"{response.text[:500]}"
        )


def upload_file(
    userId,
    companyId,
    path_to_file,
    displayed_filename,
    mime_type,
    description: str | None = None,
    scope_or_unique_path=None,
    chat_id=None,
    ingestion_config: Content.IngestionConfig | None = None,
    metadata: dict[str, Any] | None = None,
    preview_pdf_path: str | None = None,
    versioning_enabled: bool | None = None,
):
    """Upload *path_to_file* as a Unique :class:`Content`.

    When ``preview_pdf_path`` is provided, the caller gets a single-call
    Office → PDF preview flow: the SDK does a two-upsert handshake — a
    first upsert to obtain the content id, then a finalize upsert that
    registers ``previewPdfFileName = f"{content.id}_pdfPreview"`` on
    the row and mints a ``pdfPreviewWriteUrl`` SAS URL the SDK PUTs the
    PDF bytes to.

    Naming the preview blob ``${content.id}_pdfPreview`` matches the
    convention used by the platform's ingestion worker
    (``next/services/node-ingestion-worker/src/pdf-preview-converter/pdf-preview-converter.service.ts``)
    and is collision-free across uploads sharing a ``displayed_filename``
    because content ids are globally unique. The platform stores the
    ``previewPdfFileName`` value verbatim — collision-free naming is a
    client contract, not a server invariant — so every client of
    node-ingestion (workers, SDKs, integrations) MUST follow this
    convention.

    Args:
        userId: Acting user id.
        companyId: Tenant id.
        path_to_file: Path to the original blob to upload.
        displayed_filename: Human-readable filename. Used as the content
            ``key`` and ``title``.
        mime_type: MIME type of the original blob.
        description: Optional description.
        scope_or_unique_path: Either a scope id, a folder path, or
            ``None`` (when uploading into a chat).
        chat_id: Chat id when uploading a chat attachment.
        ingestion_config: Ingestion options.
        metadata: Free-form metadata.
        preview_pdf_path: Optional path to a sibling PDF that should be
            rendered as the side-panel preview for this content. When
            set, the SDK derives the blob name from the upserted
            content id, registers it on the row via the finalize
            upsert, and PUTs the PDF bytes to the SAS URL the server
            returns in ``pdfPreviewWriteUrl``. Naming is the SDK's
            responsibility — there is no override kwarg, by design,
            so all callers land on the same ``${content.id}_pdfPreview``
            convention as the ingestion worker.
        versioning_enabled: When ``True``, ask the platform to archive
            previous blobs for the same content so they can be listed
            and restored through the content version endpoints.
    """
    if not chat_id and not scope_or_unique_path:
        raise ValueError("chat_id or scope_or_unique_path must be provided")

    if preview_pdf_path is not None and not os.path.isfile(preview_pdf_path):
        raise ValueError(
            f"preview_pdf_path does not point to a readable file: {preview_pdf_path}"
        )

    size = os.path.getsize(path_to_file)

    # Forward ``versioningEnabled`` only when the caller opted in. A
    # default of ``None`` would otherwise serialize as JSON ``null``,
    # which node-ingestion rejects on the non-null Prisma column; an
    # omitted key lets the backend apply its own default (legacy
    # behavior).
    versioning_kwargs: _VersioningKwargs = (
        {"versioningEnabled": versioning_enabled}
        if versioning_enabled is not None
        else {}
    )

    # Step 1 — first upsert WITHOUT ``previewPdfFileName``. The id we
    # need to derive a collision-free preview blob name does not exist
    # yet; deriving from ``displayed_filename`` instead would race
    # across uploads sharing the same key (two ``report.pptx`` uploads
    # in the same company would overwrite each other's preview blob).
    createdContent = Content.upsert(
        user_id=userId,
        company_id=companyId,
        input={
            "key": displayed_filename,
            "title": displayed_filename,
            "mimeType": mime_type,
            "description": description,
            "ingestionConfig": ingestion_config,
            "metadata": metadata,
        },
        scopeId=scope_or_unique_path,
        chatId=chat_id,
        **versioning_kwargs,
    )

    # Step 2 — PUT the original bytes to the SAS URL minted by Step 1.
    # When ``ingestion_upload_api_url_internal`` is configured, swap
    # the public host+path for the in-cluster service URL while
    # preserving the ``?key=...`` query string the server identifies
    # the target blob by.
    uploadUrl = createdContent.writeUrl
    if uploadUrl is None:  # guard: writeUrl is Optional, basedpyright needs narrowing
        raise ValueError("createdContent.writeUrl is None")
    uploadUrl = _apply_ingestion_upload_url_override(uploadUrl)
    with open(path_to_file, "rb") as file:
        response = requests.put(
            uploadUrl,
            data=file,
            headers={
                "X-Ms-Blob-Content-Type": mime_type,
                "X-Ms-Blob-Type": "BlockBlob",
            },
            timeout=unique_sdk.blob_transfer_timeout,
        )
    if response.status_code >= 400:
        raise RuntimeError(
            f"Content upload failed with status {response.status_code}: "
            f"{response.text[:500]}"
        )

    # Step 3 — finalize upsert: ``byteSize`` + ``fileUrl`` flip the row
    # to bytes-on-blob, and (only when we have a preview to attach)
    # ``previewPdfFileName = f"{content.id}_pdfPreview"`` registers the
    # preview blob name on the row so the ``pdfPreviewWriteUrl`` field
    # resolver mints the SAS URL on this response.
    #
    # ``previewPdfFileName`` is forwarded as a conditional kwarg rather
    # than always-set-to-None; serializing ``"previewPdfFileName": null``
    # would tell the server to clear the field, which would silently
    # regress an existing-row re-upload that does not attach a preview.
    preview_kwargs: _PreviewKwargs = (
        {"previewPdfFileName": f"{createdContent.id}_pdfPreview"}
        if preview_pdf_path is not None
        else {}
    )

    if chat_id:
        finalizedContent = unique_sdk.Content.upsert(
            user_id=userId,
            company_id=companyId,
            input={
                "key": displayed_filename,
                "title": displayed_filename,
                "mimeType": mime_type,
                "description": description,
                "byteSize": size,
                "ingestionConfig": ingestion_config,
                "metadata": metadata,
            },
            fileUrl=createdContent.readUrl,
            chatId=chat_id,
            **versioning_kwargs,
            **preview_kwargs,
        )
    else:
        finalizedContent = unique_sdk.Content.upsert(
            user_id=userId,
            company_id=companyId,
            input={
                "key": displayed_filename,
                "title": displayed_filename,
                "mimeType": mime_type,
                "description": description,
                "byteSize": size,
                "ingestionConfig": ingestion_config,
                "metadata": metadata,
            },
            fileUrl=createdContent.readUrl,
            scopeId=scope_or_unique_path,
            **versioning_kwargs,
            **preview_kwargs,
        )

    # Step 4 — PUT the preview bytes (if requested). The SAS URL comes
    # from the FINALIZE response, not the first one, because the first
    # upsert did not carry ``previewPdfFileName`` and so could not have
    # minted ``pdfPreviewWriteUrl``.
    #
    # ``getattr`` so an older gateway that omits the field falls
    # through to the descriptive ``RuntimeError`` below instead of the
    # opaque ``AttributeError`` that ``UniqueObject.__getattr__`` would
    # otherwise raise on a missing key.
    if preview_pdf_path is not None:
        preview_write_url = getattr(finalizedContent, "pdfPreviewWriteUrl", None)
        if not preview_write_url:
            raise RuntimeError(
                "preview_pdf_path was provided but the finalize upsert "
                "response carries no pdfPreviewWriteUrl — refusing to "
                "silently drop the preview. Verify the API gateway and "
                "node-ingestion expose previewPdfFileName on the upsert "
                "mutation."
            )
        _put_preview_pdf(
            _apply_ingestion_upload_url_override(preview_write_url),
            preview_pdf_path,
        )

    return createdContent


def download_content(
    companyId: str,
    userId: str,
    content_id: str,
    filename: str,
    chat_id: str | None = None,
    target_path: str | Path | None = None,
) -> Path:
    """Download a Knowledge Base content row to disk.

    Args:
        companyId: Tenant id.
        userId: Acting user id.
        content_id: Knowledge Base content id to download.
        filename: Plain file name (no directory parts) used inside the
            auto-generated ``/tmp`` directory. Ignored when ``target_path`` is set.
        chat_id: Optional chat id (forwarded as the ``chatId`` query
            parameter so chat-scoped content is resolvable).
        target_path: Optional caller-controlled destination path. When
            provided, the file is written there (parent directories are
            created on demand) and that path is returned. When ``None``
            (the default), we fall back to ``/tmp/<rand>/<filename>`` to
            preserve backwards compatibility with existing callers.

    Returns:
        Absolute path the bytes were written to.

    Raises:
        ValueError: ``content_id`` is not a string, or ``target_path`` is
            unset and ``filename`` is not a plain file name.
        Exception: HTTP response was non-200. We surface this *before*
            creating the destination so a 404/5xx never leaves a
            half-written file behind for callers that pass
            ``target_path``.
    """
    # Guard for callers without a type checker: f-string would silently coerce None to "None" otherwise.
    if not isinstance(content_id, str):  # pyright: ignore[reportUnnecessaryIsInstance]
        raise ValueError("content_id must be a string.")  # pyright: ignore[reportUnreachable]
    if target_path is None:
        _check_bare_filename(filename)
    url = f"{unique_sdk.api_base}/content/{content_id}/file"
    if chat_id:
        url = f"{url}?chatId={chat_id}"

    headers: dict[str, str] = {
        "x-api-version": unique_sdk.api_version,
        "x-user-id": userId,
        "x-company-id": companyId,
    }
    if unique_sdk.app_id:
        headers["x-app-id"] = unique_sdk.app_id
    if unique_sdk.api_key:
        headers["Authorization"] = "Bearer %s" % (unique_sdk.api_key,)

    # Issue the request before resolving the destination. A non-200
    # response should never leave a half-created directory or empty
    # file behind for callers who supplied ``target_path``.
    with requests.get(
        url, headers=headers, timeout=unique_sdk.blob_transfer_timeout, stream=True
    ) as response:
        if response.status_code != 200:
            raise Exception(
                f"Error downloading file: Status code {response.status_code}"
            )

        if target_path is not None:
            file_path = Path(target_path)
            file_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            random_dir = tempfile.mkdtemp(dir="/tmp")
            file_path = Path(random_dir) / filename

        _stream_response_to_file(response, file_path)

    return file_path


async def wait_for_ingestion_completion(
    user_id: str,
    company_id: str,
    content_id: str,
    chat_id: str | None = None,
    poll_interval: float = 1.0,
    max_wait: float = 60.0,
):
    """
    Polls until the content ingestion is finished or the maximum wait time is reached and throws in case ingestion fails. The function assumes that the content exists.
    """
    max_attempts = int(max_wait // poll_interval)
    for _ in range(max_attempts):
        searched_content = await Content.search_async(
            user_id=user_id,
            company_id=company_id,
            where={"id": {"equals": content_id}},
            chatId=chat_id,
            includeFailedContent=True,
        )
        if searched_content:
            ingestion_state = searched_content[0].get("ingestionState")
            if ingestion_state == "FINISHED":
                return ingestion_state
            if isinstance(ingestion_state, str) and ingestion_state.startswith(
                "FAILED"
            ):
                raise RuntimeError(f"Ingestion failed with state: {ingestion_state}")
        await asyncio.sleep(poll_interval)
    raise TimeoutError("Timed out waiting for file ingestion to finish.")
