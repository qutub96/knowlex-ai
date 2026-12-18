import logging
from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.dependencies import get_db
from app.db.models import Document, Workspace, User
from app.schemas.document import DocumentResponse
from app.services.documents.validation import (
    DocumentValidationError,
    validate_document,
)
from app.services.storage.factory import get_storage_backend


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/workspaces",
    tags=["Documents"],
)


@router.post(
    "/{workspace_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    workspace_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # 1. Verify that the workspace belongs to the authenticated user.
    workspace = (
        db.query(Workspace)
        .filter(
            Workspace.id == workspace_id,
            Workspace.owner_id == current_user.id,
        )
        .first()
    )

    if workspace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found.",
        )

    # 2. Read at most the configured limit plus one byte.
    content = await file.read(settings.MAX_UPLOAD_SIZE_BYTES + 1)

    # 3. Keep only the filename, not any client-supplied path.
    original_filename = file.filename or ""
    safe_filename = PurePosixPath(
        original_filename.replace("\\", "/")
    ).name

    safe_filename = "".join(
        character
        for character in safe_filename
        if character.isprintable()
    )[:255]

    # 4. Validate the uploaded document.
    try:
        file_type = validate_document(
            filename=safe_filename,
            content_type=file.content_type,
            content=content,
            max_size_bytes=settings.MAX_UPLOAD_SIZE_BYTES,
        )
    except DocumentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    # 5. Generate an unpredictable internal storage key.
    storage_key = f"{uuid4().hex}.{file_type}"

    storage = get_storage_backend()

    # 6. Save the physical file.
    try:
        storage.save(storage_key, BytesIO(content))
    except Exception as exc:
        logger.exception("Document storage operation failed.")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to store the uploaded document.",
        ) from exc

    # 7. Create the document metadata record.
    document = Document(
        filename=safe_filename,
        storage_key=storage_key,
        file_type=file_type,
        file_size=len(content),
        status="uploaded",
        workspace_id=workspace.id,
    )

    try:
        db.add(document)

        # Write the row inside the current transaction.
        # This assigns database-generated values without committing.
        db.flush()

        # Load persisted values before the transaction is committed.
        db.refresh(document)

        # Build the response before commit so no ORM access is required
        # after the database transaction becomes durable.
        response = DocumentResponse.model_validate(document)

        # The database record is now committed.
        db.commit()

    except Exception as exc:
        db.rollback()

        # The transaction did not commit successfully, so remove the file.
        try:
            storage.delete(storage_key)
        except Exception:
            logger.exception(
                "Failed to clean up document after database failure: %s",
                storage_key,
            )

        logger.exception("Document database operation failed.")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save document metadata.",
        ) from exc

    return response