"""The run_sql entry point that runs a SQL file with the outbox's database login."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

asyncpg = pytest.importorskip(
    "asyncpg",
    reason="Activity Records store tests need the activity-records extra",
)

from unique_toolkit.experimental.resources.activity_records import (  # noqa: E402
    run_sql as run_sql_module,
)
from unique_toolkit.experimental.resources.activity_records import (  # noqa: E402
    store as store_module,
)

from .conftest import TOKEN_ENV, FakeCredential  # noqa: E402

pytestmark = pytest.mark.ai

MODULE = "unique_toolkit.experimental.resources.activity_records.run_sql"


@pytest.fixture
def sql_file(tmp_path: Path) -> Path:
    path = tmp_path / "script.sql"
    path.write_text("SELECT 1;")
    return path


def _run(
    sql: str, tmp_path: Path, env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    path = tmp_path / f"{uuid.uuid4().hex}.sql"
    path.write_text(sql)
    return subprocess.run(
        [sys.executable, "-m", MODULE, str(path)],
        env={**os.environ, **env},
        capture_output=True,
        text=True,
    )


class TestMain:
    @pytest.mark.parametrize("argv", [[], ["a.sql", "b.sql"]])
    def test_needs_exactly_one_file(
        self, argv: list[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_sql_module.main(argv) == 2
        assert "usage" in capsys.readouterr().err

    def test_an_unreadable_file_exits_non_zero(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        missing = tmp_path / "missing.sql"

        assert run_sql_module.main([str(missing)]) == 1
        assert "FileNotFoundError" in capsys.readouterr().err

    def test_a_file_that_is_not_utf8_exits_non_zero_without_a_traceback(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        latin1 = tmp_path / "latin1.sql"
        latin1.write_bytes(b"SELECT '\xe9';")

        assert run_sql_module.main([str(latin1)]) == 1
        err = capsys.readouterr().err
        assert f"Could not read {latin1}: UnicodeDecodeError" in err
        assert "Traceback" not in err

    def test_url_mode_without_database_url_exits_non_zero(
        self,
        clean_env: pytest.MonkeyPatch,
        sql_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_sql_module.main([str(sql_file)]) == 1
        assert "DATABASE_URL is not set" in capsys.readouterr().err

    def test_missing_workload_identity_variable_names_it(
        self,
        clean_env: pytest.MonkeyPatch,
        sql_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        clean_env.setenv("DATABASE_AUTH_MODE", "workload_identity")

        assert run_sql_module.main([str(sql_file)]) == 1
        assert "POSTGRESQL_HOST" in capsys.readouterr().err

    def test_missing_webhook_variables_print_the_message_without_values(
        self,
        clean_env: pytest.MonkeyPatch,
        sql_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        pytest.importorskip("azure.identity.aio")
        for name, value in TOKEN_ENV.items():
            clean_env.setenv(name, value)
        clean_env.setenv("AZURE_TENANT_ID", "TOPSECRET-TENANT")
        clean_env.delenv("AZURE_CLIENT_ID", raising=False)
        clean_env.delenv("AZURE_FEDERATED_TOKEN_FILE", raising=False)

        assert run_sql_module.main([str(sql_file)]) == 1
        captured = capsys.readouterr()
        assert captured.err.strip() == (
            "workload_identity needs AZURE_CLIENT_ID, AZURE_TENANT_ID and "
            "AZURE_FEDERATED_TOKEN_FILE from the workload identity webhook; check the "
            "service account annotation, the pod label and workloadIdentity.azure.enabled"
        )
        assert "TOPSECRET" not in captured.out + captured.err

    def test_an_unknown_auth_mode_exits_non_zero_naming_the_variable(
        self,
        clean_env: pytest.MonkeyPatch,
        sql_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        clean_env.setenv("DATABASE_URL", "postgresql://u:TOPSECRET@h/db")
        clean_env.setenv("DATABASE_AUTH_MODE", "Workload_Identity")

        assert run_sql_module.main([str(sql_file)]) == 1
        err = capsys.readouterr().err
        assert "DATABASE_AUTH_MODE must be password or workload_identity" in err
        assert "TOPSECRET" not in err

    def test_a_url_mode_failure_prints_the_class_name_only(
        self,
        clean_env: pytest.MonkeyPatch,
        sql_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        clean_env.setenv("DATABASE_URL", "postgresql://user:TOPSECRET@127.0.0.1:1/db")

        assert run_sql_module.main([str(sql_file)]) == 1
        captured = capsys.readouterr()
        assert f"Running {sql_file} failed: " in captured.err
        assert "TOPSECRET" not in captured.out + captured.err
        assert "127.0.0.1" not in captured.out + captured.err

    def test_a_workload_identity_failure_hides_the_token_and_closes_the_credential(
        self,
        clean_env: pytest.MonkeyPatch,
        sql_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        credential = FakeCredential(token="TOPSECRET-TOKEN")
        for name, value in TOKEN_ENV.items():
            clean_env.setenv(name, value)
        clean_env.setenv("POSTGRESQL_HOST", "127.0.0.1")
        clean_env.setenv("POSTGRESQL_PORT", "1")
        clean_env.setattr(
            store_module, "_workload_identity_credential", lambda: credential
        )

        assert run_sql_module.main([str(sql_file)]) == 1
        captured = capsys.readouterr()
        assert "TOPSECRET" not in captured.out + captured.err
        assert "127.0.0.1" not in captured.out + captured.err
        assert credential.closed == 1


class TestAgainstPostgres:
    def test_runs_a_transaction_with_a_do_block_and_prints_notices(
        self, dsn: str, tmp_path: Path
    ) -> None:
        table = f"run_sql_{uuid.uuid4().hex[:8]}"
        result = _run(
            f"""BEGIN;
CREATE TABLE {table} (id int);
DO $$
BEGIN
  RAISE NOTICE 'rows: %', (SELECT count(*) FROM {table});
END
$$;
COMMIT;
""",
            tmp_path,
            {"DATABASE_URL": dsn},
        )

        assert result.returncode == 0, result.stderr
        assert "NOTICE:  rows: 0" in result.stdout
        check = _run(f"SELECT 1 FROM {table};", tmp_path, {"DATABASE_URL": dsn})
        assert check.returncode == 0, check.stderr

    def test_an_error_exits_non_zero_rolls_back_and_hides_the_message(
        self, dsn: str, tmp_path: Path
    ) -> None:
        table = f"run_sql_{uuid.uuid4().hex[:8]}"
        result = _run(
            f"""BEGIN;
CREATE TABLE {table} (id int);
DO $$ BEGIN RAISE EXCEPTION 'SECRET-MESSAGE-TEXT'; END $$;
COMMIT;
""",
            tmp_path,
            {"DATABASE_URL": dsn},
        )

        assert result.returncode == 1
        assert "RaiseError" in result.stderr
        assert "SECRET-MESSAGE-TEXT" not in result.stdout + result.stderr
        check = _run(f"SELECT 1 FROM {table};", tmp_path, {"DATABASE_URL": dsn})
        assert check.returncode == 1
        assert "UndefinedTableError" in check.stderr
