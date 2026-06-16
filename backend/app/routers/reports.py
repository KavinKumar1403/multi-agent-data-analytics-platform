import os
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_current_user
from app.models import User

logger = logging.getLogger("app.routers.reports")

router = APIRouter(prefix="/api/reports", tags=["reports"])

@router.get("/download/{filename}")
def download_report(
    filename: str,
    current_user: User = Depends(get_current_user)
):
    """Securely download generated PDF or HTML analytical reports."""
    # Prevent directory traversal attacks
    clean_filename = os.path.basename(filename)
    file_path = os.path.join("static", "reports", clean_filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report file not found."
        )
        
    return FileResponse(
        path=file_path,
        filename=clean_filename,
        media_type="application/octet-stream"
    )
