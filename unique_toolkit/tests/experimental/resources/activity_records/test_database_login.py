"""Database login from the chart's env contract: DATABASE_URL or a workload identity token."""

from __future__ import annotations

import asyncio
import ssl
from typing import Any
from urllib.parse import urlsplit

import pytest

asyncpg = pytest.importorskip(
    "asyncpg",
    reason="Activity Records store tests need the activity-records extra",
)

from unique_toolkit.experimental.resources.activity_records import (  # noqa: E402
    migrate as migrate_module,
)
from unique_toolkit.experimental.resources.activity_records import (  # noqa: E402
    store as store_module,
)
from unique_toolkit.experimental.resources.activity_records.store import (  # noqa: E402
    DATABASE_TOKEN_SCOPE,
    POOL_COMMAND_TIMEOUT_SECONDS,
    POOL_CONNECT_TIMEOUT_SECONDS,
    DatabaseConfigError,
    WorkloadIdentityLogin,
    close_database_login,
    connect_database,
    create_pool,
    database_configured,
    resolve_database_login,
)

from .conftest import TOKEN_ENV, FakeCredential  # noqa: E402

pytestmark = pytest.mark.ai

WEBHOOK_MESSAGE = (
    "workload_identity needs AZURE_CLIENT_ID, AZURE_TENANT_ID and AZURE_FEDERATED_TOKEN_FILE "
    "from the workload identity webhook; check the service account annotation, the pod "
    "label and workloadIdentity.azure.enabled"
)


@pytest.fixture
def credential() -> FakeCredential:
    return FakeCredential()


def _login(credential: FakeCredential, **env: str) -> WorkloadIdentityLogin:
    login = resolve_database_login(
        {**TOKEN_ENV, **env}, credential_factory=lambda: credential
    )
    assert isinstance(login, WorkloadIdentityLogin)
    return login


class TestResolve:
    def test_url_mode_returns_database_url_unchanged(self) -> None:
        url = "postgresql://u:p@h:5432/db?sslmode=verify"
        assert resolve_database_login({"DATABASE_URL": url}) == url

    @pytest.mark.parametrize("mode", [None, "password"])
    def test_unset_or_password_mode_is_url_mode(self, mode: str | None) -> None:
        env = {"DATABASE_URL": "postgresql://h/db"}
        if mode is not None:
            env["DATABASE_AUTH_MODE"] = mode
        assert resolve_database_login(env) == "postgresql://h/db"

    @pytest.mark.parametrize(
        "mode", ["", "Workload_Identity", "WORKLOAD_IDENTITY", "Password", "entra"]
    )
    def test_any_other_mode_is_an_error_naming_the_variable_only(
        self, mode: str
    ) -> None:
        env = {**TOKEN_ENV, "DATABASE_URL": "postgresql://h/db"}
        env["DATABASE_AUTH_MODE"] = mode
        with pytest.raises(DatabaseConfigError) as error:
            resolve_database_login(env)
        assert str(error.value) == (
            "DATABASE_AUTH_MODE must be password or workload_identity"
        )

    @pytest.mark.parametrize("url", [None, ""])
    def test_url_mode_without_database_url_is_none(self, url: str | None) -> None:
        env = {} if url is None else {"DATABASE_URL": url}
        assert resolve_database_login(env) is None

    def test_workload_identity_reads_the_postgresql_variables(
        self, credential: FakeCredential
    ) -> None:
        login = _login(credential, DATABASE_URL="postgresql://ignored")

        assert (login.host, login.port, login.database, login.user) == (
            "db.example.test",
            5432,
            "outbox",
            "wid-service",
        )
        assert login.credential is credential

    @pytest.mark.parametrize(
        "missing", ["POSTGRESQL_HOST", "POSTGRESQL_DATABASE", "POSTGRESQL_USERNAME"]
    )
    def test_a_missing_variable_names_the_variables_only(self, missing: str) -> None:
        env = {**TOKEN_ENV, missing: ""}
        created: list[FakeCredential] = []

        def factory() -> FakeCredential:
            created.append(FakeCredential())
            return created[-1]

        with pytest.raises(DatabaseConfigError) as error:
            resolve_database_login(env, credential_factory=factory)

        assert str(error.value) == (
            "workload_identity needs POSTGRESQL_HOST, POSTGRESQL_DATABASE and "
            "POSTGRESQL_USERNAME"
        )
        assert "db.example.test" not in str(error.value)
        assert created == []

    def test_port_is_read(self, credential: FakeCredential) -> None:
        assert _login(credential, POSTGRESQL_PORT="6432").port == 6432

    def test_empty_port_means_the_default(self, credential: FakeCredential) -> None:
        assert _login(credential, POSTGRESQL_PORT="").port == 5432

    @pytest.mark.parametrize("port", ["x", "0", "65536", "-1"])
    def test_an_invalid_port_names_the_variable_only(self, port: str) -> None:
        with pytest.raises(DatabaseConfigError) as error:
            resolve_database_login({**TOKEN_ENV, "POSTGRESQL_PORT": port})
        assert str(error.value) == "POSTGRESQL_PORT must be a port number"

    @pytest.mark.parametrize(
        "mode", [None, "", "verify", "verify-ca", "require", "disable", "strict"]
    )
    def test_postgresql_ssl_mode_is_ignored_and_the_certificate_and_host_are_verified(
        self, credential: FakeCredential, mode: str | None
    ) -> None:
        env = {} if mode is None else {"POSTGRESQL_SSL_MODE": mode}

        context = _login(credential, **env).ssl_argument()

        assert isinstance(context, ssl.SSLContext)
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname is True

    def test_reads_os_environ_by_default(
        self, clean_env: pytest.MonkeyPatch, credential: FakeCredential
    ) -> None:
        for name, value in TOKEN_ENV.items():
            clean_env.setenv(name, value)
        clean_env.setattr(
            store_module, "_workload_identity_credential", lambda: credential
        )

        login = resolve_database_login()

        assert isinstance(login, WorkloadIdentityLogin)
        assert login.credential is credential

    def test_missing_webhook_variables_fail_with_a_message_that_names_them_only(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        pytest.importorskip("azure.identity.aio")
        clean_env.delenv("AZURE_CLIENT_ID", raising=False)
        clean_env.delenv("AZURE_TENANT_ID", raising=False)
        clean_env.delenv("AZURE_FEDERATED_TOKEN_FILE", raising=False)
        clean_env.setenv("AZURE_TENANT_ID", "TOPSECRET-TENANT")

        with pytest.raises(DatabaseConfigError) as error:
            resolve_database_login(TOKEN_ENV)

        assert str(error.value) == WEBHOOK_MESSAGE
        assert "TOPSECRET" not in str(error.value)
        assert error.value.__cause__ is None
        assert error.value.__suppress_context__

    def test_default_credential_is_the_aio_workload_identity_credential(
        self, clean_env: pytest.MonkeyPatch, tmp_path: Any
    ) -> None:
        identity = pytest.importorskip("azure.identity.aio")
        token_file = tmp_path / "token"
        token_file.write_text("federated")
        clean_env.setenv("AZURE_CLIENT_ID", "00000000-0000-0000-0000-000000000001")
        clean_env.setenv("AZURE_TENANT_ID", "00000000-0000-0000-0000-000000000002")
        clean_env.setenv("AZURE_FEDERATED_TOKEN_FILE", str(token_file))

        login = resolve_database_login(TOKEN_ENV)

        assert isinstance(login, WorkloadIdentityLogin)
        assert isinstance(login.credential, identity.WorkloadIdentityCredential)
        asyncio.run(close_database_login(login))


class TestDatabaseConfigured:
    def test_url_mode(self) -> None:
        assert database_configured({"DATABASE_URL": "postgresql://h/db"})
        assert not database_configured({"DATABASE_URL": ""})
        assert not database_configured({})

    def test_password_mode_can_be_named(self) -> None:
        assert database_configured(
            {"DATABASE_AUTH_MODE": "password", "DATABASE_URL": "postgresql://h/db"}
        )

    @pytest.mark.parametrize("mode", ["", "Workload_Identity", "entra"])
    def test_any_other_mode_is_an_error(self, mode: str) -> None:
        with pytest.raises(
            DatabaseConfigError,
            match="DATABASE_AUTH_MODE must be password or workload_identity",
        ):
            database_configured({"DATABASE_AUTH_MODE": mode})

    def test_workload_identity_mode(self) -> None:
        assert database_configured(TOKEN_ENV)
        assert not database_configured({**TOKEN_ENV, "POSTGRESQL_USERNAME": ""})
        # The URL does not count once the token mode is chosen.
        assert not database_configured(
            {
                "DATABASE_AUTH_MODE": "workload_identity",
                "DATABASE_URL": "postgresql://h/db",
            }
        )

    def test_reads_os_environ_by_default(self, clean_env: pytest.MonkeyPatch) -> None:
        assert not database_configured()
        for name, value in TOKEN_ENV.items():
            clean_env.setenv(name, value)
        assert database_configured()


class TestWorkloadIdentityLogin:
    async def test_password_fetches_a_token_for_the_database_scope_on_every_call(
        self, credential: FakeCredential
    ) -> None:
        login = _login(credential)

        assert await login.password() == "token-1"
        assert await login.password() == "token-2"
        assert credential.scopes == [(DATABASE_TOKEN_SCOPE,), (DATABASE_TOKEN_SCOPE,)]
        assert (
            DATABASE_TOKEN_SCOPE == "https://ossrdbms-aad.database.windows.net/.default"
        )

    def test_the_ssl_context_is_built_once_per_login(
        self, credential: FakeCredential
    ) -> None:
        login = _login(credential)

        assert login.ssl_argument() is login.ssl_argument()

    def test_an_explicit_ssl_value_goes_to_asyncpg_as_is(
        self, credential: FakeCredential
    ) -> None:
        login = WorkloadIdentityLogin(
            host="h",
            port=5432,
            database="d",
            user="u",
            credential=credential,
            ssl="disable",
        )

        assert login.ssl_argument() == "disable"

    async def test_close_closes_the_credential_and_a_url_needs_nothing(
        self, credential: FakeCredential
    ) -> None:
        await close_database_login(_login(credential))
        await close_database_login("postgresql://h/db")
        await close_database_login(None)

        assert credential.closed == 1


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    async def __call__(self, *args: Any, **kwargs: Any) -> str:
        self.calls.append((args, kwargs))
        return "connected"


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> Recorder:
    recorder = Recorder()
    monkeypatch.setattr(store_module.asyncpg, "connect", recorder)
    monkeypatch.setattr(store_module.asyncpg, "create_pool", recorder)
    return recorder


class TestConnectArguments:
    async def test_url_mode_connect_is_unchanged(self, recorder: Recorder) -> None:
        await connect_database(
            "postgresql://u:p@h/db?sslmode=verify", command_timeout=5
        )
        await connect_database("postgresql://u:p@h/db?connect_timeout=7")

        assert recorder.calls == [
            (("postgresql://u:p@h/db?sslmode=verify-full",), {"command_timeout": 5}),
            (
                ("postgresql://u:p@h/db",),
                {"timeout": 7, "command_timeout": None},
            ),
        ]

    async def test_url_mode_pool_is_unchanged(self, recorder: Recorder) -> None:
        await create_pool("postgresql://u:p@h/db", min_size=0, max_size=4)

        assert recorder.calls == [
            (
                ("postgresql://u:p@h/db",),
                {
                    "min_size": 0,
                    "max_size": 4,
                    "command_timeout": POOL_COMMAND_TIMEOUT_SECONDS,
                    "timeout": POOL_CONNECT_TIMEOUT_SECONDS,
                },
            )
        ]

    async def test_workload_identity_connect_passes_the_token_callable(
        self, recorder: Recorder, credential: FakeCredential
    ) -> None:
        login = _login(credential, POSTGRESQL_PORT="6432")

        await connect_database(login, command_timeout=5)

        ((args, kwargs),) = recorder.calls
        assert args == ()
        assert {k: v for k, v in kwargs.items() if k not in ("password", "ssl")} == {
            "host": "db.example.test",
            "port": 6432,
            "user": "wid-service",
            "database": "outbox",
            "command_timeout": 5,
        }
        assert kwargs["password"] == login.password
        assert isinstance(kwargs["ssl"], ssl.SSLContext)
        assert credential.scopes == []  # asyncpg fetches the token when it connects

    async def test_workload_identity_pool_keeps_the_pool_settings(
        self, recorder: Recorder, credential: FakeCredential
    ) -> None:
        login = _login(credential)

        await create_pool(login, min_size=0, max_size=4)

        ((args, kwargs),) = recorder.calls
        assert args == ()
        assert kwargs["password"] == login.password
        assert {k: v for k, v in kwargs.items() if k != "password"} == {
            "host": "db.example.test",
            "port": 5432,
            "user": "wid-service",
            "database": "outbox",
            "ssl": login.ssl_argument(),
            "min_size": 0,
            "max_size": 4,
            "command_timeout": POOL_COMMAND_TIMEOUT_SECONDS,
            "timeout": POOL_CONNECT_TIMEOUT_SECONDS,
        }


class TestMigrateMain:
    def test_missing_workload_identity_variable_exits_non_zero_naming_it(
        self, clean_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        clean_env.setenv("DATABASE_AUTH_MODE", "workload_identity")
        clean_env.setenv("POSTGRESQL_HOST", "db.example.test")

        assert migrate_module.main() == 1
        err = capsys.readouterr().err
        assert "POSTGRESQL_DATABASE" in err
        assert "db.example.test" not in err

    def test_missing_webhook_variables_print_the_message_without_values(
        self, clean_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        pytest.importorskip("azure.identity.aio")
        for name, value in TOKEN_ENV.items():
            clean_env.setenv(name, value)
        clean_env.setenv("AZURE_TENANT_ID", "TOPSECRET-TENANT")
        clean_env.delenv("AZURE_CLIENT_ID", raising=False)
        clean_env.delenv("AZURE_FEDERATED_TOKEN_FILE", raising=False)

        assert migrate_module.main() == 1
        captured = capsys.readouterr()
        assert captured.err.strip() == WEBHOOK_MESSAGE
        assert "TOPSECRET" not in captured.out + captured.err

    def test_an_unknown_auth_mode_exits_non_zero_naming_the_variable(
        self, clean_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        clean_env.setenv("DATABASE_URL", "postgresql://u:TOPSECRET@h/db")
        clean_env.setenv("DATABASE_AUTH_MODE", "")

        assert migrate_module.main() == 1
        err = capsys.readouterr().err
        assert "DATABASE_AUTH_MODE must be password or workload_identity" in err
        assert "TOPSECRET" not in err

    def test_workload_identity_failure_prints_the_class_name_only_and_closes(
        self, clean_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        credential = FakeCredential(token="TOPSECRET-TOKEN")
        for name, value in TOKEN_ENV.items():
            clean_env.setenv(name, value)
        clean_env.setenv("POSTGRESQL_HOST", "127.0.0.1")
        clean_env.setenv("POSTGRESQL_PORT", "1")
        clean_env.setattr(
            store_module, "_workload_identity_credential", lambda: credential
        )

        assert migrate_module.main() == 1
        captured = capsys.readouterr()
        assert "Activity Records migration failed: " in captured.err
        assert "TOPSECRET" not in captured.out + captured.err
        assert "127.0.0.1" not in captured.out + captured.err
        assert credential.closed == 1


class TestAgainstPostgres:
    """asyncpg calls the token callable for every new connection, in a real pool."""

    async def test_every_new_pool_connection_fetches_a_token(self, dsn: str) -> None:
        parts = urlsplit(dsn)
        credential = FakeCredential(token=parts.password)
        login = WorkloadIdentityLogin(
            host=parts.hostname or "",
            port=parts.port or 5432,
            database=parts.path.lstrip("/"),
            user=parts.username or "",
            ssl="disable",
            credential=credential,
        )

        pool = await create_pool(login, min_size=0, max_size=2)
        try:
            async with pool.acquire() as first, pool.acquire() as second:
                assert await first.fetchval("SELECT current_user") == "postgres"
                assert await second.fetchval("SELECT 1") == 1
        finally:
            await pool.close()
        connection = await connect_database(login)
        await connection.close()

        assert credential.scopes == [(DATABASE_TOKEN_SCOPE,)] * 3
