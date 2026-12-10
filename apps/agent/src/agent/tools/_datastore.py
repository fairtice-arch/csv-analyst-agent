"""The in-session CSV store and the fixed pandas operations behind the data tools.

Datasets live in a module-level dict, so they stay loaded for the whole session and follow-up
questions reuse them without re-fetching from Drive. Every operation here is a fixed rule: no
generated code runs at any point.
"""

import json
import math
from typing import Any, Literal

import pandas as pd
from pydantic import BaseModel, Field

from mistralai import agents

PREVIEW_ROWS = 5
DEFAULT_PREVIEW_LIMIT = 10
DEFAULT_GROUP_LIMIT = 50
MAX_GROUP_LIMIT = 500

_FILTER_OPS = (
    "eq",
    "ne",
    "gt",
    "gte",
    "lt",
    "lte",
    "contains",
    "starts_with",
    "ends_with",
    "in",
    "not_in",
    "between",
    "is_null",
    "not_null",
)
_AGG_FUNCS = ("count", "nunique", "sum", "mean", "median", "min", "max")


FilterOp = Literal[
    "eq",
    "ne",
    "gt",
    "gte",
    "lt",
    "lte",
    "contains",
    "starts_with",
    "ends_with",
    "in",
    "not_in",
    "between",
    "is_null",
    "not_null",
]
AggFunc = Literal["count", "nunique", "sum", "mean", "median", "min", "max"]


class Filter(BaseModel):
    """One row filter condition."""

    column: str = Field(description="Column name to filter on.")
    op: FilterOp = Field(description="Comparison operator.")
    value: Any = Field(
        default=None,
        description=(
            "Right-hand side: scalar for comparisons and contains, a list for in/not_in and "
            "between (two bounds), nothing for is_null/not_null."
        ),
    )


class Aggregation(BaseModel):
    """One group aggregation."""

    column: str = Field(description='Column to aggregate, or "*" with func "count" for row counts.')
    func: AggFunc = Field(description="Aggregation function.")


_STORE: dict[str, pd.DataFrame] = {}


def store_dataset(name: str, frame: pd.DataFrame) -> None:
    _STORE[name] = frame


def has_dataset(name: str) -> bool:
    return name in _STORE


def get_dataset(name: str) -> pd.DataFrame:
    if name not in _STORE:
        raise agents.ToolError(
            f"No dataset named {name!r} is loaded. Load it with load_csv first; loaded datasets: "
            f"{sorted(_STORE) or 'none'}."
        )
    return _STORE[name]


def require_columns(frame: pd.DataFrame, names: list[str]) -> None:
    missing = [name for name in names if name not in frame.columns]
    if missing:
        raise agents.ToolError(
            f"Column(s) {missing} not found. Available columns: {list(frame.columns)}."
        )


def _numeric(series: pd.Series, context: str) -> pd.Series:
    try:
        return pd.to_numeric(series, errors="raise")
    except (ValueError, TypeError):
        raise agents.ToolError(
            f"{context}: column {series.name!r} is not numeric (dtype {series.dtype})."
        ) from None


def _coerced_scalar(value: Any, context: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        raise agents.ToolError(f"{context}: value {value!r} is not a number.") from None


def filter_mask(frame: pd.DataFrame, condition: Filter) -> pd.Series:
    column, op = condition.column, condition.op
    require_columns(frame, [column])
    series = frame[column]
    context = f"filter {column} {op}"

    if op == "is_null":
        return series.isna()
    if op == "not_null":
        return series.notna()
    if op in ("contains", "starts_with", "ends_with"):
        text = series.astype("string")
        needle = str(condition.value)
        if op == "contains":
            return text.str.contains(needle, case=False, regex=False, na=False)
        if op == "starts_with":
            return text.str.startswith(needle, na=False)
        return text.str.endswith(needle, na=False)
    if op in ("in", "not_in"):
        if not isinstance(condition.value, list):
            raise agents.ToolError(f"{context}: value must be a list of items.")
        items = condition.value
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            items = [_coerced_scalar(item, context) for item in items]
            series = _numeric(series, context)
        mask = series.isin(items)
        return ~mask if op == "not_in" else mask
    if op == "between":
        if not isinstance(condition.value, list) or len(condition.value) != 2:
            raise agents.ToolError(f"{context}: value must be [low, high].")
        series = _numeric(series, context)
        low = _coerced_scalar(condition.value[0], context)
        high = _coerced_scalar(condition.value[1], context)
        return series.between(low, high)

    scalar = condition.value
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        series = _numeric(series, context)
        scalar = _coerced_scalar(scalar, context)
    try:
        if op == "eq":
            return series == scalar
        if op == "ne":
            return series != scalar
        if op == "gt":
            return series > scalar
        if op == "gte":
            return series >= scalar
        if op == "lt":
            return series < scalar
        if op == "lte":
            return series <= scalar
    except TypeError:
        raise agents.ToolError(
            f"{context}: column {column!r} (dtype {frame[column].dtype}) cannot be compared with "
            f"{scalar!r}. Use eq/ne/contains for text columns."
        ) from None
    raise agents.ToolError(f"Unknown operator {op!r}. Supported operators: {_FILTER_OPS}.")


def apply_filters(frame: pd.DataFrame, conditions: list[Filter] | None) -> pd.DataFrame:
    if not conditions:
        return frame
    for condition in conditions:
        frame = frame[filter_mask(frame, condition)]
    return frame


def aggregate(frame: pd.DataFrame, group_by: list[str], aggregations: list[Aggregation]) -> pd.DataFrame:
    require_columns(frame, group_by)
    named: dict[str, tuple[str, str]] = {}
    for spec in aggregations:
        output = f"{spec.column}_{spec.func}" if spec.column != "*" else spec.func
        if output in named:
            raise agents.ToolError(f"Duplicate aggregation for {output!r}; give each a distinct column.")
        if spec.func == "count" and spec.column == "*":
            continue
        require_columns(frame, [spec.column])
        named[output] = (spec.column, spec.func)
    grouped = frame.groupby(group_by, dropna=False, observed=True)
    parts = []
    for output, (column, func) in named.items():
        parts.append(grouped[column].agg(func).rename(output))
    result = pd.concat(parts, axis=1) if parts else grouped.size().rename("count").to_frame()
    if any(spec.func == "count" and spec.column == "*" for spec in aggregations) and "count" not in result.columns:
        result.insert(0, "count", grouped.size())
    return result.reset_index()


def records(frame: pd.DataFrame, limit: int) -> list[dict[str, Any]]:
    return json.loads(frame.head(limit).to_json(orient="records", date_format="iso"))


def plain(value: Any) -> Any:
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, float) and math.isnan(value):
        return None
    return value
