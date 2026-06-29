import logging
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UploadedFile, ChatSession, ChatMessage
from app.schemas import ChatQueryRequest, ChatSessionResponse, ChatMessageResponse
from app.auth import get_current_user
from app.agents.graph import app_graph

logger = logging.getLogger("app.routers.chat")

router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.post("/query", response_model=ChatMessageResponse)
def query_platform(
    request: ChatQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # 1. Fetch file and verify user ownership
    uploaded_file = db.query(UploadedFile).filter(
        UploadedFile.id == request.file_id,
        UploadedFile.user_id == current_user.id
    ).first()
    
    if not uploaded_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ingested file not found or access denied."
        )

    # 2. Get or create ChatSession
    # If the requested session_id already exists, reuse the existing row
    # for the same user; otherwise generate a new id to avoid PK conflicts.
    requested_session_id = request.session_id
    session = db.query(ChatSession).filter(
        ChatSession.id == requested_session_id,
        ChatSession.user_id == current_user.id,
    ).first()

    if session is None:
        existing_any_user = db.query(ChatSession).filter(
            ChatSession.id == requested_session_id
        ).first()

        if existing_any_user is not None and existing_any_user.user_id == current_user.id:
            session = existing_any_user
        else:
            safe_session_id = requested_session_id
            if existing_any_user is not None:
                safe_session_id = f"{requested_session_id}-{uuid.uuid4().hex[:8]}"

            title = request.user_query[:50] + ("..." if len(request.user_query) > 50 else "")
            session = ChatSession(
                id=safe_session_id,
                user_id=current_user.id,
                title=title,
            )
            db.add(session)
            db.commit()
            db.refresh(session)








    # 3. Add User Prompt to Message History
    user_msg = ChatMessage(
        session_id=session.id,
        sender="user",
        content=request.user_query
    )
    db.add(user_msg)
    db.commit()

    # 4. Prepare LangGraph Initial State
    initial_state = {
        "user_query": request.user_query,
        "file_id": request.file_id,
        "table_name": uploaded_file.table_name,
        "schema_info": uploaded_file.get_columns(),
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

    # 5. Invoke LangGraph Orchestrator
    try:
        logger.info(f"Invoking Multi-Agent Graph for query: {request.user_query}")
        final_state = app_graph.invoke(initial_state)
        
        # Check if the execution generated any errors or analysis
        if not final_state.get("sql_valid"):
            err_msg = final_state.get("sql_error") or "Failed to validate generated SQL query after multiple retries."
            agent_content = f"Sorry, I encountered an issue executing your query:\n\n`{err_msg}`"
            agent_msg = ChatMessage(
                session_id=session.id,
                sender="agent",
                content=agent_content,
                sql_query=final_state.get("generated_sql")
            )
        else:
            agent_msg = ChatMessage(
                session_id=session.id,
                sender="agent",
                content=final_state.get("analysis_result") or "Analysis completed, but no written report was generated.",
                sql_query=final_state.get("generated_sql"),
                plotly_spec=final_state.get("plotly_spec"),
                report_path=final_state.get("report_path")
            )
            
        db.add(agent_msg)
        db.commit()
        db.refresh(agent_msg)
        
        return agent_msg
        
    except Exception as e:
        logger.error(f"Multi-Agent Graph execution failed: {e}")
        # Insert a fallback error message
        err_msg = ChatMessage(
            session_id=session.id,
            sender="agent",
            content=f"An unexpected system error occurred while processing your request: {str(e)}"
        )
        db.add(err_msg)
        db.commit()
        db.refresh(err_msg)
        return err_msg

@router.get("/sessions", response_model=List[ChatSessionResponse])
def get_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    sessions = db.query(ChatSession).filter(ChatSession.user_id == current_user.id).order_by(ChatSession.created_at.desc()).all()
    # Eager loading messages is handled by schemas
    return sessions

@router.get("/sessions/{id}", response_model=ChatSessionResponse)
def get_session(
    id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    session = db.query(ChatSession).filter(ChatSession.id == id, ChatSession.user_id == current_user.id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    return session
