"""
Unit tests for pandoc_converter module.
"""

import io
import threading
import zipfile
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from unique_toolkit._common.docx_generator.pandoc_converter import (
    DocxEmbeddedFileError,
    pandoc_markdown_to_docx,
    pandoc_markdown_to_docx_async,
)

# Minimal DOCX magic bytes (ZIP format)
_DOCX_MAGIC = b"PK\x03\x04"

_CONVERT_TEXT = (
    "unique_toolkit._common.docx_generator.pandoc_converter.pypandoc.convert_text"
)


def _zip_bytes(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _media(docx_bytes: bytes) -> set[bytes]:
    """Return the contents of the DOCX's media files, not their names."""
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as archive:
        return {
            archive.read(name)
            for name in archive.namelist()
            if name.startswith("word/media/")
        }


def _fake_convert(members: dict[str, bytes]) -> Callable[..., None]:
    """Build a convert_text side effect that writes a DOCX with these members."""

    docx_bytes = _zip_bytes(members)

    def _convert(
        source: str, to: str, format: str, outputfile: str, **kwargs: object
    ) -> None:
        Path(outputfile).write_bytes(docx_bytes)

    return _convert


_fake_convert_write_output = _fake_convert({"word/document.xml": b"<w:document/>"})


@pytest.mark.ai
def test_pandoc_markdown_to_docx__returns_bytes__without_template(mocker) -> None:
    """
    Purpose: Ensure conversion without template returns DOCX bytes.
    Why this matters: Core conversion path must work with pandoc defaults.
    Setup summary: Mock pypandoc to write fake docx; assert returned bytes.
    """
    # Arrange
    mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)
    source = "# Hello\n\nWorld"

    # Act
    result = pandoc_markdown_to_docx(source, template=None)

    # Assert
    assert isinstance(result, bytes)
    assert result.startswith(_DOCX_MAGIC)


@pytest.mark.ai
def test_pandoc_markdown_to_docx__passes_reference_doc__with_path_template(
    mocker, tmp_path: Path
) -> None:
    """
    Purpose: Verify Path template passes --reference-doc to pandoc.
    Why this matters: Reference doc styling must be applied when template is provided.
    Setup summary: Mock convert_text, call with Path template, assert extra_args.
    """
    # Arrange
    template_path = tmp_path / "ref.docx"
    template_path.write_bytes(_DOCX_MAGIC)

    mock_convert = mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)

    # Act
    pandoc_markdown_to_docx("# Hi", template=template_path)

    # Assert
    mock_convert.assert_called_once()
    call_kwargs = mock_convert.call_args.kwargs
    extra_args = call_kwargs.get("extra_args", [])
    assert any("--reference-doc=" in str(a) for a in extra_args)


@pytest.mark.ai
def test_pandoc_markdown_to_docx__passes_reference_doc__with_str_template(
    mocker, tmp_path: Path
) -> None:
    """
    Purpose: Verify str template passes --reference-doc to pandoc.
    Why this matters: Callers may pass string paths; must be supported.
    Setup summary: Mock convert_text, call with str path, assert extra_args.
    """
    # Arrange
    template_path = tmp_path / "ref.docx"
    template_path.write_bytes(_DOCX_MAGIC)

    mock_convert = mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)

    # Act
    pandoc_markdown_to_docx("# Hi", template=str(template_path))

    # Assert
    mock_convert.assert_called_once()
    call_kwargs = mock_convert.call_args.kwargs
    extra_args = call_kwargs.get("extra_args", [])
    assert any("--reference-doc=" in str(a) for a in extra_args)


@pytest.mark.ai
def test_pandoc_markdown_to_docx__passes_reference_doc__with_bytes_template(
    mocker,
) -> None:
    """
    Purpose: Verify bytes template is written to temp file and passed to pandoc.
    Why this matters: In-memory templates (e.g. from KB) must be correctly handled.
    Setup summary: Mock convert_text, call with bytes template; assert --reference-doc passed.
    """
    # Arrange
    template_bytes = b"PK\x03\x04fake_docx_content"

    mock_convert = mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)

    # Act
    result = pandoc_markdown_to_docx("# Hi", template=template_bytes)

    # Assert (temp dir is torn down after return, so we verify args only)
    assert result.startswith(_DOCX_MAGIC)
    mock_convert.assert_called_once()
    call_kwargs = mock_convert.call_args.kwargs
    extra_args = call_kwargs.get("extra_args", [])
    ref_args = [a for a in extra_args if a.startswith("--reference-doc=")]
    assert len(ref_args) == 1
    ref_arg = ref_args[0]
    ref_path = Path(ref_arg.split("=", 1)[1])
    assert ref_path.name == "ref.docx"


@pytest.mark.ai
def test_pandoc_markdown_to_docx__passes_source_to_pandoc(mocker) -> None:
    """
    Purpose: Verify markdown source is passed correctly to pandoc.
    Why this matters: Content integrity depends on correct source being converted.
    Setup summary: Mock convert_text, call with known source, assert source in call.
    """
    # Arrange
    mock_convert = mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)
    source = "# Title\n\n**Bold** and *italic*"

    # Act
    pandoc_markdown_to_docx(source)

    # Assert
    call_args = mock_convert.call_args
    assert call_args.args[0] == source
    assert call_args.kwargs["to"] == "docx"
    assert call_args.kwargs["format"].startswith("markdown")


@pytest.mark.ai
def test_pandoc_markdown_to_docx__turns_off_raw_tex__in_input_format(mocker) -> None:
    """
    Purpose: Verify the markdown is read without raw TeX and LaTeX macros.
    Why this matters: The export takes plain markdown; LaTeX commands must stay
        literal text.
    Setup summary: Mock convert_text, convert, assert the format extensions.
    """
    # Arrange
    mock_convert = mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)

    # Act
    pandoc_markdown_to_docx("# Hi")

    # Assert
    input_format = mock_convert.call_args.kwargs["format"]
    assert "-raw_tex" in input_format
    assert "-latex_macros" in input_format


@pytest.mark.ai
def test_pandoc_markdown_to_docx__runs_pandoc_in_sandbox_mode(mocker) -> None:
    """
    Purpose: Verify pandoc is started in sandbox mode.
    Why this matters: The conversion reads no file other than the ones it is given.
    Setup summary: Mock convert_text, convert, assert the sandbox argument.
    """
    # Arrange
    mock_convert = mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)

    # Act
    pandoc_markdown_to_docx("# Hi")

    # Assert
    assert "--sandbox" in mock_convert.call_args.kwargs["extra_args"]


@pytest.mark.ai
def test_pandoc_markdown_to_docx__passes_filter_that_strips_images_and_raw(
    mocker,
) -> None:
    """
    Purpose: Verify pandoc gets a Lua filter that handles images and raw content.
    Why this matters: The DOCX is built from the markdown text alone.
    Setup summary: Mock convert_text and read the filter file while it exists.
    """
    # Arrange
    seen: dict[str, str] = {}

    def _capture(
        source: str, to: str, format: str, outputfile: str, **kwargs: object
    ) -> None:
        extra_args = kwargs["extra_args"]
        assert isinstance(extra_args, list)
        filter_args = [a for a in extra_args if a.startswith("--lua-filter=")]
        seen["filter"] = Path(filter_args[0].split("=", 1)[1]).read_text()
        _fake_convert_write_output(source, to, format, outputfile)

    mocker.patch(_CONVERT_TEXT, side_effect=_capture)

    # Act
    pandoc_markdown_to_docx("# Hi")

    # Assert
    for handler in ("Image", "RawInline", "RawBlock"):
        assert f"function {handler}(" in seen["filter"]


@pytest.mark.ai
def test_pandoc_markdown_to_docx__raises__when_output_embeds_a_file(mocker) -> None:
    """
    Purpose: Verify a DOCX with embedded media is refused when no template has it.
    Why this matters: Media in the result may only come from the template.
    Setup summary: Mock convert_text to write a DOCX with a media member.
    """
    # Arrange
    mocker.patch(
        _CONVERT_TEXT,
        side_effect=_fake_convert(
            {"word/document.xml": b"<w:document/>", "word/media/rId9.txt": b"other"}
        ),
    )

    # Act / Assert
    with pytest.raises(DocxEmbeddedFileError):
        pandoc_markdown_to_docx("# Hi")


@pytest.mark.ai
def test_pandoc_markdown_to_docx__names_the_fix__when_pandoc_lacks_bundled_data(
    mocker,
) -> None:
    """
    Purpose: Verify the error says what to install when pandoc cannot run sandboxed.
    Why this matters: pandoc's own message names a missing data file, which does
        not tell an operator that the installed build is the problem.
    Setup summary: Mock convert_text to fail the way a pandoc without bundled
        data files does.
    """
    # Arrange
    mocker.patch(
        _CONVERT_TEXT,
        side_effect=RuntimeError(
            'Pandoc died with exitcode "97" during conversion: '
            "Could not find data file data/docx/[Content_Types].xml"
        ),
    )

    # Act / Assert
    with pytest.raises(RuntimeError, match="official pandoc release"):
        pandoc_markdown_to_docx("# Hi")


@pytest.mark.ai
def test_pandoc_markdown_to_docx__keeps_the_error__for_other_pandoc_failures(
    mocker,
) -> None:
    """
    Purpose: Verify other pandoc failures are raised unchanged.
    Why this matters: The install hint would mislead for an unrelated failure.
    Setup summary: Mock convert_text to fail with a different message.
    """
    # Arrange
    mocker.patch(_CONVERT_TEXT, side_effect=RuntimeError("Unknown input format"))

    # Act / Assert
    with pytest.raises(RuntimeError, match="Unknown input format"):
        pandoc_markdown_to_docx("# Hi")


@pytest.mark.ai
def test_pandoc_markdown_to_docx__raises__when_media_is_not_from_template(
    mocker,
) -> None:
    """
    Purpose: Verify media that differs from the template's media is refused.
    Why this matters: A template with a logo must not allow other media.
    Setup summary: Template has one media file; the mocked output adds another.
    """
    # Arrange
    template = _zip_bytes({"word/media/image1.png": b"logo"})
    mocker.patch(
        _CONVERT_TEXT,
        side_effect=_fake_convert(
            {"word/media/image1.png": b"logo", "word/media/rId9.txt": b"other"}
        ),
    )

    # Act / Assert
    with pytest.raises(DocxEmbeddedFileError):
        pandoc_markdown_to_docx("# Hi", template=template)


@pytest.mark.ai
def test_pandoc_markdown_to_docx__converts_from_a_copy__of_path_template(
    mocker, tmp_path: Path
) -> None:
    """
    Purpose: Verify pandoc reads a copy of a path template, not the file itself.
    Why this matters: The media check and pandoc must see the same template,
        even when the file is replaced during the conversion.
    Setup summary: Mock convert_text and read the --reference-doc file while it exists.
    """
    # Arrange
    template_path = tmp_path / "template.dotx"
    template_path.write_bytes(_zip_bytes({"word/media/image1.png": b"logo"}))
    seen: dict[str, object] = {}

    def _capture(
        source: str, to: str, format: str, outputfile: str, **kwargs: object
    ) -> None:
        extra_args = kwargs["extra_args"]
        assert isinstance(extra_args, list)
        ref_args = [a for a in extra_args if a.startswith("--reference-doc=")]
        ref_path = Path(ref_args[0].split("=", 1)[1])
        seen["path"] = ref_path
        seen["bytes"] = ref_path.read_bytes()
        _fake_convert_write_output(source, to, format, outputfile)

    mocker.patch(_CONVERT_TEXT, side_effect=_capture)

    # Act
    pandoc_markdown_to_docx("# Hi", template=template_path)

    # Assert
    assert seen["path"] != template_path
    assert isinstance(seen["path"], Path)
    assert seen["path"].suffix == ".dotx"
    assert seen["bytes"] == template_path.read_bytes()


@pytest.mark.ai
def test_pandoc_markdown_to_docx__keeps_template_media(mocker, tmp_path: Path) -> None:
    """
    Purpose: Verify media copied from the template passes the embedded-file check.
    Why this matters: Customer templates carry a logo in the header; those
        exports must keep working.
    Setup summary: Template and mocked output hold the same media bytes, for a
        bytes template and a path template.
    """
    # Arrange
    template = _zip_bytes({"word/media/image1.png": b"logo"})
    template_path = tmp_path / "ref.docx"
    template_path.write_bytes(template)
    mocker.patch(
        _CONVERT_TEXT,
        side_effect=_fake_convert(
            {"word/document.xml": b"<w:document/>", "word/media/image1.png": b"logo"}
        ),
    )

    # Act
    from_bytes = pandoc_markdown_to_docx("# Hi", template=template)
    from_path = pandoc_markdown_to_docx("# Hi", template=template_path)

    # Assert
    assert _media(from_bytes) == {b"logo"}
    assert _media(from_path) == {b"logo"}


@pytest.mark.ai
@pytest.mark.asyncio
async def test_pandoc_markdown_to_docx_async__returns_same_as_sync(mocker) -> None:
    """
    Purpose: Verify async wrapper returns identical result to sync function.
    Why this matters: Async API must preserve conversion behavior.
    Setup summary: Mock convert_text, call sync and async, assert same output.
    """
    # Arrange
    mocker.patch(_CONVERT_TEXT, side_effect=_fake_convert_write_output)
    source = "# Async test"

    # Act
    sync_result = pandoc_markdown_to_docx(source)
    async_result = await pandoc_markdown_to_docx_async(source)

    # Assert
    assert sync_result == async_result
    assert async_result.startswith(_DOCX_MAGIC)


class TestPandocConverterIntegration:
    """Integration tests requiring real pandoc. Skipped when pandoc unavailable."""

    @pytest.fixture
    def template_dir(self) -> Path:
        """Path to docx_generator template directory."""
        return (
            Path(__file__).resolve().parent.parent.parent
            / "unique_toolkit"
            / "_common"
            / "docx_generator"
            / "template"
        )

    @pytest.fixture
    def report_md_path(self, template_dir: Path) -> Path | None:
        """Path to report.md in template folder, or None if missing."""
        path = template_dir / "report.md"
        return path if path.exists() else None

    def _pandoc_available(self) -> bool:
        try:
            import pypandoc

            pypandoc.get_pandoc_version()
            return True
        except OSError:
            return False

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__produces_valid_docx__simple_markdown(
        self,
    ) -> None:
        """
        Purpose: Verify real conversion produces valid DOCX (ZIP) output.
        Why this matters: End-to-end sanity check when pandoc is installed.
        Setup summary: Call conversion with simple markdown, no template; assert PK header.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        # Arrange
        source = "# Title\n\nHello, world."

        # Act
        result = pandoc_markdown_to_docx(source, template=None)

        # Assert
        assert isinstance(result, bytes)
        assert len(result) > 100
        assert result.startswith(b"PK")

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__produces_valid_docx__with_path_template(
        self, tmp_path: Path
    ) -> None:
        """
        Purpose: Verify conversion with Path template produces valid DOCX.
        Why this matters: Template application must work in real usage.
        Setup summary: Create reference docx via pandoc, convert with it; assert valid output.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        import pypandoc

        # Arrange: create minimal reference docx
        ref_path = tmp_path / "ref.docx"
        pypandoc.convert_text(" ", to="docx", format="md", outputfile=str(ref_path))
        source = "# Test\n\nContent"

        # Act
        result = pandoc_markdown_to_docx(source, template=ref_path)

        # Assert
        assert isinstance(result, bytes)
        assert result.startswith(b"PK")

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__produces_valid_docx__with_report_md(
        self, report_md_path: Path | None, tmp_path: Path
    ) -> None:
        """
        Purpose: Verify conversion of report.md produces valid DOCX.
        Why this matters: Real markdown with headings and tables must convert correctly.
        Setup summary: Use report.md from template folder if present; assert valid output.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")
        if report_md_path is None:
            pytest.skip("report.md not found in template folder")

        import pypandoc

        # Arrange
        source = report_md_path.read_text()
        ref_path = tmp_path / "ref.docx"
        pypandoc.convert_text(" ", to="docx", format="md", outputfile=str(ref_path))

        # Act
        result = pandoc_markdown_to_docx(source, template=ref_path)

        # Assert
        assert isinstance(result, bytes)
        assert result.startswith(b"PK")
        assert len(result) > 1000

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__produces_valid_docx__with_bundled_template(
        self, template_dir: Path
    ) -> None:
        """
        Purpose: Verify conversion with template from docx_generator/template folder.
        Why this matters: Ensures bundled templates (e.g. test.docx, Doc Template.docx) work.
        Setup summary: Use first .docx/.dotx found in template dir; skip if none.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        template_path = None
        for name in ("test.docx", "Testtemplate.dotx", "Doc Template.docx"):
            candidate = template_dir / name
            if candidate.exists():
                template_path = candidate
                break
        if template_path is None:
            pytest.skip("no .docx/.dotx template found in template folder")

        # Act
        result = pandoc_markdown_to_docx("# Test\n\nContent", template=template_path)

        # Assert
        assert isinstance(result, bytes)
        assert result.startswith(b"PK")

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "markdown",
        [
            "![alt text]({path})",
            "![alt text][ref]\n\n[ref]: {path}",
            "![alt text]({path}){{width=50%}}",
            "[![alt text]({path})](https://example.com)",
            "| a |\n|---|\n| ![alt text]({path}) |",
            "text[^1]\n\n[^1]: ![alt text]({path})",
            '---\ntitle: "![alt text]({path})"\n---\n\nbody',
        ],
    )
    def test_pandoc_markdown_to_docx__adds_no_media__for_image(
        self, tmp_path: Path, markdown: str
    ) -> None:
        """
        Purpose: Verify an image in the markdown adds no media to the DOCX.
        Why this matters: The DOCX is built from the markdown text alone,
            wherever in the document the image sits.
        Setup summary: Reference an image file in several positions, convert
            with real pandoc, list the DOCX members.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        # Arrange
        image_path = tmp_path / "chart.png"
        image_path.write_bytes(b"not really a png")
        source = markdown.format(path=image_path)

        # Act
        result = pandoc_markdown_to_docx(source)

        # Assert
        with zipfile.ZipFile(io.BytesIO(result)) as archive:
            assert not [n for n in archive.namelist() if n.startswith("word/media/")]

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__keeps_alt_text__for_stripped_image(
        self, tmp_path: Path
    ) -> None:
        """
        Purpose: Verify an image is replaced by its alt text.
        Why this matters: The reader should still see what the image stood for.
        Setup summary: Convert an inline and a standalone image; read document.xml.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        # Arrange
        image_path = tmp_path / "chart.png"
        image_path.write_bytes(b"not really a png")
        source = (
            f"Inline ![revenue chart]({image_path}).\n\n![margin chart]({image_path})"
        )

        # Act
        result = pandoc_markdown_to_docx(source)

        # Assert
        with zipfile.ZipFile(io.BytesIO(result)) as archive:
            document = archive.read("word/document.xml").decode()
        assert "revenue chart" in document
        assert document.count("margin chart") == 1

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__adds_no_media__for_inline_image_data(
        self,
    ) -> None:
        """
        Purpose: Verify an image given as a data URI adds no media to the DOCX.
        Why this matters: pandoc needs no file or network access for such an
            image, so only the filter keeps it out of the DOCX.
        Setup summary: Convert an image whose source is a base64 PNG with real
            pandoc; list the DOCX members and read document.xml.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        # Arrange
        png = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA"
            "60e6kgAAAABJRU5ErkJggg=="
        )
        source = f"![inline chart](data:image/png;base64,{png})"

        # Act
        result = pandoc_markdown_to_docx(source)

        # Assert
        with zipfile.ZipFile(io.BytesIO(result)) as archive:
            assert not [n for n in archive.namelist() if n.startswith("word/media/")]
            assert "inline chart" in archive.read("word/document.xml").decode()

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__fetches_no_url(self) -> None:
        """
        Purpose: Verify the conversion makes no HTTP request.
        Why this matters: The conversion must not depend on network access.
        Setup summary: Serve HTTP on localhost, reference it as an image, count
            the requests.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        # Arrange
        requests: list[str] = []

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                requests.append(self.path)
                self.send_response(404)
                self.end_headers()

            def log_message(self, format: str, *args: object) -> None:
                return

        server = HTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/logo.png"

        # Act
        try:
            pandoc_markdown_to_docx(f'![alt]({url})\n\n<img src="{url}">')
        finally:
            server.shutdown()
            server.server_close()

        # Assert
        assert requests == []

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__drops_raw_openxml(self) -> None:
        """
        Purpose: Verify raw OpenXML in the markdown does not reach the DOCX.
        Why this matters: The export takes plain markdown formatting only.
        Setup summary: Convert a raw openxml block and inline; read document.xml.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        # Arrange
        source = (
            "```{=openxml}\n<w:p><w:r><w:t>RAWBLOCK</w:t></w:r></w:p>\n```\n\n"
            "text `<w:r><w:t>RAWINLINE</w:t></w:r>`{=openxml}"
        )

        # Act
        result = pandoc_markdown_to_docx(source)

        # Assert
        with zipfile.ZipFile(io.BytesIO(result)) as archive:
            document = archive.read("word/document.xml").decode()
        assert "RAWBLOCK" not in document
        assert "RAWINLINE" not in document

    @pytest.mark.ai
    def test_pandoc_markdown_to_docx__keeps_logo__from_bundled_template(
        self, template_dir: Path
    ) -> None:
        """
        Purpose: Verify a template's own media survives the conversion.
        Why this matters: Templates that carry a logo in the header must keep
            working.
        Setup summary: Convert with the bundled template, which has header media.
        """
        if not self._pandoc_available():
            pytest.skip("pandoc not installed")

        # Arrange
        template_path = template_dir / "Doc Template.docx"
        if not template_path.exists():
            pytest.skip("bundled template not found")

        # Act
        result = pandoc_markdown_to_docx(
            "# Test\n\nContent", template=template_path.read_bytes()
        )

        # Assert
        template_media = _media(template_path.read_bytes())
        assert template_media
        assert _media(result) == template_media
