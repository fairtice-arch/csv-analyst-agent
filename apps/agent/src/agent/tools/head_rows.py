"""Tool contribution: read raw rows of a loaded dataset."""

from typing import Annotated

from pydantic import Field

from mistralai import agents

from agent.tools import _datastore


@agents.tool(model_access="direct")
def head_rows(
    dataset_name: Annotated[str, Field(description="Name of a dataset loaded with load_csv.")],
    rows: Annotated[int, Field(ge=1, le=100, description="How many rows to return.")] = 10,
    offset: Annotated[int, Field(ge=0, description="How many rows to skip first.")] = 0,
    columns: Annotated[list[str] | None, Field(description="Optional subset of columns, in this order.")] = None,
) -> dict:
    """Return rows of a loaded dataset as they are, optionally a column subset, from an offset.

    Use it to look at concrete example rows, for example after a describe_columns or to find the
    literal values a follow-up filter should match.
    """
    frame = _datastore.get_dataset(dataset_name)
    if columns is not None:
        _datastore.require_columns(frame, columns)
        frame = frame[columns]
    window = frame.iloc[offset : offset + rows]
    return {
        "dataset_name": dataset_name,
        "total_rows": int(len(frame)),
        "returned_rows": int(len(window)),
        "rows": _datastore.records(window, rows),
    }

tool = head_rows
