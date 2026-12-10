"""Tool contribution: group-by aggregation with fixed functions."""

from typing import Annotated

from pydantic import Field

from mistralai import agents

from agent.tools import _datastore
from agent.tools._datastore import Aggregation, Filter


@agents.tool(model_access="direct")
def group_aggregate(
    dataset_name: Annotated[str, Field(description="Name of a dataset loaded with load_csv.")],
    group_by: Annotated[list[str], Field(description="Column(s) to group by.")],
    aggregations: Annotated[list[Aggregation], Field(description='Aggregations to compute per group; use column "*" with func "count" for row counts.')],
    filters: Annotated[list[Filter] | None, Field(description="Optional conditions, all ANDed together, applied before grouping.")] = None,
    sort_by: Annotated[str | None, Field(description="Result column to sort by, for example the output of one aggregation.")] = None,
    ascending: Annotated[bool, Field(description="Sort order for sort_by.")] = True,
    limit: Annotated[int, Field(ge=1, le=500, description="How many group rows to return; the total group count is always included.")] = _datastore.DEFAULT_GROUP_LIMIT,
) -> dict:
    """Group a dataset and compute fixed aggregations (count, nunique, sum, mean, median, min, max) per group.

    Use it for "average ... by ...", "total ... per ...", "top groups by ...". Filtered questions
    pass filters here rather than pre-filtering with filter_rows. Output columns are named
    <column>_<func>, except count for "*".
    """
    frame = _datastore.get_dataset(dataset_name)
    matched = _datastore.apply_filters(frame, filters)
    result = _datastore.aggregate(matched, group_by, aggregations)
    if sort_by is not None:
        if sort_by not in result.columns:
            raise agents.ToolError(
                f"sort_by {sort_by!r} is not a result column. Available: {list(result.columns)}."
            )
        result = result.sort_values(sort_by, ascending=ascending)
    return {
        "dataset_name": dataset_name,
        "total_rows": int(len(frame)),
        "group_count": int(len(result)),
        "results": _datastore.records(result, min(limit, _datastore.MAX_GROUP_LIMIT)),
    }

tool = group_aggregate
