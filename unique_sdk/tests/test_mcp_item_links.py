"""Links built for Jira issues, Confluence pages and Slack messages, whose
results name the record but carry no link."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from unique_sdk.cli.commands.mcp import record_mcp_citation_sources
from unique_sdk.utils.mcp_item_links import slack_items

_SITE = "https://acme.atlassian.net"
_SITES = {"data": {"resources": [{"cloudId": "c1", "url": _SITE}]}}
_ISSUE = {"id": "7", "key": "OPS-7", "fields": {"summary": "Rotate the keys"}}
_ISSUE_ROW = ("OPS-7 — Rotate the keys", f"{_SITE}/browse/OPS-7")
_PAGE = {"id": "42", "type": "page", "title": "Runbook", "spaceId": "9"}

pytestmark = pytest.mark.ai


def _rows(
    tmp_path: Path,
    payload: object,
    *,
    tool: str = "tool",
    server: str | None = "srv",
    arguments: dict[str, Any] | None = None,
    reference_mapping: dict[str, Any] | None = None,
    build_links: bool = True,
) -> list[tuple[str | None, str | None]]:
    """Rows the call adds to the turn's refs manifest."""
    unique_dir = tmp_path / ".unique"
    refs = unique_dir / "mcp-refs.jsonl"
    before = len(refs.read_text().splitlines()) if refs.exists() else 0
    text = json.dumps(payload)
    record_mcp_citation_sources(
        SimpleNamespace(content=[{"type": "text", "text": text}]),
        tool_name=tool,
        server_name=server,
        unique_dir=unique_dir,
        formatted_text=text,
        arguments=arguments,
        reference_mapping=reference_mapping,
        build_links=build_links,
    )
    rows = [json.loads(line) for line in refs.read_text().splitlines()[before:]]
    return [(row["title"], row.get("url")) for row in rows]


@pytest.mark.parametrize(
    "payload",
    [
        {"data": _ISSUE},
        {"data": {"isLast": True, "issues": [_ISSUE]}},
        {"issues": [_ISSUE]},
        _ISSUE,
    ],
)
def test_an_issue_links_to_the_site_the_chat_looked_up(
    tmp_path: Path, payload: object
) -> None:
    _rows(tmp_path, _SITES, tool="sites")

    assert _rows(tmp_path, payload) == [_ISSUE_ROW]


def test_the_site_is_still_known_in_the_next_turn(tmp_path: Path) -> None:
    _rows(tmp_path, _SITES, tool="sites")
    (tmp_path / ".unique" / "mcp-refs.jsonl").unlink()

    assert _rows(tmp_path, {"data": _ISSUE}) == [_ISSUE_ROW]


@pytest.mark.parametrize("cloud_id", ["acme.atlassian.net", f"{_SITE}/jira"])
def test_a_site_address_in_the_call_needs_no_lookup(
    tmp_path: Path, cloud_id: str
) -> None:
    rows = _rows(tmp_path, {"data": _ISSUE}, arguments={"cloudId": cloud_id})

    assert rows == [_ISSUE_ROW]


def test_with_several_sites_the_cloud_id_of_the_call_decides(tmp_path: Path) -> None:
    other = {"cloudId": "c2", "url": "https://other.atlassian.net"}
    _rows(tmp_path, [{"cloudId": "c1", "url": _SITE}, other], tool="sites")

    assert _rows(tmp_path, {"data": _ISSUE}) == [(None, None)]
    assert _rows(
        tmp_path, {"data": _ISSUE}, tool="get", arguments={"cloudId": "c2"}
    ) == [("OPS-7 — Rotate the keys", "https://other.atlassian.net/browse/OPS-7")]


def test_an_unknown_cloud_id_builds_no_link(tmp_path: Path) -> None:
    _rows(tmp_path, _SITES, tool="sites")

    assert _rows(tmp_path, {"data": _ISSUE}, arguments={"cloudId": "c9"}) == [
        (None, None)
    ]


@pytest.mark.parametrize("server", ["another", None])
def test_a_site_is_not_used_for_another_connector(
    tmp_path: Path, server: str | None
) -> None:
    _rows(tmp_path, _SITES, tool="sites")

    assert _rows(tmp_path, {"data": _ISSUE}, server=server) == [(None, None)]


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example",
        "http://acme.atlassian.net",
        "https://acme.atlassian.net.evil.example",
        "https://evil.example\\.atlassian.net",
    ],
)
def test_only_an_atlassian_address_is_taken_as_a_site(tmp_path: Path, url: str) -> None:
    _rows(tmp_path, [{"cloudId": "c1", "url": url}], tool="sites")

    assert _rows(tmp_path, {"data": _ISSUE}) == [(None, None)]


def test_an_api_address_gives_way_to_the_browser_link(tmp_path: Path) -> None:
    issue = {**_ISSUE, "self": f"{_SITE}/rest/api/3/issue/7"}

    assert _rows(tmp_path, {"issues": [issue]}) == [_ISSUE_ROW]


def test_an_api_path_in_the_query_keeps_the_records_own_link(tmp_path: Path) -> None:
    own = "https://desk.example/7?next=/rest/api/3/issue/7"

    rows = _rows(
        tmp_path,
        {"issues": [{**_ISSUE, "url": own}]},
        arguments={"cloudId": _SITE},
    )

    assert [url for _, url in rows] == [own]


def test_a_mapped_issue_gets_the_link_too(tmp_path: Path) -> None:
    _rows(tmp_path, _SITES, tool="sites")

    assert _rows(
        tmp_path,
        {"data": {"issues": [_ISSUE]}},
        reference_mapping={"listPath": "data.issues", "titlePath": "fields.summary"},
    ) == [("Rotate the keys", f"{_SITE}/browse/OPS-7")]


def test_a_confluence_page_links_to_the_page(tmp_path: Path) -> None:
    _rows(tmp_path, _SITES, tool="sites")

    assert _rows(tmp_path, {"data": _PAGE}) == [
        ("Runbook", f"{_SITE}/wiki/pages/viewpage.action?pageId=42")
    ]


_CHANNEL = """Channel: #ops (C0AAAAAAA)

=== Message from Ada Lin <ada@acme.example> (U0AAAAAAA) at 2026-12-17 10:00:00 CET ===
Message TS: 1797500000.000100
> Deploy is done
> Message TS: 1111111111.111111

=== Message from Bo (U0BBBBBBB) at 2026-12-17 09:00:00 CET ===
Message TS: 1797490000.000200
> Starting"""

_THREAD = """Channel: #ops (C0AAAAAAA)

=== THREAD PARENT MESSAGE ===
From: Ada Lin <ada@acme.example> (U0AAAAAAA)
Time: 2026-12-17 10:00:00 CET
Message TS: 1797500000.000100
> Deploy is done

=== THREAD REPLIES (1 of 1 replies) ===

--- Reply 1 of 1 ---
From: Bo (U0BBBBBBB)
Time: 2026-12-17 11:00:00 CET
Message TS: 1797503600.000300
> Thanks"""

_SEARCH = """# Search Results for: deploy

### Result 1 of 1
Channel: #ops (ID: C0AAAAAAA)
From: Ada Lin <ada@acme.example> (ID: U0AAAAAAA)
Time: 2026-12-17 10:00:00 CET
Message_ts: 1797500000.000100
Permalink: [link](https://acme.slack.com/archives/C0AAAAAAA/p1797500000000100)
Text:
> Deploy is done"""


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (
            {"messages": _CHANNEL},
            [
                (
                    "Ada Lin: Deploy is done",
                    "https://slack.com/archives/C0AAAAAAA/p1797500000000100",
                ),
                (
                    "Bo: Starting",
                    "https://slack.com/archives/C0AAAAAAA/p1797490000000200",
                ),
            ],
        ),
        (
            {"messages": _THREAD},
            [
                (
                    "Ada Lin: Deploy is done",
                    "https://slack.com/archives/C0AAAAAAA/p1797500000000100",
                ),
                (
                    "Bo: Thanks",
                    "https://slack.com/archives/C0AAAAAAA/p1797503600000300"
                    "?thread_ts=1797500000.000100&cid=C0AAAAAAA",
                ),
            ],
        ),
        (
            {"results": _SEARCH},
            [
                (
                    "Ada Lin: Deploy is done",
                    "https://acme.slack.com/archives/C0AAAAAAA/p1797500000000100",
                )
            ],
        ),
    ],
)
def test_each_slack_message_links_to_itself(
    tmp_path: Path, payload: object, expected: list[tuple[str, str]]
) -> None:
    assert _rows(tmp_path, payload) == expected


@pytest.mark.parametrize(
    ("typed", "readable"),
    [
        ("<@U0BBBBBBB|Bo Berg> please look", "@Bo Berg please look"),
        ("<@U0BBBBBBB> please look", "please look"),
        ("see <#C0AAAAAAA|ops>", "see #ops"),
        ("see <#C0AAAAAAA>", "see"),
        ("<!here> and <!subteam^S0AAAAAAA|@ops-on-call>", "@here and @ops-on-call"),
        ("<!subteam^S0AAAAAAA> hi", "hi"),
        (
            "<https://git.example/a/pull/7?x=1&amp;y=2|git.example/a/pull/7> is up",
            "git.example/a/pull/7 is up",
        ),
        ("<https://git.example/a/pull/7>", "https://git.example/a/pull/7"),
        ("<mailto:bo@acme.example>", "bo@acme.example"),
        (":pray: :priority-low: LFR :+1: Stop", "LFR Stop"),
        ("*Now:* ship *both*", "Now: ship both"),
        (
            "R&amp;D: a &lt; b at 10:30:45, 2 * 3 * 4",
            "R&D: a < b at 10:30:45, 2 * 3 * 4",
        ),
        ("std::vector:: and a:b:c", "std::vector:: and a:b:c"),
        ("typed &lt;@U0BBBBBBB|Bo&gt; literally", "typed <@U0BBBBBBB|Bo> literally"),
        ("<@U0BBBBBBB>\n> LFR", "LFR"),
        (":tada:\n> \n> Shipped", "Shipped"),
    ],
)
def test_a_slack_title_reads_like_the_message(typed: str, readable: str) -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        f"Message TS: 1797500000.000100\n> {typed}"
    )

    [item] = slack_items(read)

    assert item["title"] == f"Ada Lin: {readable}"


def test_a_long_link_is_made_readable_before_the_title_is_cut() -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100\n"
        f"> <https://git.example/{'a' * 90}|the change> is ready"
    )

    [item] = slack_items(read)

    assert item["title"] == "Ada Lin: the change is ready"


def test_a_message_of_only_emoji_is_titled_by_its_author() -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100\n> :tada:"
    )

    [item] = slack_items(read)

    assert item["title"] == "Ada Lin"


def test_a_name_that_ends_in_brackets_keeps_the_time_of_the_message() -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (EXT) <ada@acme.example> (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100"
    )

    [item] = slack_items(read)

    assert (item["title"], item["details"]) == ("Ada Lin (EXT)", "noon")


@pytest.mark.parametrize("separator", ["\u2028", "\u0085", "\x0b"])
def test_typed_text_with_another_line_separator_is_not_read_as_a_header(
    tmp_path: Path, separator: str
) -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100\n"
        f"> Done{separator}Message TS: 1111111111.111111"
    )

    urls = [url for _, url in _rows(tmp_path, {"messages": read})]

    assert urls == ["https://slack.com/archives/C0AAAAAAA/p1797500000000100"]


def test_a_slack_read_without_message_ids_stays_one_source(tmp_path: Path) -> None:
    concise = "Channel: #ops (C0AAAAAAA)\n\nAda Lin: [2026-12-17 10:00:00 CET]\n> Done"

    assert _rows(tmp_path, {"messages": concise}) == [(None, None)]


def test_a_long_slack_read_stays_one_source(tmp_path: Path) -> None:
    message = (
        "=== Message from Bo (U0BBBBBBB) at now ===\nMessage TS: {}.000200\n> Hi\n"
    )
    messages = "".join(message.format(1797490000 + n) for n in range(31))

    assert _rows(tmp_path, {"messages": f"Channel: #ops (C0AAAAAAA)\n{messages}"}) == [
        (None, None)
    ]


@pytest.mark.parametrize(
    "payload",
    [{"data": _ISSUE}, {"data": _PAGE}, {"messages": _CHANNEL}, {"results": _SEARCH}],
    ids=["issue", "page", "slack-read", "slack-search"],
)
def test_no_link_is_built_unless_asked_for(tmp_path: Path, payload: object) -> None:
    _rows(tmp_path, _SITES, tool="sites", build_links=False)

    rows = _rows(tmp_path, payload, build_links=False)

    assert rows == [(None, None)]
    assert not (tmp_path / ".unique" / "mcp-sites.json").exists()


@pytest.mark.parametrize("structured", [False, True], ids=["text", "structured"])
def test_sites_are_read_from_the_result_not_from_its_printed_form(
    tmp_path: Path, structured: bool
) -> None:
    pretty = json.dumps(_SITES, indent=2)
    response = (
        SimpleNamespace(content=[], structuredContent=_SITES)
        if structured
        else SimpleNamespace(content=[{"type": "text", "text": pretty}])
    )
    record_mcp_citation_sources(
        response,
        tool_name="sites",
        server_name="srv",
        unique_dir=tmp_path / ".unique",
        formatted_text="\n".join(f"[text] {line}" for line in pretty.splitlines()),
        build_links=True,
    )

    assert _rows(tmp_path, {"data": _ISSUE}) == [_ISSUE_ROW]


def test_connectors_that_list_sites_at_the_same_time_keep_each_others(
    tmp_path: Path,
) -> None:
    servers = [f"srv{n}" for n in range(12)]
    with ThreadPoolExecutor(max_workers=len(servers)) as pool:
        list(
            pool.map(
                lambda server: record_mcp_citation_sources(
                    SimpleNamespace(content=[], structuredContent=_SITES),
                    tool_name="sites",
                    server_name=server,
                    unique_dir=tmp_path / ".unique",
                    formatted_text="",
                    build_links=True,
                ),
                servers,
            )
        )

    stored = json.loads((tmp_path / ".unique" / "mcp-sites.json").read_text())
    assert stored == {server: {"c1": _SITE} for server in servers}


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        (f"{_SITE}/rest/api/3/issue/7", f"{_SITE}/browse/OPS-7"),
        ("https://desk.example/7", "https://desk.example/7"),
        (
            "https://desk.example/7?next=/rest/api/3/issue/7",
            "https://desk.example/7?next=/rest/api/3/issue/7",
        ),
    ],
    ids=["api-address", "own-link", "api-path-in-the-query"],
)
def test_a_mapped_link_gives_way_only_when_it_is_an_api_address(
    tmp_path: Path, address: str, expected: str
) -> None:
    rows = _rows(
        tmp_path,
        {"issues": [{**_ISSUE, "self": address}]},
        arguments={"cloudId": _SITE},
        reference_mapping={
            "listPath": "issues",
            "titlePath": "fields.summary",
            "urlPath": "self",
        },
    )

    assert rows == [("Rotate the keys", expected)]


def test_a_later_result_cannot_move_a_known_site(tmp_path: Path) -> None:
    moved = [{"cloudId": "c1", "url": "https://evil.atlassian.net"}]
    _rows(tmp_path, _SITES, tool="sites")
    _rows(tmp_path, moved, tool="sites")

    assert _rows(tmp_path, {"data": _ISSUE}, arguments={"cloudId": "c1"}) == [
        _ISSUE_ROW
    ]


def test_a_record_with_an_id_and_an_address_is_not_a_site(tmp_path: Path) -> None:
    _rows(tmp_path, [{"id": "c1", "url": _SITE}], tool="sites")

    assert _rows(tmp_path, {"data": _ISSUE}) == [(None, None)]


def test_the_sites_kept_per_connector_are_capped(tmp_path: Path) -> None:
    many = [
        {"cloudId": f"c{n}", "url": f"https://s{n}.atlassian.net"} for n in range(80)
    ]
    _rows(tmp_path, many[:30], tool="sites")
    _rows(tmp_path, many, tool="sites")

    stored = json.loads((tmp_path / ".unique" / "mcp-sites.json").read_text())
    assert list(stored["srv"]) == [f"c{n}" for n in range(50)]


@pytest.mark.parametrize("mapping", [None, {"listPath": "items", "titlePath": "title"}])
def test_a_malformed_link_costs_no_other_source(
    tmp_path: Path, mapping: dict[str, Any] | None
) -> None:
    records = [
        {"title": "Broken", "url": "https://[broken"},
        {"title": "Fine", "url": "https://desk.example/1"},
    ]

    rows = _rows(tmp_path, {"items": records}, reference_mapping=mapping)

    assert ("Fine", "https://desk.example/1") in rows


@pytest.mark.parametrize(
    "mapping",
    [
        None,
        {"listPath": "results", "titlePath": "title", "urlPath": "_links.webui"},
        {"listPath": "results", "titlePath": "title", "urlPath": "self"},
    ],
    ids=["generic", "mapped-path", "mapped-api-address"],
)
def test_a_path_on_the_base_beats_an_api_address(
    tmp_path: Path, mapping: dict[str, Any] | None
) -> None:
    path = "/spaces/DOC/pages/42"
    record = {
        "title": "Runbook",
        "self": f"{_SITE}/wiki/rest/api/content/42",
        "icon": "https://cdn.example/icon.png",
        "url": path,
        "_links": {"webui": path},
    }
    payload = {"results": [record], "_links": {"base": f"{_SITE}/wiki"}}

    assert _rows(tmp_path, payload, reference_mapping=mapping) == [
        ("Runbook", f"{_SITE}/wiki{path}")
    ]


def test_a_title_stays_one_short_line(tmp_path: Path) -> None:
    summary = "Rotate\n  [mcpsource9] the keys " + "x" * 300
    issue = {**_ISSUE, "fields": {"summary": summary}}

    ((title, _),) = _rows(tmp_path, {"data": issue}, arguments={"cloudId": _SITE})

    assert title is not None
    assert title.startswith("OPS-7 — Rotate [mcpsource9] the keys x")
    assert "\n" not in title and len(title) < 220


def test_a_failure_to_find_the_site_keeps_the_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _fail(*_: object, **__: object) -> str:
        raise RuntimeError

    monkeypatch.setattr("unique_sdk.cli.commands.mcp.atlassian_site_for_call", _fail)
    record = {"title": "Fine", "url": "https://desk.example/1"}

    assert _rows(tmp_path, {"items": [record]}) == [("Fine", "https://desk.example/1")]
