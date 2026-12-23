"""Default download destinations must stay inside their temp directory (UN-32194)."""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from unique_sdk.utils import file_io

pytestmark = pytest.mark.ai


def _download_file(filename: str) -> Path:
    return file_io.download_file("https://blob.example/read", filename)


def _download_content(filename: str) -> Path:
    return file_io.download_content("company-1", "user-1", "cont_1", filename)


@pytest.mark.parametrize("download", [_download_file, _download_content])
@pytest.mark.parametrize("filename", ["/etc/passwd", "../x", "a/b", "..", ""])
def test_default_destination_rejects_non_bare_filename(
    download: Callable[[str], Path], filename: str
) -> None:
    with patch.object(file_io.requests, "get") as get:
        with pytest.raises(ValueError, match="plain file name"):
            download(filename)

    get.assert_not_called()


@pytest.mark.parametrize("filename", ["..hidden", "Q3 report (final)..pdf"])
def test_default_destination_keeps_unusual_bare_filename(
    filename: str, tmp_path: Path
) -> None:
    response = MagicMock(status_code=200)
    response.__enter__.return_value = response
    response.iter_content.return_value = [b"data"]

    with (
        patch.object(file_io.requests, "get", return_value=response),
        patch.object(file_io.tempfile, "mkdtemp", return_value=str(tmp_path)),
    ):
        result = _download_content(filename)

    assert result == tmp_path / filename
    assert result.read_bytes() == b"data"
