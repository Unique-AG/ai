"""Run a SQL file with the outbox's database login: ``python -m ...activity_records.run_sql <file>``.

The whole file goes to the server as one simple query, so ``BEGIN``/``COMMIT`` and ``DO`` blocks
work. Server notices are printed; any error exits nonzero and prints only the error class name."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from unique_toolkit.experimental.resources.activity_records.store import (
    DatabaseConfigError,
    WorkloadIdentityLogin,
    close_database_login,
    connect_database,
    resolve_database_login,
)

# Without a deadline a frozen server holds the hook until its outer timeout kills it.
RUN_SQL_COMMAND_TIMEOUT_SECONDS = 300.0


def _print_notice(_connection: object, message: object) -> None:
    # asyncpg builds PostgresLogMessage fields at runtime, so type checkers do not see them.
    severity = getattr(message, "severity", "NOTICE")
    print(f"{severity}:  {getattr(message, 'message', '')}", flush=True)


async def run_sql(database_url: str | WorkloadIdentityLogin, sql: str) -> None:
    connection = await connect_database(
        database_url, command_timeout=RUN_SQL_COMMAND_TIMEOUT_SECONDS
    )
    connection.add_log_listener(_print_notice)
    try:
        # Without arguments asyncpg uses the simple query protocol, which runs many statements.
        await connection.execute(sql)
    except TimeoutError:
        # A frozen server never answers the cancel request that close would wait for.
        connection.terminate()
        raise
    finally:
        # Closing inside an open transaction rolls it back on the server.
        await connection.close(timeout=RUN_SQL_COMMAND_TIMEOUT_SECONDS)


async def _run_sql_from_environment(sql: str) -> bool:
    """False when ``DATABASE_URL`` is not set in URL mode."""
    database_login = resolve_database_login()
    if database_login is None:
        return False
    try:
        await run_sql(database_login, sql)
    finally:
        await close_database_login(database_login)
    return True


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(
            "usage: python -m unique_toolkit.experimental.resources.activity_records.run_sql <file>",
            file=sys.stderr,
        )
        return 2
    path = args[0]
    try:
        sql = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        print(f"Could not read {path}: {type(error).__name__}", file=sys.stderr)
        return 1
    try:
        ran = asyncio.run(_run_sql_from_environment(sql))
    except DatabaseConfigError as error:
        # The message names the missing variables, never their values.
        print(error, file=sys.stderr)
        return 1
    except Exception as error:
        # The message can echo the connection string or a token, so print the class name only.
        print(f"Running {path} failed: {type(error).__name__}", file=sys.stderr)
        return 1
    if not ran:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 1
    print(f"Ran {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
