from unique_sdk.api_resources._analytics_order import AnalyticsOrder


def test_analytics_type_values__include_api_requests() -> None:
    """
    Purpose: Verify the API_REQUESTS analytics type is exposed by the SDK.
    Why this matters: Callers use ANALYTICS_TYPE_VALUES for validation and dropdowns.
    Setup summary: Read the class constant built from AnalyticsTypeLiteral.
    """
    assert "API_REQUESTS" in AnalyticsOrder.ANALYTICS_TYPE_VALUES


def test_analytics_type_values__are_sorted_and_unique() -> None:
    """
    Purpose: Verify the analytics type list stays sorted without duplicates.
    Why this matters: Keeps the list easy to compare with the backend enum.
    Setup summary: Compare the tuple with its sorted, de-duplicated form.
    """
    values = AnalyticsOrder.ANALYTICS_TYPE_VALUES
    assert list(values) == sorted(set(values))
