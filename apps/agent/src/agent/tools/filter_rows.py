"""Tool contribution: count and preview the rows that match fixed filter conditions."""

from typing import Annotated

from pydantic import Field

from mistralai import agents

from agent.tools import _datastore
from agent.tools._datastore import Filter


@agents.tool(model_access="direct")
def filter_rows(
    dataset_name: Annotated[str, Field(description="Name of a dataset loaded with load_csv.")],
    filters: Annotated[list[Filter], Field(description="Conditions, all ANDed together.")],
    limit: Annotated[int, Field(ge=1, le=100, description="How many matching rows to preview (the count always covers every match).")] = _datastore.DEFAULT_PREVIEW_LIMIT,
) -> dict:
    """Return how many rows match the given conditions and preview the first matches.

    Use it for "how many rows ...", "list the rows where ...", and to inspect a filtered subset
    before aggregating it. Conditions are ANDed; to answer an OR question, call the tool once per
    branch and add the counts yourself from the returned numbers.
    """
    frame = _datastore.get_dataset(dataset_name)
    matched = _datastore.apply_filters(frame, filters)
    return {
        "dataset_name": dataset_name,
        "total_rows": int(len(frame)),
        "matching_rows": int(len(matched)),
        "preview": _datastore.records(matched, limit),
    }

tool = filter_rows
