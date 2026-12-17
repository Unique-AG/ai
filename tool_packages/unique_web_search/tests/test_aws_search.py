from unique_web_search.services.search_engine.aws import trim_aws_query


def test_trim_aws_query_keeps_a_prefix_that_ends_on_a_word() -> None:
    query = "find " + "x" * 195 + " more"
    assert trim_aws_query(query) == "find " + "x" * 195


def test_trim_aws_query_keeps_short_queries() -> None:
    assert trim_aws_query("Swiss National Bank") == "Swiss National Bank"


def test_trim_aws_query_cuts_on_a_word_boundary() -> None:
    query = ("alpha " * 50).strip()
    trimmed = trim_aws_query(query)
    assert len(trimmed) <= 200
    assert not trimmed.endswith(" ")
    assert trimmed.endswith("alpha")
