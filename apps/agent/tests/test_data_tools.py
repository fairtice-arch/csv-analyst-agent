"""The fixed data tools: real pandas behaviour, no model involved.

Each test drives the decorated tool functions the way the model would, through their typed
parameters, and checks the numbers against hand-computed expectations.
"""

import pytest
from mistralai import agents

from agent.tools._datastore import Aggregation, Filter
from agent.tools.describe_columns import describe_columns
from agent.tools.filter_rows import filter_rows
from agent.tools.group_aggregate import group_aggregate
from agent.tools.head_rows import head_rows
from agent.tools.load_csv import load_csv
from agent.tools.value_counts import value_counts

CSV_TEXT = """region,product,units,price,launched
north,alpha,10,2.5,2024-01-01
north,beta,5,10.0,2024-02-01
south,alpha,8,2.5,2024-01-15
south,gamma,20,1.0,
east,alpha,12,2.5,2024-03-01
"""


@pytest.fixture(autouse=True)
def dataset():
    return load_csv(CSV_TEXT, "sales")


def test_load_csv_reports_shape_columns_and_preview():
    summary = load_csv(CSV_TEXT, "again")
    assert summary["rows"] == 5
    assert [column["name"] for column in summary["columns"]] == [
        "region",
        "product",
        "units",
        "price",
        "launched",
    ]
    assert summary["columns"][2]["dtype"] == "int64"
    assert summary["preview"][0]["region"] == "north"


def test_load_csv_rejects_empty_text():
    with pytest.raises(agents.ToolError, match="Could not parse"):
        load_csv("", "broken")


def test_describe_columns_numeric_stats():
    report = describe_columns("sales")
    units = next(column for column in report["columns"] if column["name"] == "units")
    assert units["non_null"] == 5
    assert units["nulls"] == 0
    assert units["min"] == 5
    assert units["max"] == 20
    assert units["mean"] == pytest.approx((10 + 5 + 8 + 20 + 12) / 5)
    assert units["median"] == 10
    price = next(column for column in report["columns"] if column["name"] == "price")
    assert price["nulls"] == 0


def test_filter_rows_gt_and_count():
    result = filter_rows("sales", [Filter(column="units", op="gt", value=8)])
    assert result["total_rows"] == 5
    assert result["matching_rows"] == 3
    assert {row["product"] for row in result["preview"]} == {"alpha", "gamma"}


def test_filter_rows_contains_and_in():
    contains = filter_rows("sales", [Filter(column="product", op="contains", value="alp")])
    assert contains["matching_rows"] == 3
    inside = filter_rows("sales", [Filter(column="region", op="in", value=["north", "south"])])
    assert inside["matching_rows"] == 4


def test_filter_rows_between_and_null():
    between = filter_rows("sales", [Filter(column="units", op="between", value=[8, 12])])
    assert between["matching_rows"] == 3
    missing = filter_rows("sales", [Filter(column="launched", op="is_null", value=None)])
    assert missing["matching_rows"] == 1


def test_filter_rows_unknown_column_raises_tool_error():
    with pytest.raises(agents.ToolError, match="not found"):
        filter_rows("sales", [Filter(column="nope", op="eq", value=1)])


def test_filter_rows_string_column_with_number_is_a_clear_error():
    with pytest.raises(agents.ToolError, match="cannot be compared"):
        filter_rows("sales", [Filter(column="region", op="gt", value=1)])


def test_group_aggregate_sum_by_region():
    result = group_aggregate(
        "sales",
        group_by=["region"],
        aggregations=[Aggregation(column="*", func="count"), Aggregation(column="units", func="sum")],
    )
    totals = {row["region"]: row for row in result["results"]}
    assert totals["north"]["units_sum"] == 15
    assert totals["south"]["units_sum"] == 28
    assert totals["north"]["count"] == 2
    assert result["group_count"] == 3


def test_group_aggregate_mean_with_filters_and_sort():
    result = group_aggregate(
        "sales",
        group_by=["product"],
        aggregations=[Aggregation(column="units", func="mean")],
        filters=[Filter(column="region", op="in", value=["north", "south"])],
        sort_by="units_mean",
        ascending=False,
    )
    means = {row["product"]: row["units_mean"] for row in result["results"]}
    assert means["alpha"] == pytest.approx(9.0)
    assert means["beta"] == 5
    assert result["results"][0]["product"] == "gamma"


def test_group_aggregate_rejects_unknown_sort_column():
    with pytest.raises(agents.ToolError, match="sort_by"):
        group_aggregate("sales", group_by=["region"], aggregations=[Aggregation(column="*", func="count")], sort_by="nope")


def test_value_counts_with_filter():
    result = value_counts("sales", "region", filters=[Filter(column="units", op="gte", value=8)])
    counts = {row["region"]: row["count"] for row in result["counts"]}
    assert counts == {"north": 1, "south": 2, "east": 1}


def test_head_rows_offset_and_columns():
    result = head_rows("sales", rows=2, offset=2, columns=["product", "units"])
    assert result["total_rows"] == 5
    assert result["returned_rows"] == 2
    assert result["rows"][0] == {"product": "alpha", "units": 8}


def test_unknown_dataset_raises_tool_error():
    with pytest.raises(agents.ToolError, match="No dataset named"):
        head_rows("missing", rows=1)
