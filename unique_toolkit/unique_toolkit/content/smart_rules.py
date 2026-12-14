import json
import re
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Annotated, Any, Dict, List, Self, Union

from pydantic import AliasChoices, BaseModel, BeforeValidator, Field, PlainSerializer
from pydantic.config import ConfigDict
from pydantic.json_schema import WithJsonSchema


class Operator(str, Enum):
    EQUALS = "equals"
    NOT_EQUALS = "notEquals"
    GREATER_THAN = "greaterThan"
    GREATER_THAN_OR_EQUAL = "greaterThanOrEqual"
    LESS_THAN = "lessThan"
    LESS_THAN_OR_EQUAL = "lessThanOrEqual"
    IN = "in"
    NOT_IN = "notIn"
    OVERLAPS = "overlaps"
    NOT_OVERLAPS = "notOverlaps"
    CONTAINS = "contains"
    NOT_CONTAINS = "notContains"
    IS_NULL = "isNull"
    IS_NOT_NULL = "isNotNull"
    IS_EMPTY = "isEmpty"
    IS_NOT_EMPTY = "isNotEmpty"
    NESTED = "nested"


class BaseStatement(BaseModel):
    model_config = ConfigDict(serialize_by_alias=True)

    def with_variables(
        self,
        user_metadata: Mapping[str, Union[str, int, bool]],
        tool_parameters: Mapping[str, Union[str, int, bool]],
    ) -> Self:
        return self._fill_in_variables(user_metadata, tool_parameters)

    def is_compiled(self) -> bool:
        # Serialize the object to json string
        json_str = self.model_dump_json()
        # Check if the json string has <T> or <T+> or <T-> or <toolParameters or <userMetadata
        return (
            "<T>" in json_str
            or "<T+" in json_str
            or "<T-" in json_str
            or "<toolParameters" in json_str
            or "<userMetadata" in json_str
        )

    def _fill_in_variables(
        self,
        user_metadata: Mapping[str, Union[str, int, bool]],
        tool_parameters: Mapping[str, Union[str, int, bool]],
    ) -> Self:
        return self.model_copy()

    def to_dict(self) -> dict[str, Any]:
        """Convert to wire-format JSON dict (uses serialization aliases)."""
        return self.model_dump(mode="json")


class Statement(BaseStatement):
    operator: Operator
    value: Union[str, int, bool, list[str], "AndStatement", "OrStatement"]
    path: List[str] = Field(default_factory=list)

    def _fill_in_variables(
        self,
        user_metadata: Mapping[str, Union[str, int, bool]],
        tool_parameters: Mapping[str, Union[str, int, bool]],
    ) -> Self:
        new_stmt = self.model_copy()
        new_stmt.value = eval_operator(self, user_metadata, tool_parameters)
        return new_stmt


class AndStatement(BaseStatement):
    and_list: List[Union["Statement", "AndStatement", "OrStatement"]] = Field(
        validation_alias=AliasChoices("and", "and_list"), serialization_alias="and"
    )

    def _fill_in_variables(
        self,
        user_metadata: Mapping[str, Union[str, int, bool]],
        tool_parameters: Mapping[str, Union[str, int, bool]],
    ) -> Self:
        new_stmt = self.model_copy()
        new_stmt.and_list = [
            sub_query._fill_in_variables(user_metadata, tool_parameters)
            for sub_query in self.and_list
        ]
        return new_stmt


class OrStatement(BaseStatement):
    or_list: List[Union["Statement", "AndStatement", "OrStatement"]] = Field(
        validation_alias=AliasChoices("or", "or_list"), serialization_alias="or"
    )

    def _fill_in_variables(
        self,
        user_metadata: Mapping[str, Union[str, int, bool]],
        tool_parameters: Mapping[str, Union[str, int, bool]],
    ) -> Self:
        new_stmt = self.model_copy()
        new_stmt.or_list = [
            sub_query._fill_in_variables(user_metadata, tool_parameters)
            for sub_query in self.or_list
        ]
        return new_stmt


# Update the forward references
Statement.model_rebuild()
AndStatement.model_rebuild()
OrStatement.model_rebuild()


UniqueQL = Union[Statement, AndStatement, OrStatement]


def is_array_of_strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def eval_operator(
    query: Statement,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
) -> Any:
    if query.operator in [
        Operator.EQUALS,
        Operator.NOT_EQUALS,
        Operator.GREATER_THAN,
        Operator.GREATER_THAN_OR_EQUAL,
        Operator.LESS_THAN,
        Operator.LESS_THAN_OR_EQUAL,
        Operator.CONTAINS,
        Operator.NOT_CONTAINS,
    ]:
        return binary_operator(query.value, user_metadata, tool_parameters)
    elif query.operator in [Operator.IS_NULL, Operator.IS_NOT_NULL]:
        return null_operator(query.value, user_metadata, tool_parameters)
    elif query.operator in [Operator.IS_EMPTY, Operator.IS_NOT_EMPTY]:
        return empty_operator(query.operator, user_metadata, tool_parameters)
    elif query.operator == Operator.NESTED:
        return eval_nested_operator(query.value, user_metadata, tool_parameters)
    elif query.operator in [
        Operator.IN,
        Operator.NOT_IN,
        Operator.OVERLAPS,
        Operator.NOT_OVERLAPS,
    ]:
        return array_operator(query.value, user_metadata, tool_parameters)
    else:
        raise ValueError(f"Operator {query.operator} not supported")


def eval_nested_operator(
    value: Any,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
) -> Union[AndStatement, OrStatement]:
    if not isinstance(value, (AndStatement, OrStatement)):
        raise ValueError("Nested operator must be an AndStatement or OrStatement")
    return value._fill_in_variables(user_metadata, tool_parameters)


def binary_operator(
    value: Any,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
) -> Any:
    return replace_variables(value, user_metadata, tool_parameters)


def array_operator(
    value: Any,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
) -> Any:
    if is_array_of_strings(value):
        return [
            replace_variables(item, user_metadata, tool_parameters) for item in value
        ]
    return value


def null_operator(
    value: Any,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
) -> Any:
    return value  # do nothing for now. No variables to replace


def empty_operator(
    operator: Operator,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
) -> Any:
    """Handle IS_EMPTY and IS_NOT_EMPTY operators."""
    if operator == Operator.IS_EMPTY:
        return ""
    elif operator == Operator.IS_NOT_EMPTY:
        return "not_empty"
    return None


def calculate_current_date() -> str:
    """Calculate current date in UTC with seconds precision."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def calculate_earlier_date(input_str: str) -> str:
    match = re.search(r"<T-(\d+)>", input_str)
    if not match:
        return calculate_current_date()  # Return current date if no match
    days = int(match.group(1))
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(
        timespec="seconds"
    )


def calculate_later_date(input_str: str) -> str:
    match = re.search(r"<T\+(\d+)>", input_str)  # Note: escaped + in regex
    if not match:
        return calculate_current_date()  # Return current date if no match
    days = int(match.group(1))
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat(
        timespec="seconds"
    )


_VARIABLE_PLACEHOLDER_PATTERN = re.compile(r"<(?:toolParameters|userMetadata)\.")


def replace_variables(
    value: Any,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
    is_fallback_of_dynamic_value: bool = False,
) -> Any:
    """Resolve variables in ``value``.

    Only values derived from a ``<toolParameters.*>`` / ``<userMetadata.*>``
    variable (including every element of a ``||`` fallback chain that contains
    one) are coerced to ``int`` / ``bool``. Literal strings such as
    ``"412031870"`` or ``"true"`` stay strings, mirroring the backend
    smart-rules processor (UN-28298).
    """
    if isinstance(value, str):
        coerce = is_fallback_of_dynamic_value or bool(
            _VARIABLE_PLACEHOLDER_PATTERN.search(value)
        )
        if "||" in value:
            return get_fallback_values(value, user_metadata, tool_parameters, coerce)
        elif value == "<T>":
            return calculate_current_date()
        elif "<T-" in value:
            return calculate_earlier_date(value)
        elif "<T+" in value:
            return calculate_later_date(value)

        value = replace_tool_parameters_patterns(value, tool_parameters)
        value = replace_user_metadata_patterns(value, user_metadata)

        if value == "" or not coerce:
            return value
        try:
            return int(value)
        except ValueError:
            if value.lower() in ["true", "false"]:
                return value.lower() == "true"
            return value
    return value


def replace_tool_parameters_patterns(
    value: str, tool_parameters: Mapping[str, Union[str, int, bool]]
) -> str:
    def replace_match(match):
        param_name = match.group(1)
        return str(tool_parameters.get(param_name, ""))

    return re.sub(r"<toolParameters\.(\w+)>", replace_match, value)


def replace_user_metadata_patterns(
    value: str, user_metadata: Mapping[str, Union[str, int, bool]]
) -> str:
    def replace_match(match):
        param_name = match.group(1)
        return str(user_metadata.get(param_name, ""))

    return re.sub(r"<userMetadata\.(\w+)>", replace_match, value)


def get_fallback_values(
    value: str,
    user_metadata: Mapping[str, Union[str, int, bool]],
    tool_parameters: Mapping[str, Union[str, int, bool]],
    coerce: bool = False,
) -> Any:
    values = value.split("||")
    # A chain containing a variable is variable-derived as a whole, even when
    # the helper is called directly with the default ``coerce=False``.
    coerce = coerce or bool(_VARIABLE_PLACEHOLDER_PATTERN.search(value))
    for val in values:
        data = replace_variables(val, user_metadata, tool_parameters, coerce)
        if data != "":
            return data
    return values


def parse_uniqueql(json_data: Dict[str, Any]) -> UniqueQL:
    if "operator" in json_data:
        return Statement.model_validate(json_data)
    elif "or" in json_data:
        return OrStatement.model_validate(
            {"or": [parse_uniqueql(item) for item in json_data["or"]]}
        )
    elif "and" in json_data:
        return AndStatement.model_validate(
            {"and": [parse_uniqueql(item) for item in json_data["and"]]}
        )
    else:
        raise ValueError("Invalid UniqueQL format")


def parse_uniqueql_input(v: Any) -> UniqueQL | None:
    """Parse config/API input (JSON string, dict, or model) into a UniqueQL model."""
    if v is None:
        return None
    if isinstance(v, (Statement, AndStatement, OrStatement)):
        return v
    if isinstance(v, str):
        if v.strip() == "":
            return None
        try:
            v = json.loads(v)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON: {e}") from e
    if isinstance(v, dict):
        return parse_uniqueql(v)
    raise ValueError(f"Expected JSON string or dict, got {type(v).__name__}")


def uniqueql_to_dict(
    value: UniqueQL | Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Convert a UniqueQL model (or wire dict) to a JSON-serializable dict for APIs."""
    if value is None:
        return None
    if isinstance(value, BaseStatement):
        return value.to_dict()
    return dict(value)


def _serialize_uniqueql_field(value: UniqueQL | None) -> dict[str, Any] | None:
    return None if value is None else value.to_dict()


_UNIQUEQL_JSON_SCHEMA = {
    "anyOf": [
        {"type": "string", "title": "UniqueQL (JSON)"},
        {"type": "null", "title": "Deactivated", "description": "None"},
    ]
}

UniqueQLField = Annotated[
    UniqueQL | None,
    BeforeValidator(parse_uniqueql_input),
    WithJsonSchema(_UNIQUEQL_JSON_SCHEMA),
    PlainSerializer(
        _serialize_uniqueql_field,
        when_used="json",
        return_type=dict[str, Any] | None,
    ),
]
