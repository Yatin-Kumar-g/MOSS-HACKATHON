from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from sqlalchemy.orm import Session

from database import get_db
from auth import get_current_company
import models
from storage import external_link, remove_upload
from tree_models import DiagnosticSession, DiagnosticTree

router = APIRouter(tags=["Products"])


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

ProductLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


def require_product(product_id: int, db: Session) -> models.Product:
    product = db.get(models.Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found.")
    return product


def owned_product(product_id: int, db: Session, company: models.Company) -> models.Product:
    product = require_product(product_id, db)
    if product.company_id != company.id:
        raise HTTPException(403, "You do not own this product.")
    return product


class ProductCreateRequest(BaseModel):
    name: ProductLabel
    category: ProductLabel
    description: Optional[str] = Field(None, max_length=10000)
    image_url: Optional[str] = Field(None, max_length=500)


class ProductUpdateRequest(BaseModel):
    name: ProductLabel | None = None
    category: ProductLabel | None = None
    description: Optional[str] = Field(None, max_length=10000)
    image_url: Optional[str] = Field(None, max_length=500)


class CompanyInfo(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


class ProductOut(BaseModel):
    id: int
    name: str
    category: str
    description: Optional[str] = None
    image_url: Optional[str] = None
    company_id: int
    company: Optional[CompanyInfo] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Routes
# NOTE: /products/company/mine MUST be declared before /products/{product_id}
# ---------------------------------------------------------------------------

@router.post("/products/", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreateRequest,
    db: Session = Depends(get_db),
    current_company: models.Company = Depends(get_current_company),
):
    """Create a new product owned by the authenticated company."""
    product = models.Product(
        company_id=current_company.id,
        name=payload.name,
        category=payload.category,
        description=payload.description,
        image_url=external_link(payload.image_url) if payload.image_url else None,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.get("/products/", response_model=List[ProductOut])
def list_products(
    search: Optional[str] = Query(None, description="Filter by name, category, or description"),
    db: Session = Depends(get_db),
):
    """Return all products, optionally filtered by a search query. Public endpoint."""
    query = db.query(models.Product)
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            models.Product.name.ilike(pattern)
            | models.Product.category.ilike(pattern)
            | models.Product.description.ilike(pattern)
            | models.Product.company.has(models.Company.name.ilike(pattern))
        )
    products = query.order_by(models.Product.id).all()
    return products


@router.get("/products/company/mine", response_model=List[ProductOut])
def list_my_products(
    db: Session = Depends(get_db),
    current_company: models.Company = Depends(get_current_company),
):
    """Return all products belonging to the authenticated company."""
    products = (
        db.query(models.Product)
        .filter(models.Product.company_id == current_company.id)
        .all()
    )
    return products


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    """Return a single product by ID with company info. Public endpoint."""
    return require_product(product_id, db)


@router.put("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdateRequest,
    db: Session = Depends(get_db),
    current_company: models.Company = Depends(get_current_company),
):
    """Update a product owned by the authenticated company."""
    product = owned_product(product_id, db, current_company)

    if payload.name is not None:
        product.name = payload.name
    if payload.category is not None:
        product.category = payload.category
    if payload.description is not None:
        product.description = payload.description
    if payload.image_url is not None:
        product.image_url = external_link(payload.image_url) if payload.image_url else None

    db.commit()
    db.refresh(product)
    return product


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_company: models.Company = Depends(get_current_company),
):
    """Delete a product and all its documents/sessions owned by the authenticated company."""
    product = owned_product(product_id, db, current_company)
    paths = [document.file_path for document in product.documents]
    session_ids = db.query(models.ChatSession.id).filter_by(product_id=product_id)
    db.query(models.ChatMessage).filter(models.ChatMessage.session_id.in_(session_ids.statement)).delete(synchronize_session=False)
    db.query(DiagnosticSession).filter_by(product_id=product_id).delete()
    db.query(DiagnosticTree).filter_by(product_id=product_id).delete()
    db.query(models.ChatSession).filter_by(product_id=product_id).delete()
    for document in product.documents:
        db.delete(document)
    db.delete(product)
    db.commit()
    for path in paths:
        remove_upload(path)
