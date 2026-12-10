"""Tool contribution: frequency counts of a column's values."""

from typing import Annotated

from pydantic import Field

from mistralai import agents

from agent.tools import _datastore
from agent.tools._datastore import Filter


@agents.tool(model_access="direct")
def value_counts(
    dataset_name: Annotated[str, Field(description="Name of a dataset loaded with load_csv.")],
    column: Annotated[str, Field(description="Column to count values in.")],
    filters: Annotated[list[Filter] | None, Field(description="Optional conditions, all ANDed together, applied before counting.")] = None,
    limit: Annotated[int, Field(ge=1, le=100, description="How many distinct values to return, most frequent first.")] = 20,
) -> dict:
    """Count how often each value of one column occurs, most frequent first.

    Use it for "what are the possible values of ...", "how many ... in each category".
    """
    frame = _datastore.get_dataset(dataset_name)
    matched = _datastore.apply_filters(frame, filters)
    _datastore.require_columns(matched, [column])
    counts = matched[column].value_counts(dropna=False)
    return {
        "dataset_name": dataset_name,
        "total_rows": int(len(matched)),
        "distinct_values": int(matched[column].nunique(dropna=False)),
        "counts": _datastore.records(counts.rename("count").reset_index().rename({"index": column}, axis=1), limit),
    }

tool = value_counts
