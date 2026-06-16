from typing import TypedDict, List, Dict, Any, Optional

class AgentState(TypedDict):
    user_query: str
    file_id: int
    table_name: str
    schema_info: Dict[str, str]
    generated_sql: Optional[str]
    sql_valid: bool
    sql_error: Optional[str]
    query_results: Optional[List[Dict[str, Any]]]
    analysis_result: Optional[str]
    plotly_spec: Optional[str]
    report_path: Optional[str]
    error_history: List[str]
    retry_count: int
