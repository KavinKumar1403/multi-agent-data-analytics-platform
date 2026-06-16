import os
import shutil
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from app.database import get_db, engine
from app.models import User, UploadedFile
from app.schemas import FileUploadResponse
from app.auth import get_current_user
from app.agents.ingestion import DataIngestionAgent

logger = logging.getLogger("app.routers.files")

router = APIRouter(prefix="/api/files", tags=["files"])

# Initialize ingestion agent
ingestion_agent = DataIngestionAgent(engine)

# Ensure upload directory exists
UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload", response_model=FileUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not (file.filename.endswith('.csv') or file.filename.endswith('.xlsx') or file.filename.endswith('.xls')):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only CSV and Excel files are supported."
        )

    # Save file to temp location
    import time
    temp_filename = f"{int(time.time())}_{file.filename}"
    temp_path = os.path.join(UPLOAD_DIR, temp_filename)
    
    
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Run ingestion agent
        table_name, row_count, schema_info = ingestion_agent.ingest_file(temp_path, file.filename)
        
        # Save info to DB
        uploaded_file = UploadedFile(
            user_id=current_user.id,
            filename=file.filename,
            table_name=table_name,
            row_count=row_count
        )
        uploaded_file.set_columns(schema_info)
        db.add(uploaded_file)
        db.commit()
        db.refresh(uploaded_file)
        
        # We can remove the uploaded file if we want, or keep it.
        # Let's keep it in the uploads folder.
        
        return {
            "id": uploaded_file.id,
            "filename": uploaded_file.filename,
            "table_name": uploaded_file.table_name,
            "row_count": uploaded_file.row_count,
            "columns": schema_info,
            "created_at": uploaded_file.created_at
        }
    except Exception as e:
        logger.error(f"File upload and ingestion failed: {e}")
        # Clean up temp file if exists
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest file: {str(e)}"
        )

@router.get("/list", response_model=List[FileUploadResponse])
def list_files(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    files = db.query(UploadedFile).filter(UploadedFile.user_id == current_user.id).all()
    result = []
    for f in files:
        result.append({
            "id": f.id,
            "filename": f.filename,
            "table_name": f.table_name,
            "row_count": f.row_count,
            "columns": f.get_columns(),
            "created_at": f.created_at
        })
    return result

@router.get("/{id}/schema")
def get_file_schema(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    f = db.query(UploadedFile).filter(UploadedFile.id == id, UploadedFile.user_id == current_user.id).first()
    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found"
        )
    return {
        "filename": f.filename,
        "table_name": f.table_name,
        "columns": f.get_columns()
    }
