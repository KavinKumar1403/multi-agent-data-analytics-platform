import os
import json
import pytest
import pandas as pd
from sqlalchemy import create_engine
from app.agents.ingestion import DataIngestionAgent
from app.agents.sql_agent import SQLAgent
from app.agents.analytics import AnalyticsAgent
from app.agents.visualization import VisualizationAgent
from app.agents.report import ReportAgent
from app.agents.state import AgentState

@pytest.fixture
def test_engine():
    # Use in-memory SQLite for agent testing
    engine = create_engine("sqlite:///:memory:")
    yield engine

def test_data_ingestion_agent(test_engine):
    # Create sample CSV
    csv_path = "test_sales.csv"
    df = pd.DataFrame({
        "Quarter": ["2023-Q1", "2023-Q2"],
        "Revenue": [100000.0, 120000.0],
        "Units Sold": [5000, 6000]
    })
    df.to_csv(csv_path, index=False)
    
    agent = DataIngestionAgent(test_engine)
    try:
        table_name, row_count, schema = agent.ingest_file(csv_path, "test_sales.csv")
        assert table_name.startswith("data_test_sales_")
        assert row_count == 2
        assert schema["quarter"] == "VARCHAR(255)"
        assert schema["revenue"] == "DOUBLE PRECISION"
        assert schema["units_sold"] == "INTEGER"
    finally:
        if os.path.exists(csv_path):
            os.remove(csv_path)

def test_sql_agent(test_engine, mocker):
    # Setup test table with data
    agent_ingest = DataIngestionAgent(test_engine)
    csv_path = "test_sales2.csv"
    pd.DataFrame({"quarter": ["2023-Q1"], "revenue": [100.0]}).to_csv(csv_path, index=False)
    table_name, _, schema = agent_ingest.ingest_file(csv_path, "test_sales2.csv")
    os.remove(csv_path)
    
    # Mock LLM response
    mock_call = mocker.patch("app.agents.sql_agent.call_gemini")
    mock_call.return_value = f"SELECT * FROM {table_name}"
    
    sql_agent = SQLAgent(test_engine)
    
    state: AgentState = {
        "user_query": "show revenue",
        "file_id": 1,
        "table_name": table_name,
        "schema_info": schema,
        "generated_sql": None,
        "sql_valid": False,
        "sql_error": None,
        "query_results": None,
        "analysis_result": None,
        "plotly_spec": None,
        "report_path": None,
        "error_history": [],
        "retry_count": 0
    }
    
    updated_state = sql_agent.execute_node(state)
    assert updated_state["sql_valid"] is True
    assert updated_state["generated_sql"] == f"SELECT * FROM {table_name}"
    assert len(updated_state["query_results"]) == 1
    assert updated_state["query_results"][0]["revenue"] == 100.0

def test_analytics_agent(mocker):
    analytics_agent = AnalyticsAgent()
    
    # Mock LLM response
    mock_call = mocker.patch("app.agents.analytics.call_gemini")
    mock_call.return_value = "The quarterly trends show consistent growth..."
    
    state: AgentState = {
        "user_query": "show quarterly revenue trends and predict next quarter sales",
        "file_id": 1,
        "table_name": "data_sales",
        "schema_info": {"quarter": "VARCHAR(255)", "revenue": "DOUBLE PRECISION"},
        "generated_sql": "SELECT quarter, revenue FROM data_sales",
        "sql_valid": True,
        "sql_error": None,
        "query_results": [
            {"quarter": "2023-Q1", "revenue": 100000.0},
            {"quarter": "2023-Q2", "revenue": 110000.0},
            {"quarter": "2023-Q3", "revenue": 120000.0},
            {"quarter": "2023-Q4", "revenue": 130000.0}
        ],
        "analysis_result": None,
        "plotly_spec": None,
        "report_path": None,
        "error_history": [],
        "retry_count": 0
    }
    
    updated_state = analytics_agent.execute_node(state)
    assert "consistent growth" in updated_state["analysis_result"]

def test_visualization_agent(mocker):
    vis_agent = VisualizationAgent()
    
    # Mock LLM response in JSON format
    mock_call = mocker.patch("app.agents.visualization.call_gemini")
    mock_call.return_value = json.dumps({
        "data": [{"x": ["2023-Q1"], "y": [100.0], "type": "bar"}],
        "layout": {"title": "Test Title"}
    })
    
    state: AgentState = {
        "user_query": "show revenue",
        "file_id": 1,
        "table_name": "data_sales",
        "schema_info": {"quarter": "VARCHAR(255)", "revenue": "DOUBLE PRECISION"},
        "generated_sql": "SELECT quarter, revenue FROM data_sales",
        "sql_valid": True,
        "sql_error": None,
        "query_results": [{"quarter": "2023-Q1", "revenue": 100.0}],
        "analysis_result": "Analyzed",
        "plotly_spec": None,
        "report_path": None,
        "error_history": [],
        "retry_count": 0
    }
    
    updated_state = vis_agent.execute_node(state)
    plotly_spec = json.loads(updated_state["plotly_spec"])
    assert plotly_spec["layout"]["title"] == "Test Title"
    assert plotly_spec["layout"]["paper_bgcolor"] == "rgba(0,0,0,0)"

def test_report_agent():
    report_agent = ReportAgent()
    
    state: AgentState = {
        "user_query": "show quarterly revenue trends and predict next quarter sales",
        "file_id": 1,
        "table_name": "data_sales_test",
        "schema_info": {"quarter": "VARCHAR(255)", "revenue": "DOUBLE PRECISION"},
        "generated_sql": "SELECT quarter, revenue FROM data_sales",
        "sql_valid": True,
        "sql_error": None,
        "query_results": [
            {"quarter": "2023-Q1", "revenue": 100000.0},
            {"quarter": "2023-Q2", "revenue": 110000.0}
        ],
        "analysis_result": "The quarterly trends show consistent growth.",
        "plotly_spec": json.dumps({
            "data": [{"x": ["2023-Q1", "2023-Q2"], "y": [100000.0, 110000.0], "type": "scatter"}],
            "layout": {"title": "Revenue Trend"}
        }),
        "report_path": None,
        "error_history": [],
        "retry_count": 0
    }
    
    updated_state = report_agent.execute_node(state)
    assert updated_state["report_path"].startswith("/static/reports/")
    
    # Check that files were created
    filename_base = updated_state["report_path"].split("/")[-1].replace(".pdf", "")
    pdf_file = os.path.join("static", "reports", f"{filename_base}.pdf")
    html_file = os.path.join("static", "reports", f"{filename_base}.html")
    
    assert os.path.exists(pdf_file)
    assert os.path.exists(html_file)
    
    # Cleanup
    if os.path.exists(pdf_file):
        os.remove(pdf_file)
    if os.path.exists(html_file):
        os.remove(html_file)
