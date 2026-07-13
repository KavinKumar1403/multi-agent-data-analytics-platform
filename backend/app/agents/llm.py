import json
import logging
import re
import time
from typing import Any, Dict, Optional

import requests

from app.config import settings

logger = logging.getLogger("app.agents.llm")


def _build_gemini_url() -> str:
    # Gemini API (Generative Language) REST endpoint
    return "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"


def _extract_user_question(prompt: str) -> str:
    match = re.search(r'User Question:\s*"([^"]+)"', prompt, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else prompt.strip()


def _extract_table_name(system_instruction: Optional[str]) -> str:
    if not system_instruction:
        return "data_table"

    match = re.search(r"Table Name:\s*(\S+)", system_instruction)
    return match.group(1).strip() if match else "data_table"


def _extract_schema(system_instruction: Optional[str]) -> list[tuple[str, str]]:
    if not system_instruction:
        return []

    schema_lines: list[tuple[str, str]] = []
    in_schema = False
    for raw_line in system_instruction.splitlines():
        line = raw_line.strip()
        if line.startswith("Table Schema"):
            in_schema = True
            continue
        if not in_schema or not line.startswith("-"):
            continue

        entry = line[1:].strip()
        if ":" in entry:
            column_name, column_type = entry.split(":", 1)
            schema_lines.append((column_name.strip(), column_type.strip()))

    return schema_lines


def _is_numeric_type(type_name: str) -> bool:
    normalized = type_name.lower()
    return any(token in normalized for token in ["int", "float", "double", "numeric", "decimal", "real", "number"])


def _is_time_like_column(column_name: str, type_name: str) -> bool:
    normalized_name = column_name.lower()
    normalized_type = type_name.lower()
    return any(token in normalized_name for token in ["quarter", "date", "month", "year", "time"]) or "timestamp" in normalized_type or "datetime" in normalized_type


def _generate_sql_fallback(prompt: str, system_instruction: Optional[str]) -> str:
    table_name = _extract_table_name(system_instruction)
    schema = _extract_schema(system_instruction)
    question = _extract_user_question(prompt).lower()

    columns = [column for column, _ in schema]
    time_columns = [column for column, type_name in schema if _is_time_like_column(column, type_name)]
    numeric_columns = [column for column, type_name in schema if _is_numeric_type(type_name)]
    categorical_columns = [column for column, type_name in schema if column not in numeric_columns and column not in time_columns]

    if any(term in question for term in ["forecast", "predict", "trend", "next quarter", "future", "time series"]):
        select_columns = []
        if time_columns:
            select_columns.append(time_columns[0])
        if numeric_columns:
            select_columns.append(numeric_columns[0])
        if select_columns:
            time_column = time_columns[0] if time_columns else select_columns[0]
            metric_column = numeric_columns[0] if numeric_columns else select_columns[-1]
            if time_columns and numeric_columns:
                return (
                    f"SELECT {time_column}, SUM({metric_column}) AS {metric_column} "
                    f"FROM {table_name} GROUP BY {time_column} ORDER BY {time_column} LIMIT 50"
                )
            return f"SELECT {', '.join(select_columns)} FROM {table_name} ORDER BY {time_column} LIMIT 50"

    if any(term in question for term in ["distribution", "by category", "category", "region", "segment", "group"]):
        group_column = None
        for candidate in categorical_columns:
            if candidate in question or any(token in candidate.lower() for token in ["category", "region", "segment", "type"]):
                group_column = candidate
                break
        if not group_column and categorical_columns:
            group_column = categorical_columns[0]

        if group_column and numeric_columns:
            metric_column = numeric_columns[0]
            return (
                f"SELECT {group_column}, SUM({metric_column}) AS total_{metric_column} "
                f"FROM {table_name} GROUP BY {group_column} ORDER BY total_{metric_column} DESC LIMIT 50"
            )

    if time_columns and numeric_columns:
        return f"SELECT {time_columns[0]}, {numeric_columns[0]} FROM {table_name} ORDER BY {time_columns[0]} LIMIT 50"

    if columns:
        return f"SELECT {', '.join(columns[:5])} FROM {table_name} LIMIT 50"

    return f"SELECT * FROM {table_name} LIMIT 50"


def _split_markdown_row(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def _generate_analysis_fallback(prompt: str, system_instruction: Optional[str]) -> str:
    question = _extract_user_question(prompt)
    table_match = re.search(r"Executed SQL:\s*`([^`]+)`", prompt)
    sql_text = table_match.group(1).strip() if table_match else "the generated query"

    query_results_section = ""
    query_marker = "Query Results (first 100 rows):"
    stats_marker = "Data Summary Statistics:"
    if query_marker in prompt and stats_marker in prompt:
        query_results_section = prompt.split(query_marker, 1)[1].split(stats_marker, 1)[0].strip()

    rows = [line for line in query_results_section.splitlines() if line.strip().startswith("|") and line.strip().endswith("|")]
    columns = _split_markdown_row(rows[0]) if rows else []
    data_rows = [row for row in rows[2:] if set(row.replace("|", "").strip()) - {"-", ":"}]
    row_count = len(data_rows)

    forecast_block = ""
    forecast_marker = "### Mathematical Forecasting Results:"
    error_marker = "### Forecasting Error:"
    if forecast_marker in prompt:
        forecast_block = prompt.split(forecast_marker, 1)[1].split("\n\n", 1)[0].strip()
    elif error_marker in prompt:
        forecast_block = prompt.split(error_marker, 1)[1].split("\n\n", 1)[0].strip()

    summary_lines = [
        "## Query Summary",
        f"- Question: {question}",
        f"- Executed SQL: {sql_text}",
    ]

    if columns:
        summary_lines.append(f"- Returned {row_count} rows across {len(columns)} columns: {', '.join(columns)}")
    else:
        summary_lines.append("- Returned a result set that could be analyzed locally.")

    summary_lines.extend([
        "",
        "## Key Takeaways",
        "- The query completed successfully using the local fallback analyzer.",
        "- The result set can be explored directly in the table and chart views.",
    ])

    if forecast_block:
        summary_lines.extend(["", "## Forecasting Notes", forecast_block])

    if system_instruction and "data analyst" in system_instruction.lower():
        summary_lines.extend([
            "",
            "## Next Steps",
            "- For richer narrative analysis, configure `GEMINI_API_KEY` so the live Gemini-backed summarizer can be used.",
        ])

    return "\n".join(summary_lines)


def _generate_plotly_fallback(prompt: str) -> str:
    records_match = re.search(r"Query Results Data:\s*(\[.*?\])\s*\n\nAnalytical Context", prompt, re.DOTALL)
    if not records_match:
        return json.dumps({"data": [], "layout": {"title": "Fallback"}})

    try:
        records = json.loads(records_match.group(1))
    except Exception:
        return json.dumps({"data": [], "layout": {"title": "Fallback"}})

    if not records:
        return json.dumps({"data": [], "layout": {"title": "No data available"}})

    first_row = records[0]
    columns = list(first_row.keys())
    numeric_columns: list[str] = []
    categorical_columns: list[str] = []

    for column_name in columns:
        values = [row.get(column_name) for row in records if row.get(column_name) is not None]
        if values and all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values):
            numeric_columns.append(column_name)
        else:
            categorical_columns.append(column_name)

    x_column = None
    for candidate in categorical_columns:
        if any(token in candidate.lower() for token in ["quarter", "date", "month", "time"]):
            x_column = candidate
            break
    if not x_column:
        x_column = categorical_columns[0] if categorical_columns else columns[0]

    y_column = numeric_columns[0] if numeric_columns else (columns[1] if len(columns) > 1 else columns[0])

    chart_type = "bar"
    if any(token in x_column.lower() for token in ["quarter", "date", "month", "time"]):
        chart_type = "scatter"

    if chart_type == "scatter":
        trace = {
            "x": [row.get(x_column) for row in records],
            "y": [row.get(y_column) for row in records],
            "type": "scatter",
            "mode": "lines+markers",
            "line": {"color": "#22d3ee", "width": 3},
            "marker": {"color": "#38bdf8", "size": 7},
            "name": y_column,
        }
    else:
        trace = {
            "x": [row.get(x_column) for row in records],
            "y": [row.get(y_column) for row in records],
            "type": "bar",
            "marker": {"color": "#22d3ee"},
            "name": y_column,
        }

    spec = {
        "data": [trace],
        "layout": {
            "title": {"text": f"{y_column.replace('_', ' ').title()} by {x_column.replace('_', ' ').title()}"},
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "rgba(0,0,0,0)",
            "font": {"color": "#f8fafc"},
            "xaxis": {"title": {"text": x_column.replace('_', ' ').title()}, "gridcolor": "rgba(148,163,184,0.12)"},
            "yaxis": {"title": {"text": y_column.replace('_', ' ').title()}, "gridcolor": "rgba(148,163,184,0.12)"},
            "margin": {"t": 50, "r": 30, "b": 50, "l": 50},
        },
    }
    return json.dumps(spec)


def _retryable_request(
    method: str,
    url: str,
    *,
    headers: Dict[str, str],
    payload: Dict[str, Any],
    timeout_s: int,
    retries: int,
) -> requests.Response:
    last_exc: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            resp = requests.request(method, url, headers=headers, json=payload, timeout=timeout_s)
            # Retry on transient 5xx
            if 500 <= resp.status_code < 600:
                time.sleep(0.5 * (2**attempt))
                continue
            return resp
        except Exception as e:  # network/timeout
            last_exc = e
            time.sleep(0.5 * (2**attempt))

    # If we exhaust retries due to exceptions, surface the last one.
    if last_exc:
        raise last_exc
    raise RuntimeError("Request failed after retries")


class GeminiClient:
    def __init__(self, api_key: str, *, timeout_s: int = 45, retries: int = 2):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing")
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.retries = retries

    def generate_content(
        self,
        *,
        prompt: str,
        system_instruction: Optional[str] = None,
        json_mode: bool = False,
    ) -> str:
        url = _build_gemini_url()

        # The REST API supports both plain text and parts.
        # If system_instruction is provided, we prepend it as a first part.
        contents: list = []
        parts: list = []
        if system_instruction:
            parts.append({"text": system_instruction})
        parts.append({"text": prompt})
        contents.append({"role": "user", "parts": parts})

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.1,
            },
        }

        if json_mode:
            payload["generationConfig"]["response_mime_type"] = "application/json"

        headers = {
            "Content-Type": "application/json",
        }

        # API key can be sent as a query string or header. For reliability with
        # this REST endpoint, we attach it as a query param.
        url = f"{url}?key={self.api_key}"

        resp = _retryable_request(
            "POST",
            url,
            headers=headers,
            payload=payload,
            timeout_s=self.timeout_s,
            retries=self.retries,
        )

        if resp.ok:
            data = resp.json()
            # Typical shape: { "candidates": [ { "content": { "parts": [ {"text": "..."} ] } } ] }
            try:
                return data["candidates"][0]["content"]["parts"][0].get("text", "").strip()
            except Exception:
                # Fallback: return raw JSON text if structure differs
                return json.dumps(data)

        # Structured error
        try:
            err = resp.json()
        except Exception:
            err = {"error": {"message": resp.text}}

        # If auth fails (401/403), return deterministic fallback so the
        # rest of the app can still be exercised.
        if resp.status_code in (401, 403):
            # Bubble up an auth-specific exception type so call_gemini can
            # fall back gracefully.
            raise PermissionError(f"Gemini auth failed {resp.status_code}: {err}")

        raise RuntimeError(f"Gemini REST error {resp.status_code}: {err}")




_gemini_client: Optional[GeminiClient] = None
# Initialize only when API key is actually present.
# When missing, keep _gemini_client as None so call_gemini can fall back.
if getattr(settings, "GEMINI_API_KEY", None):
    try:
        _gemini_client = GeminiClient(settings.GEMINI_API_KEY)
    except Exception as e:
        logger.error(f"Failed to initialize GeminiClient: {e}")
        _gemini_client = None



def call_gemini(prompt: str, system_instruction: Optional[str] = None, json_mode: bool = False) -> str:
    """Centralized Gemini call wrapper.

    If Gemini is not configured, returns deterministic fallback responses so
    the rest of the pipeline can be exercised in local/dev E2E.
    """

    if _gemini_client is None:
        logger.warning(
            "Gemini client is not initialized (missing/invalid GEMINI_API_KEY). Returning fallback response."
        )
        if json_mode:
            return _generate_plotly_fallback(prompt)

        if system_instruction and "database administrator" in system_instruction.lower():
            return _generate_sql_fallback(prompt, system_instruction)

        if system_instruction and "data analyst" in system_instruction.lower():
            return _generate_analysis_fallback(prompt, system_instruction)

        return _generate_analysis_fallback(prompt, system_instruction)

    try:
        return _gemini_client.generate_content(
            prompt=prompt,
            system_instruction=system_instruction,
            json_mode=json_mode,
        )
    except Exception as e:
        # Auth / permission / REST failures should not break the entire pipeline in dev.
        # Gemini often returns a 401 with various auth error payloads; normalize to a fallback.
        logger.warning(f"Gemini call failed. Using fallback response. Error: {e}")
        if json_mode:
            return _generate_plotly_fallback(prompt)

        if system_instruction and "database administrator" in system_instruction.lower():
            return _generate_sql_fallback(prompt, system_instruction)

        if system_instruction and "data analyst" in system_instruction.lower():
            return _generate_analysis_fallback(prompt, system_instruction)

        return _generate_analysis_fallback(prompt, system_instruction)



