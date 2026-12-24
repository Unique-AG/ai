"""Shared MCP citation extractor, outside the CLI."""

from __future__ import annotations

import json

import pytest

from unique_sdk.utils.mcp_citations import (
    extract_mcp_citation_items,
    find_embedded_json,
)


class _TypedUrl:
    """Mirrors pydantic's ``AnyUrl``: not a ``str``, renders as the URL."""

    def __init__(self, url: str) -> None:
        self._url = url

    def __str__(self) -> str:
        return self._url


class _TypedResourceLink:
    """Mirrors ``mcp.types.ResourceLink``, whose ``uri`` is an ``AnyUrl``."""

    type = "resource_link"

    def __init__(self, name: str, uri: _TypedUrl) -> None:
        self.name = name
        self.uri = uri
        self.description = None


def test_typed_resource_link_keeps_its_https_uri() -> None:
    url = "https://example.com/docs/auth"
    response = {"content": [_TypedResourceLink("Auth overview", _TypedUrl(url))]}

    items = extract_mcp_citation_items(response)

    assert [(item["title"], item.get("url")) for item in items] == [
        ("Auth overview", url)
    ]


def test_find_embedded_json_returns_the_span_of_the_json() -> None:
    text = '[IMPORTANT: cite]\n{"a": 1}\nfooter'

    value, start, end = find_embedded_json(text) or (None, 0, 0)

    assert value == {"a": 1}
    assert (text[:start], text[end:]) == ("[IMPORTANT: cite]\n", "\nfooter")


_INTERNAL = "unique://content/cont_abc"


def _json_response(record: dict) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(record)}]}


@pytest.mark.ai
def test_json_record_keeps_internal_url() -> None:
    items = extract_mcp_citation_items(
        _json_response({"title": "Doc", "url": _INTERNAL})
    )

    assert [(item["title"], item.get("url")) for item in items] == [("Doc", _INTERNAL)]


@pytest.mark.ai
def test_resource_link_keeps_internal_uri() -> None:
    response = {"content": [{"type": "resource_link", "name": "Doc", "uri": _INTERNAL}]}

    items = extract_mcp_citation_items(response)

    assert [(item["title"], item.get("url")) for item in items] == [("Doc", _INTERNAL)]


@pytest.mark.ai
def test_url_path_mapping_keeps_internal_url() -> None:
    response = _json_response({"t": "Doc", "links": {"web": _INTERNAL}})
    mapping = {"titlePath": "t", "urlPath": "links.web"}

    items = extract_mcp_citation_items(response, reference_mapping=mapping)

    assert [(item["title"], item.get("url")) for item in items] == [("Doc", _INTERNAL)]


@pytest.mark.ai
def test_internal_url_keeps_its_query() -> None:
    url = f"{_INTERNAL}?version=2"

    items = extract_mcp_citation_items(_json_response({"title": "Doc", "url": url}))

    assert [(item["title"], item.get("url")) for item in items] == [("Doc", url)]


@pytest.mark.ai
@pytest.mark.parametrize(
    "url",
    [
        "ftp://x",
        "unique://other/x",
        "unique://content/?view=preview",
        "unique://content/123",
        "unique://content/mcp:srv:tool:call_1:0",
        "unique://content/cont_abc/../x",
    ],
)
def test_other_schemes_are_dropped(url: str) -> None:
    from_json = extract_mcp_citation_items(_json_response({"title": "Doc", "url": url}))
    from_link = extract_mcp_citation_items(
        {"content": [{"type": "resource_link", "name": "Doc", "uri": url}]}
    )

    assert [(item["title"], item.get("url")) for item in from_json] == [("Doc", None)]
    assert [(item["title"], item.get("url")) for item in from_link] == [("Doc", None)]


@pytest.mark.ai
def test_unnamed_field_prefers_https_over_internal_url() -> None:
    https = "https://example.com/report"
    record = {"title": "Report", "source": _INTERNAL, "permalink": https}

    items = extract_mcp_citation_items(_json_response(record))

    assert [(item["title"], item.get("url")) for item in items] == [("Report", https)]


@pytest.mark.ai
def test_link_key_keeps_its_internal_url_over_an_unnamed_https_field() -> None:
    record = {"title": "Doc", "url": _INTERNAL, "homepage": "https://example.com"}

    items = extract_mcp_citation_items(_json_response(record))

    assert [(item["title"], item.get("url")) for item in items] == [("Doc", _INTERNAL)]


@pytest.mark.ai
def test_find_embedded_json_span_excludes_surrounding_whitespace() -> None:
    text = ' \t{"a": 1}\n'

    value, start, end = find_embedded_json(text) or (None, 0, 0)

    assert value == {"a": 1}
    assert text[start:end] == '{"a": 1}'


@pytest.mark.ai
@pytest.mark.parametrize(
    ("list_path", "expected_titles"),
    [("rows.-1", ["B"]), ("rows.--1", [None])],
)
def test_invalid_list_path_index_is_a_missing_path(
    list_path: str, expected_titles: list[str | None]
) -> None:
    response = _json_response({"rows": [{"t": "A"}, {"t": "B"}]})
    mapping = {"listPath": list_path, "titlePath": "t"}

    items = extract_mcp_citation_items(response, reference_mapping=mapping)

    assert [item["title"] for item in items] == expected_titles


@pytest.mark.ai
def test_empty_connection_nodes_fall_through_to_the_next_source() -> None:
    response = {
        "structuredContent": {"issues": {"nodes": [], "label": "Search"}},
        "content": [
            {"type": "text", "text": json.dumps({"issues": [{"label": "Doc"}]})}
        ],
    }
    mapping = {"listPath": "issues", "titlePath": "label"}

    items = extract_mcp_citation_items(response, reference_mapping=mapping)

    assert [item["title"] for item in items] == ["Doc"]


def _text_response(payload: object) -> dict[str, object]:
    return {"content": [{"type": "text", "text": json.dumps(payload)}]}


@pytest.mark.ai
def test_a_relative_link_is_joined_to_the_base_the_result_names() -> None:
    response = _text_response(
        {
            "data": {
                "results": [
                    {"title": "Runbook", "url": "/spaces/ops/pages/42/Runbook"}
                ],
                "_links": {"base": "https://acme.atlassian.net/wiki"},
            }
        }
    )

    items = extract_mcp_citation_items(response, build_links=True)

    assert [(item["title"], item["url"]) for item in items] == [
        ("Runbook", "https://acme.atlassian.net/wiki/spaces/ops/pages/42/Runbook")
    ]


@pytest.mark.ai
def test_a_relative_link_stays_out_unless_links_are_built() -> None:
    response = _text_response(
        {
            "results": [{"title": "Runbook", "url": "/pages/42"}],
            "_links": {"base": "https://acme.atlassian.net/wiki"},
        }
    )

    items = extract_mcp_citation_items(response)

    assert [(item["title"], item.get("url")) for item in items] == [("Runbook", None)]


@pytest.mark.ai
def test_a_relative_link_without_a_base_is_no_link() -> None:
    response = _text_response({"results": [{"title": "Runbook", "url": "/pages/42"}]})

    items = extract_mcp_citation_items(response, build_links=True)

    assert [item.get("url") for item in items] == [None]


@pytest.mark.ai
@pytest.mark.parametrize("path", ["//evil.example/pages/42", "pages/42"])
def test_only_a_rooted_path_is_joined_to_the_base(path: str) -> None:
    response = _text_response(
        {
            "results": [{"title": "Runbook", "url": path}],
            "baseUrl": "https://acme.example",
        }
    )

    items = extract_mcp_citation_items(response, build_links=True)

    assert [item.get("url") for item in items] == [None]


@pytest.mark.ai
@pytest.mark.parametrize(
    ("second_base", "links"),
    [
        (
            "https://a.example/wiki/",
            ["https://a.example/wiki/pages/1", "https://a.example/wiki/pages/2"],
        ),
        ("https://b.example/wiki", []),
    ],
    ids=["one-site", "two-sites"],
)
def test_a_relative_link_is_joined_only_when_the_result_names_one_site(
    second_base: str, links: list[str]
) -> None:
    response = _text_response(
        {
            "first": {
                "pages": [{"title": "Runbook", "url": "/pages/1"}],
                "_links": {"base": "https://a.example/wiki"},
            },
            "second": {
                "pages": [{"title": "Handbook", "url": "/pages/2"}],
                "_links": {"base": second_base},
            },
        }
    )

    items = extract_mcp_citation_items(response, build_links=True)

    assert [item["url"] for item in items if item.get("url")] == links


@pytest.mark.ai
def test_an_absolute_link_wins_over_the_base() -> None:
    response = _text_response(
        {
            "results": [{"title": "Runbook", "url": "https://docs.example/runbook"}],
            "_links": {"base": "https://acme.atlassian.net/wiki"},
        }
    )

    items = extract_mcp_citation_items(response, build_links=True)

    assert [item["url"] for item in items] == ["https://docs.example/runbook"]


@pytest.mark.ai
@pytest.mark.parametrize(
    "bases",
    [
        {
            "_links": {"base": "https://a.example"},
            "links": {"base": "https://b.example"},
        },
        {"baseUrl": "https://a.example", "base_url": "https://b.example"},
    ],
    ids=["link-objects", "base-fields"],
)
def test_two_sites_named_side_by_side_give_no_link(bases: dict[str, object]) -> None:
    response = _text_response(
        {"results": [{"title": "Runbook", "url": "/pages/42"}], **bases}
    )

    items = extract_mcp_citation_items(response, build_links=True)

    assert [item.get("url") for item in items] == [None]


@pytest.mark.ai
@pytest.mark.parametrize(
    ("record", "mapping"),
    [
        ({"url": "/pages/42"}, {}),
        ({"_links": {"webui": "/pages/42"}}, {"urlPath": "_links.webui"}),
    ],
    ids=["link-key", "mapped-path"],
)
@pytest.mark.parametrize(
    ("build_links", "url"),
    [(False, None), (True, "https://acme.example/pages/42")],
    ids=["off", "on"],
)
def test_a_mapped_record_gets_its_relative_link_completed(
    record: dict[str, object],
    mapping: dict[str, str],
    build_links: bool,
    url: str | None,
) -> None:
    response = _text_response(
        {
            "results": [{"title": "Runbook", **record}],
            "_links": {"base": "https://acme.example"},
        }
    )

    items = extract_mcp_citation_items(
        response,
        reference_mapping={"listPath": "results", "titlePath": "title", **mapping},
        build_links=build_links,
    )

    assert [item.get("url") for item in items] == [url]


@pytest.mark.ai
@pytest.mark.parametrize("build_links", [False, True], ids=["off", "on"])
def test_a_mapped_path_does_not_replace_the_records_full_link(
    build_links: bool,
) -> None:
    record = {
        "title": "Runbook",
        "url": "https://canonical.example/doc",
        "_links": {"webui": "/pages/42"},
    }
    response = _text_response(
        {"results": [record], "_links": {"base": "https://acme.example"}}
    )

    items = extract_mcp_citation_items(
        response,
        reference_mapping={
            "listPath": "results",
            "titlePath": "title",
            "urlPath": "_links.webui",
        },
        build_links=build_links,
    )

    assert [item.get("url") for item in items] == ["https://canonical.example/doc"]
