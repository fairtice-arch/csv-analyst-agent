"""Tool contribution: describe a loaded dataset's columns."""

from typing import Annotated

import pandas as pd
from pydantic import Field

from mistralai import agents

from agent.tools import _datastore


@agents.tool(model_access="direct")
def describe_columns(
    dataset_name: Annotated[str, Field(description="Name of a dataset loaded with load_csv.")],
) -> dict:
    """Describe every column of a loaded dataset: dtype, missing values, unique count and, for numeric columns, min/max/mean/median/std.

    Call it after load_csv, or whenever a follow-up question needs the data's structure again.
    """
    frame = _datastore.get_dataset(dataset_name)
    descriptions = []
    for name, dtype in frame.dtypes.items():
        series = frame[name]
        entry: dict = {
            "name": name,
            "dtype": str(dtype),
            "non_null": int(series.notna().sum()),
            "nulls": int(series.isna().sum()),
            "unique": int(series.nunique(dropna=True)),
        }
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            numeric = pd.to_numeric(series, errors="coerce")
            entry.update(
                {
                    "min": _datastore.plain(numeric.min()),
                    "max": _datastore.plain(numeric.max()),
                    "mean": _datastore.plain(numeric.mean()),
                    "median": _datastore.plain(numeric.median()),
                    "std": _datastore.plain(numeric.std()),
                }
            )
        descriptions.append(entry)
    return {
        "dataset_name": dataset_name,
        "rows": int(len(frame)),
        "columns": descriptions,
    }

tool = describe_columns
