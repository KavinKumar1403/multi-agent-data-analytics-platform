from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, ConfigDict

# Authentication
class UserCreate(BaseModel):
    username: str
    password: str

class UserResponse(BaseModel):
    id: int
    username: str
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

# Files
class FileUploadResponse(BaseModel):
    id: int
    filename: str
    table_name: str
    row_count: int
    columns: Dict[str, str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Chat
class ChatQueryRequest(BaseModel):
    session_id: str
    file_id: int
    user_query: str

class ChatMessageResponse(BaseModel):
    id: int
    sender: str
    content: str
    sql_query: Optional[str] = None
    plotly_spec: Optional[str] = None
    report_path: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ChatSessionResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    messages: List[ChatMessageResponse] = []

    model_config = ConfigDict(from_attributes=True)
