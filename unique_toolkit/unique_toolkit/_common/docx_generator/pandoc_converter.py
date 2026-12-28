import asyncio
import hashlib
import io
import tempfile
import zipfile
from pathlib import Path

import pypandoc

# The export takes plain markdown: LaTeX commands stay literal text.
_INPUT_FORMAT = "markdown-raw_tex-latex_macros"

# The DOCX is built from the markdown text alone: an image becomes its alt text
# and raw blocks are left out, so pandoc resolves nothing the markdown points at.
_LUA_FILTER = """
function Image(el)
  return el.caption
end

function RawInline()
  return {}
end

function RawBlock()
  return {}
end

function Figure(el)
  return el.content
end
"""

_MEDIA_PREFIX = "word/media/"

# What pandoc reports when sandbox mode keeps it from its data files on disk.
_MISSING_DATA_FILE = "Could not find data file"


class DocxEmbeddedFileError(Exception):
    """The converted DOCX holds a file that did not come from the template."""


def pandoc_markdown_to_docx(
    source: str, *, template: bytes | Path | str | None = None
) -> bytes:
    """Convert markdown to DOCX via pandoc.

    Images become their alt text; raw blocks and LaTeX commands are not
    interpreted. Needs a pandoc build with bundled data files, such as the
    official release.

    Args:
        source: Markdown content as string.
        template: Optional reference document for styles. Can be:
            - None: pandoc's built-in defaults; a reference.docx in pandoc's
              user data directory is not used
            - Path or str: path to .docx template file
            - bytes: template content in memory (written to temp file)

    Returns:
        DOCX file content as bytes.

    Raises:
        DocxEmbeddedFileError: The DOCX holds a file that is not in the template.
        RuntimeError: pandoc failed, for example because the installed build
            cannot run in sandbox mode.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        out_path = tmp_path / "out.docx"
        filter_path = tmp_path / "strip.lua"
        _ = filter_path.write_text(_LUA_FILTER)

        # Sandbox mode needs a pandoc that carries its data files in the binary,
        # as the official release does. Debian's and Ubuntu's packages do not.
        extra_args = ["--sandbox", f"--lua-filter={filter_path}"]
        template_bytes: bytes | None = None
        if template is not None:
            suffix = ".docx"
            if isinstance(template, bytes):
                template_bytes = template
            else:
                template_bytes = Path(template).read_bytes()
                suffix = Path(template).suffix or suffix
            # pandoc gets the bytes the media check compares against, so a
            # template replaced on disk mid-conversion cannot fail the export.
            ref_path = tmp_path / f"ref{suffix}"
            _ = ref_path.write_bytes(template_bytes)
            extra_args.append(f"--reference-doc={ref_path}")

        try:
            pypandoc.convert_text(
                source,
                to="docx",
                format=_INPUT_FORMAT,
                outputfile=str(out_path),
                extra_args=extra_args,
            )
        except RuntimeError as error:
            if _MISSING_DATA_FILE in str(error):
                raise RuntimeError(
                    "pandoc cannot run in sandbox mode because this build keeps its "
                    "data files outside the binary. Install the official pandoc "
                    "release."
                ) from error
            raise
        docx_bytes = out_path.read_bytes()

    _raise_on_embedded_files(docx_bytes, template_bytes)
    return docx_bytes


def _raise_on_embedded_files(docx_bytes: bytes, template_bytes: bytes | None) -> None:
    """Fail when the DOCX holds media that the template did not bring along."""
    embedded = _media_digests(docx_bytes)
    if not embedded:
        return

    allowed: set[str] = (
        _media_digests(template_bytes) if template_bytes is not None else set()
    )
    foreign = embedded - allowed
    if foreign:
        count = len(foreign)
        raise DocxEmbeddedFileError(
            f"The converted DOCX holds {count} embedded file(s) not in the template"
        )


def _media_digests(docx_bytes: bytes) -> set[str]:
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as archive:
        return {
            hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if name.lower().startswith(_MEDIA_PREFIX)
        }


async def pandoc_markdown_to_docx_async(
    source: str,
    *,
    template: bytes | Path | str | None = None,
) -> bytes:
    """
    Runs the conversion in a thread so that the main event loop is not blocked on I/O operations.
    """
    return await asyncio.to_thread(
        pandoc_markdown_to_docx,
        source,
        template=template,
    )
