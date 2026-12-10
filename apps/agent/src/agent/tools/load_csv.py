"""Tool contribution: load CSV text into the session's dataset store."""

import io
from typing import Annotated

import pandas as pd
from pydantic import Field

from mistralai import agents

from agent.tools import _datastore


@agents.tool(model_access="direct")
def load_csv(
    csv_text: Annotated[str, Field(description="The full raw CSV text, including its header row.")],
    dataset_name: Annotated[str, Field(description="Name to refer to this dataset by in follow-up tools.")],
) -> dict:
    """Parse CSV text and load it as the session's working dataset.

    Use it after fetching a CSV's raw content from Google Drive with the connector's
    download_file_content. Loads the text as-is (the first row is the header), replaces any earlier
    dataset of the same name, and returns the shape, the column dtypes and a small preview. Use the
    returned dataset_name with describe_columns, filter_rows, group_aggregate, value_counts and
    head_rows.
    """
    try:
        frame = pd.read_csv(io.StringIO(csv_text))
    except Exception as error:
        raise agents.ToolError(f"Could not parse the CSV text: {error}") from None
    if frame.empty and frame.columns.empty:
        raise agents.ToolError("The CSV text has no header row; pass the raw CSV content.")
    _datastore.store_dataset(dataset_name, frame)
    return {
        "dataset_name": dataset_name,
        "rows": int(len(frame)),
        "columns": [
            {"name": name, "dtype": str(dtype)} for name, dtype in frame.dtypes.items()
        ],
        "preview": _datastore.records(frame, _datastore.PREVIEW_ROWS),
    }

tool = load_csv
