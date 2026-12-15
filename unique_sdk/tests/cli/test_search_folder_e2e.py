"""``unique-cli search --folder`` end to end against a local stub backend (UN-30503).

Runs the real CLI in a subprocess: click parsing, env config, ``ShellState``
loading ``.unique-search.json``, the HTTP requestor and its error mapping. Only
the backend is a stub, a small HTTP server on 127.0.0.1 holding a synthetic
folder tree. A missing folder path answers 404 with the backend's message, which
the requestor turns into ``InvalidRequestError``, as the real gateway does.

Each test records the requests the CLI sent, so it can assert how many folder
lookups a call cost and which ``scopeIds`` the search carried.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest

_FOLDERS = {
    "/Reports": "scope_reports",
    "/Speed benchmark": "scope_bench",
    "/Speed benchmark/Policy library": "scope_policy",
    "/Other team": "scope_other",
    "/Other team/Policy library": "scope_policy_other",
    "/Excluded": "scope_excluded",
    "/Handbook": "scope_handbook_top",
    "/Speed benchmark/Handbook": "scope_handbook",
}
_PATHS = {scope_id: path for path, scope_id in _FOLDERS.items()}


@dataclass
class _Backend:
    url: str
    requests: list[tuple[str, str, Any]] = field(default_factory=list)

    def folder_paths_asked(self) -> list[str]:
        return [q["folderPath"] for m, p, q in self.requests if p == "/folder/info"]

    def search_bodies(self) -> list[dict[str, Any]]:
        return [b for m, p, b in self.requests if p == "/search/search"]


def _handler(backend: _Backend) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

        def _reply(self, status: int, body: Any) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            backend.requests.append(("GET", url.path, query))
            if url.path == "/folder/info":
                path = query.get("folderPath", "")
                if path in _FOLDERS:
                    return self._reply(200, {"id": _FOLDERS[path], "name": path})
                return self._reply(
                    404,
                    {
                        "message": f"Folder with id or path {path} not found",
                        "code": "NOT_FOUND",
                    },
                )
            parts = url.path.strip("/").split("/")
            if len(parts) == 3 and parts[0] == "folder" and parts[2] == "path":
                return self._reply(200, {"folderPath": _PATHS.get(parts[1], "")})
            self._reply(404, {"message": f"no stub for {url.path}", "code": "X"})

        def do_POST(self) -> None:
            url = urlparse(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            backend.requests.append(("POST", url.path, body))
            if url.path == "/search/search":
                return self._reply(200, [])
            self._reply(404, {"message": f"no stub for {url.path}", "code": "X"})

    return Handler


@pytest.fixture
def backend() -> Iterator[_Backend]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    stub = _Backend(url=f"http://127.0.0.1:{server.server_address[1]}")
    server.RequestHandlerClass = _handler(stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield stub
    server.shutdown()
    server.server_close()


def _run_search(
    backend: _Backend,
    workspace: Path,
    folder: str,
    *,
    scope_ids: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    if scope_ids is not None:
        (workspace / ".unique-search.json").write_text(
            json.dumps({"scopeIds": scope_ids}), encoding="utf-8"
        )
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(workspace),
        "UNIQUE_WORKSPACE_DIR": str(workspace),
        "UNIQUE_API_KEY": "key",
        "UNIQUE_APP_ID": "app",
        "UNIQUE_USER_ID": "u1",
        "UNIQUE_COMPANY_ID": "c1",
        "UNIQUE_API_BASE": backend.url,
    }
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from unique_sdk.cli.cli import main; main()",
            "search",
            "quarterly figures",
            "--folder",
            folder,
        ],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _output(result: subprocess.CompletedProcess[str]) -> str:
    return result.stdout + result.stderr


@pytest.mark.ai
class TestSearchFolderEndToEnd:
    def test_absolute_path_one_lookup(self, backend: _Backend, tmp_path: Path) -> None:
        result = _run_search(backend, tmp_path, "/Reports")
        assert "Could not resolve" not in _output(result)
        assert backend.folder_paths_asked() == ["/Reports"]
        assert backend.search_bodies()[0]["scopeIds"] == ["scope_reports"]

    def test_top_level_name_one_lookup(self, backend: _Backend, tmp_path: Path) -> None:
        result = _run_search(backend, tmp_path, "Reports", scope_ids=[])
        assert "Could not resolve" not in _output(result)
        assert backend.folder_paths_asked() == ["/Reports"]
        assert backend.search_bodies()[0]["scopeIds"] == ["scope_reports"]

    def test_scope_id_no_lookup(self, backend: _Backend, tmp_path: Path) -> None:
        _run_search(backend, tmp_path, "scope_reports")
        assert backend.folder_paths_asked() == []
        assert backend.search_bodies()[0]["scopeIds"] == ["scope_reports"]

    def test_nested_name_found_under_scope_folder(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        result = _run_search(
            backend, tmp_path, "Policy library", scope_ids=["scope_bench"]
        )
        assert "Could not resolve" not in _output(result)
        assert backend.folder_paths_asked() == [
            "/Policy library",
            "/Speed benchmark/Policy library",
        ]
        assert backend.search_bodies()[0]["scopeIds"] == ["scope_policy"]

    def test_display_path_with_spaced_slashes(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        result = _run_search(
            backend,
            tmp_path,
            "Speed benchmark / Policy library",
            scope_ids=["scope_bench"],
        )
        assert "Could not resolve" not in _output(result)
        assert backend.folder_paths_asked() == ["/Speed benchmark/Policy library"]
        assert backend.search_bodies()[0]["scopeIds"] == ["scope_policy"]

    def test_name_in_two_scope_folders_lists_both(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        result = _run_search(
            backend,
            tmp_path,
            "Policy library",
            scope_ids=["scope_bench", "scope_other"],
        )
        out = _output(result)
        assert "search: Folder Policy library matches 2 folders" in out
        assert "/Speed benchmark/Policy library" in out
        assert "/Other team/Policy library" in out
        assert backend.search_bodies() == []

    def test_unknown_name_names_accepted_forms(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        result = _run_search(backend, tmp_path, "Nope", scope_ids=["scope_bench"])
        out = _output(result)
        assert "search: Could not resolve folder: Nope (not found)" in out
        assert "scope_…" in out
        assert 'absolute path starting with "/"' in out
        assert "In scope: folders: /Speed benchmark" in out
        assert "Traceback" not in out
        assert backend.search_bodies() == []

    def test_name_inside_scope_folder_costs_what_it_did(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        """cwd ``/`` plus a scope-relative display path: one folder lookup and
        the two path lookups the scope check always made."""
        result = _run_search(
            backend,
            tmp_path,
            "Speed benchmark/Policy library",
            scope_ids=["scope_bench"],
        )
        assert "Could not resolve" not in _output(result)
        assert [p for _, p, _ in backend.requests] == [
            "/folder/info",
            "/folder/scope_bench/path",
            "/folder/scope_policy/path",
            "/search/search",
        ]

    def test_out_of_scope_top_level_name_yields_to_scope_folder(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        result = _run_search(backend, tmp_path, "Handbook", scope_ids=["scope_bench"])
        assert "permission denied" not in _output(result)
        assert backend.folder_paths_asked() == [
            "/Handbook",
            "/Speed benchmark/Handbook",
        ]
        assert backend.search_bodies()[0]["scopeIds"] == ["scope_handbook"]

    def test_out_of_scope_name_still_denied(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        result = _run_search(backend, tmp_path, "Excluded", scope_ids=["scope_bench"])
        assert "search: permission denied: Excluded is outside your task scope" in (
            _output(result)
        )
        assert backend.search_bodies() == []

    def test_folder_outside_scope_still_denied(
        self, backend: _Backend, tmp_path: Path
    ) -> None:
        result = _run_search(backend, tmp_path, "/Excluded", scope_ids=["scope_bench"])
        assert "search: permission denied: /Excluded is outside your task scope" in (
            _output(result)
        )
        assert backend.search_bodies() == []
