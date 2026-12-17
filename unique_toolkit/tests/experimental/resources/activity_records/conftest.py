from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import time
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from prometheus_client import CollectorRegistry

    from unique_toolkit.experimental.resources.feature_flags.schemas import (
        FlagEvaluation,
    )


class Metrics:
    """Outbox metrics on an isolated registry, with a sample-value helper."""

    def __init__(self, registry: CollectorRegistry | None = None) -> None:
        from prometheus_client import CollectorRegistry as Registry

        from unique_toolkit.experimental.resources.activity_records.metrics import (
            get_or_create_activity_event_outbox_metrics,
        )

        self.registry = registry or Registry()
        self.metrics = get_or_create_activity_event_outbox_metrics(
            registry=self.registry
        )

    def __getattr__(self, name: str) -> object:
        return getattr(self.metrics, name)

    def value(self, name: str, labels: dict[str, str] | None = None) -> float:
        return self.registry.get_sample_value(name, labels) or 0


@contextmanager
def docker_container(
    image: str, container_port: int, *environment: str
) -> Iterator[tuple[str, int]]:
    command = ["docker", "run", "-d", "--rm"]
    for value in environment:
        command.extend(["-e", value])
    command.extend(["-p", f"127.0.0.1::{container_port}", image])
    container = subprocess.run(
        command, capture_output=True, text=True, check=True
    ).stdout.strip()
    try:
        mapping = subprocess.run(
            ["docker", "port", container, f"{container_port}/tcp"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()[0]
        yield container, int(mapping.rsplit(":", 1)[1])
    finally:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True)


async def wait_until(
    connect: Callable[[], Awaitable[Any]], timeout_seconds: float
) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_error: BaseException | None = None
    while time.monotonic() < deadline:
        try:
            connection = await asyncio.wait_for(connect(), 2)
            await connection.close()
            return
        except Exception as error:
            last_error = error
        await asyncio.sleep(0.5)
    if last_error is not None:
        raise last_error
    raise TimeoutError("service did not become ready")


@pytest.fixture(scope="module")
def docker_tests() -> None:
    if os.getenv("ACTIVITY_RECORDS_DOCKER_TESTS") != "1":
        pytest.skip(
            "Docker tests are disabled; set ACTIVITY_RECORDS_DOCKER_TESTS=1 to enable"
        )
    if shutil.which("docker") is None:
        pytest.skip("Docker is not available: docker CLI was not found")
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        pytest.skip("Docker is not available")


@pytest.fixture(scope="module")
def dsn(docker_tests: None) -> Iterator[str]:
    import asyncpg

    with docker_container("postgres:17-alpine", 5432, "POSTGRES_PASSWORD=pw") as (
        _postgres,
        port,
    ):
        url = f"postgresql://postgres:pw@127.0.0.1:{port}/postgres"
        asyncio.run(wait_until(lambda: asyncpg.connect(url), 60))
        yield url


class Flags:
    """A flag client that always answers with ``evaluation``."""

    def __init__(self, evaluation: FlagEvaluation) -> None:
        self.evaluation = evaluation

    async def evaluate(self, _flag: str, *, company_id: str) -> FlagEvaluation:
        assert company_id
        return self.evaluation


TOKEN_ENV = {
    "DATABASE_AUTH_MODE": "workload_identity",
    "POSTGRESQL_HOST": "db.example.test",
    "POSTGRESQL_DATABASE": "outbox",
    "POSTGRESQL_USERNAME": "wid-service",
}
LOGIN_ENV_NAMES = (
    "DATABASE_URL",
    "DATABASE_AUTH_MODE",
    "POSTGRESQL_HOST",
    "POSTGRESQL_PORT",
    "POSTGRESQL_DATABASE",
    "POSTGRESQL_USERNAME",
    "POSTGRESQL_SSL_MODE",
)


@dataclass
class FakeCredential:
    """Returns a new token per call, like an expired cache would, and records calls."""

    token: str | None = None
    scopes: list[tuple[str, ...]] = field(default_factory=list)
    closed: int = 0

    async def get_token(self, *scopes: str) -> SimpleNamespace:
        self.scopes.append(scopes)
        return SimpleNamespace(token=self.token or f"token-{len(self.scopes)}")

    async def close(self) -> None:
        self.closed += 1


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """No database login variables, so a test sets exactly the ones it needs."""
    for name in LOGIN_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch
