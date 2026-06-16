import re
import logging
from sqlalchemy import text
from sqlalchemy.engine import Engine
from typing import Dict, Any, List, Tuple, Optional

from app.agents.llm import call_gemini
from app.agents.state import AgentState

logger = logging.getLogger("app.agents.sql")

class SQLAgent:
    def __init__(self, engine: Engine):
        self.engine = engine

    def clean_markdown_sql(self, sql_text: str) -> str:
        """Strip markdown code block ticks if LLM returned them."""
        cleaned = re.sub(r'```sql\s*', '', sql_text, flags=re.IGNORECASE)
        cleaned = re.sub(r'```\s*', '', cleaned)
        return cleaned.strip()

    def generate_sql(self, state: AgentState) -> str:
        """Generate SQL query based on user prompt, table, and schema."""
        dialect = self.engine.dialect.name
        table_name = state["table_name"]
        schema_str = "\n".join([f"- {col}: {col_type}" for col, col_type in state["schema_info"].items()])
        user_query = state["user_query"]
        
        # Include previous error context if we are in a retry loop
        error_context = ""
        if state.get("error_history") and state.get("generated_sql"):
            last_sql = state["generated_sql"]
            last_error = state["error_history"][-1]
            error_context = f"\n\nIn a previous attempt, you generated this SQL:\n{last_sql}\n\nBut it failed with this error:\n{last_error}\n\nPlease analyze the error and output a CORRECTED SQL query."

        system_instruction = (
            "You are an expert database administrator and SQL developer.\n"
            "Generate a valid SQL query to answer the user's question.\n"
            "Return ONLY the raw SQL query. Do not wrap it in markdown block ticks, do not write explanations, do not add trailing semicolons.\n"
            f"Database Dialect: {dialect}\n"
            f"Table Name: {table_name}\n"
            f"Table Schema (Columns and Data Types):\n{schema_str}"
        )

        prompt = (
            f"User Question: \"{user_query}\"\n"
            f"Write a SQL query that retrieves the relevant columns to answer this question."
            f"{error_context}"
        )

        logger.info(f"Generating SQL for dialect '{dialect}' and table '{table_name}'...")
        raw_sql = call_gemini(prompt, system_instruction=system_instruction)
        cleaned_sql = self.clean_markdown_sql(raw_sql)
        logger.info(f"Generated SQL:\n{cleaned_sql}")
        return cleaned_sql

    def validate_and_execute(self, sql: str) -> Tuple[bool, Optional[str], Optional[List[Dict[str, Any]]]]:
        """Validate the SQL query by executing it. Returns (is_valid, error_msg, results)."""
        try:
            # We execute the query to fetch actual results
            # Wrap in a transaction block
            with self.engine.connect() as conn:
                result = conn.execute(text(sql))
                # For SELECT queries, fetch all rows
                if result.returns_rows:
                    keys = result.keys()
                    rows = [dict(zip(keys, row)) for row in result.fetchall()]
                    # Convert any date/datetime/decimal objects to string for JSON serialization
                    for row in rows:
                        for k, v in row.items():
                            if hasattr(v, 'isoformat'): # date, datetime
                                row[k] = v.isoformat()
                            elif hasattr(v, 'to_eng_string'): # decimal
                                row[k] = float(v)
                    return True, None, rows
                else:
                    return True, None, [{"status": "success", "rowcount": result.rowcount}]
        except Exception as e:
            error_msg = str(e)
            logger.warning(f"SQL execution/validation failed: {error_msg}")
            return False, error_msg, None

    def execute_node(self, state: AgentState) -> AgentState:
        """LangGraph node function to execute SQL generation and validation."""
        # Clean state from previous attempt
        state["sql_error"] = None
        
        # Generate SQL
        sql = self.generate_sql(state)
        state["generated_sql"] = sql
        
        # Validate and Execute
        is_valid, error, results = self.validate_and_execute(sql)
        state["sql_valid"] = is_valid
        
        if is_valid:
            state["query_results"] = results
            logger.info("SQL Agent successfully validated and executed query.")
        else:
            state["sql_error"] = error
            # Store in error history
            if "error_history" not in state or state["error_history"] is None:
                state["error_history"] = []
            state["error_history"].append(error)
            state["retry_count"] = state.get("retry_count", 0) + 1
            logger.info(f"SQL Agent failed to execute query. Retry count: {state['retry_count']}")

        return state
