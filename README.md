# csv-analyst-agent

A conversational data analyst built with the [Mistral Agents SDK](https://docs.mistral.ai/studio/agents/overview):
paste a link to a CSV file in your Google Drive, ask questions in plain language, and get answers
computed from the real data.

## How it works

- The agent finds your CSV with the `google_drive_mcp` connector's read-only tools
  (`search_files`, `get_file_metadata`, `download_file_content`) and fetches the raw CSV text.
- `load_csv` parses that text into an in-session pandas dataset. Follow-up questions run through
  five more fixed tools — `describe_columns`, `filter_rows`, `group_aggregate`, `value_counts`,
  `head_rows` — with a fixed vocabulary of operators and aggregations.
- No arbitrary code execution: the agent has **no sandbox**, every tool is
  `model_access="direct"`, and every number in an answer must come from a tool result. Loaded
  datasets and the conversation history stay for the whole session, so follow-ups need no
  re-explanation.

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/); Bun 1.4.4 for the full app bootstrap
  (`bash tools/install.sh`), or just `bash tools/uv.sh sync --all-packages` for the agent.
- A Mistral API key in `.env` as `MISTRAL_API_KEY`
  (create one at <https://console.mistral.ai/api-keys>). The workspace must have API budget
  configured: without it every model call fails with `402 billing_no_api_budget_configured`.
- Google Drive connected by the chatting user in
  [Mistral Studio](https://console.mistral.ai/build/connectors) (the connector acts as the session
  user).
- `AGENT_MODEL` in `.env` picks the model. It defaults to `mistral-medium-latest`; a workspace
  tier without `mistral-large-*` gets a 403 for that model, and higher tiers can switch the line
  to `mistral-large-latest`.

## Run it

```bash
cd apps/agent
../../.venv/bin/agents chat .        # or: mistral dev / mistral agents chat
```

Then: "Analyze https://drive.google.com/file/d/<file-id>/view" followed by plain questions such as
"what are the columns", "how many rows have X > 10", "average Y by Z".

## Tests

```bash
cd apps/agent
../../.venv/bin/python -m pytest tests/ -q
```

The data tools are unit-tested against hand-computed numbers (`tests/test_data_tools.py`); the
agent assembly is checked by `tests/test_agent.py`.

## Deploying later

`mistral agents deploy` (a GitHub repository with the Mistral GitHub App installed, and a
pay-as-you-go or Enterprise workspace) turns this same project into a managed agent reachable by
name from Vibe Code Web, `mistral agents chat <name>` and the Session API.
