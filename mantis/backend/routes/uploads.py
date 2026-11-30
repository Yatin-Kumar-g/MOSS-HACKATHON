from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from auth import get_current_company
from database import get_db
import models
from rag.parser import validate_pdf
from routes.products import owned_product, require_product
from storage import MEDIA_TYPES, UPLOADS_DIR, external_link, remove_upload, uploaded_path

router = APIRouter(tags=["Support materials"])
MAX_FILE_SIZE = 25 * 1024 * 1024
MAX_BATCH_SIZE = 50 * 1024 * 1024


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    file_name: str
    file_path: str | None
    file_type: str
    external_url: str | None


class DocumentUpdate(BaseModel):
    file_name: str | None = Field(None, min_length=1, max_length=500)
    external_url: str | None = None
    file_type: str | None = None


@router.post("/products/{product_id}/upload", response_model=DocumentOut | list[DocumentOut], status_code=201)
def upload_document(
    product_id: int,
    files: list[UploadFile] | None = File(None),
    link_urls: list[str] | None = Form(None),
    link_types: list[str] | None = Form(None),
    link_texts: list[str] | None = Form(None),
    db: Session = Depends(get_db),
    company: models.Company = Depends(get_current_company),
):
    owned_product(product_id, db, company)
    count = len(files or []) + len(link_urls or [])
    if not 1 <= count <= 10:
        raise HTTPException(422, "Provide between 1 and 10 files or links per upload.")

    documents = []
    for index, url in enumerate(link_urls or []):
        url = external_link(url)
        label = link_texts[index].strip() if link_texts and index < len(link_texts) else ""
        kind = link_types[index] if link_types and index < len(link_types) else "link"
        documents.append(models.Document(
            product_id=product_id, file_name=(label or url)[:500],
            file_type="video" if kind == "video" else "link", external_url=url,
        ))

    paths = []
    total_size = 0
    try:
        for file in files or []:
            name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
            extension = Path(name).suffix.lower()
            if extension not in MEDIA_TYPES:
                raise HTTPException(415, "Upload a PDF, JPG, PNG, GIF, WebP, MP4, MOV or WebM file.")
            if file.size is not None and not 0 < file.size <= MAX_FILE_SIZE:
                raise HTTPException(413, "Each file must be between 1 byte and 25 MB.")
            disk_path = UPLOADS_DIR / f"{uuid4().hex}{extension}"
            relative_path = f"uploads/{disk_path.name}"
            paths.append(relative_path)
            size = 0
            with disk_path.open("xb") as output:
                while chunk := file.file.read(1024 * 1024):
                    size += len(chunk)
                    total_size += len(chunk)
                    if size > MAX_FILE_SIZE or total_size > MAX_BATCH_SIZE:
                        raise HTTPException(413, "Uploads are limited to 25 MB per file and 50 MB per batch.")
                    output.write(chunk)
            if not size:
                raise HTTPException(422, "Empty files cannot be uploaded.")
            if extension == ".pdf":
                try:
                    validate_pdf(disk_path)
                except (RuntimeError, ValueError) as exc:
                    raise HTTPException(422, "Upload a readable PDF without password protection.") from exc
            documents.append(models.Document(
                product_id=product_id, file_name=name[:500], file_path=relative_path,
                file_type=MEDIA_TYPES[extension][0],
            ))
        db.add_all(documents)
        db.commit()
    except Exception:
        db.rollback()
        for path in paths:
            remove_upload(path)
        raise

    return documents[0] if len(documents) == 1 else documents


def owned_document(document_id: int, db: Session, company: models.Company) -> models.Document:
    document = db.get(models.Document, document_id)
    if not document:
        raise HTTPException(404, "Document not found.")
    owned_product(document.product_id, db, company)
    return document


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, db: Session = Depends(get_db), company: models.Company = Depends(get_current_company)):
    document = owned_document(document_id, db, company)
    path = document.file_path
    db.delete(document)
    db.commit()
    remove_upload(path)


@router.put("/documents/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: int, payload: DocumentUpdate, db: Session = Depends(get_db),
    company: models.Company = Depends(get_current_company),
):
    document = owned_document(document_id, db, company)
    if payload.file_name is not None:
        name = payload.file_name.strip()
        if not name:
            raise HTTPException(422, "Enter a document name.")
        document.file_name = name
    if payload.external_url is not None:
        if document.file_path:
            raise HTTPException(422, "Only external links can change URL.")
        document.external_url = external_link(payload.external_url)
    if payload.file_type is not None and payload.file_type != document.file_type:
        if document.file_path or payload.file_type not in {"link", "video"}:
            raise HTTPException(422, "Only external links can change between link and video.")
        document.file_type = payload.file_type
    db.commit()
    return document


@router.get("/products/{product_id}/documents", response_model=list[DocumentOut])
def list_documents(product_id: int, db: Session = Depends(get_db)):
    require_product(product_id, db)
    return db.query(models.Document).filter_by(product_id=product_id).order_by(models.Document.id).all()


@router.get("/uploads/{filename}", include_in_schema=False)
def download_document(filename: str, db: Session = Depends(get_db)):
    relative_path = f"uploads/{filename}"
    document = db.query(models.Document).filter_by(file_path=relative_path).first()
    path = uploaded_path(relative_path)
    if not document or not path or not path.is_file():
        raise HTTPException(404, "File not found.")
    media_type = MEDIA_TYPES.get(path.suffix.lower(), ("", "application/octet-stream"))[1]
    return FileResponse(
        path, media_type=media_type, filename=document.file_name,
        content_disposition_type="inline" if media_type != "application/octet-stream" else "attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )
