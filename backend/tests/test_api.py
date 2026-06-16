import pytest
import io
import json
from fastapi import status

def get_auth_headers(client):
    # Helper to register and login and get token headers
    client.post(
        "/api/auth/register",
        json={"username": "apixuser", "password": "apipassword"}
    )
    login_response = client.post(
        "/api/auth/login",
        data={"username": "apixuser", "password": "apipassword"}
    )
    token = login_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def test_file_upload_and_query_flow(client, mocker):
    headers = get_auth_headers(client)

    # 1. Mock file upload
    csv_data = "quarter,revenue\n2023-Q1,100\n2023-Q2,200\n"
    file_payload = {"file": ("test_upload.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")}
    
    upload_response = client.post(
        "/api/files/upload",
        files=file_payload,
        headers=headers
    )
    
    assert upload_response.status_code == status.HTTP_201_CREATED
    upload_data = upload_response.json()
    assert upload_data["filename"] == "test_upload.csv"
    assert upload_data["row_count"] == 2
    assert "quarter" in upload_data["columns"]
    
    file_id = upload_data["id"]

    # 2. Get list of files
    list_response = client.get("/api/files/list", headers=headers)
    assert list_response.status_code == status.HTTP_200_OK
    assert len(list_response.json()) == 1

    # 3. Get schema
    schema_response = client.get(f"/api/files/{file_id}/schema", headers=headers)
    assert schema_response.status_code == status.HTTP_200_OK
    assert "columns" in schema_response.json()

    # 4. Mock LangGraph workflow invocation
    mock_invoke = mocker.patch("app.routers.chat.app_graph.invoke")
    mock_invoke.return_value = {
        "sql_valid": True,
        "analysis_result": "Simulated analysis results indicating rising revenue trends.",
        "generated_sql": "SELECT quarter, revenue FROM data_test_upload",
        "plotly_spec": '{"data":[], "layout":{}}',
        "report_path": "/static/reports/test_report.pdf"
    }

    # 5. Query the platform
    query_payload = {
        "session_id": "test-session-123",
        "file_id": file_id,
        "user_query": "show quarterly revenue trends"
    }
    
    query_response = client.post(
        "/api/chat/query",
        json=query_payload,
        headers=headers
    )
    
    assert query_response.status_code == status.HTTP_200_OK
    query_data = query_response.json()
    assert query_data["sender"] == "agent"
    assert "rising revenue trends" in query_data["content"]
    assert query_data["sql_query"] == "SELECT quarter, revenue FROM data_test_upload"
    assert query_data["report_path"] == "/static/reports/test_report.pdf"

    # 6. List sessions
    sessions_response = client.get("/api/chat/sessions", headers=headers)
    assert sessions_response.status_code == status.HTTP_200_OK
    assert len(sessions_response.json()) == 1
    assert sessions_response.json()[0]["id"] == "test-session-123"

    # 7. Get session detail
    session_detail = client.get("/api/chat/sessions/test-session-123", headers=headers)
    assert session_detail.status_code == status.HTTP_200_OK
    assert len(session_detail.json()["messages"]) == 2  # User message + agent response
