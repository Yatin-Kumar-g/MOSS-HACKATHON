import json
import logging
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from ai import ai_enabled
from auth import get_current_company
from database import get_db
import models
from rag.retrieval import search_documents
from routes.products import owned_product
from tree_generator import generate_tree_data, validate_tree
from tree_models import DiagnosticTree

router = APIRouter(tags=["Diagnostic trees"])
Symptom = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]


class GenerateTreeRequest(BaseModel):
    symptom: Symptom
    manual_text: str | None = Field(None, max_length=24_000)


class TreeDraft(BaseModel):
    symptom: Symptom
    tree: dict


class TreeStatus(BaseModel):
    status: Literal["published", "archived"]


class TreeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    version: int
    status: str
    symptom: str | None
    tree_json: str
    coverage_score: float


def save_draft(db: Session, product_id: int, symptom: str, tree: dict) -> DiagnosticTree:
    previous = db.query(DiagnosticTree).filter_by(product_id=product_id, symptom=symptom).order_by(DiagnosticTree.version.desc()).first()
    draft = DiagnosticTree(
        product_id=product_id, symptom=symptom, tree_json=json.dumps(tree),
        version=previous.version + 1 if previous else 1, status="draft", coverage_score=1.0,
    )
    db.add(draft)
    db.commit()
    return draft


@router.post("/products/{product_id}/trees", response_model=TreeOut, status_code=201)
def create_tree(
    product_id: int, payload: TreeDraft, db: Session = Depends(get_db),
    company: models.Company = Depends(get_current_company),
):
    owned_product(product_id, db, company)
    if not validate_tree(payload.tree):
        raise HTTPException(422, "Use a reachable, acyclic tree with a question at the root, two or more choices per question, and a diagnosis, action and reference in every leaf.")
    return save_draft(db, product_id, payload.symptom, payload.tree)


@router.post("/products/{product_id}/trees/generate", response_model=TreeOut, status_code=201)
def generate_tree(
    product_id: int, payload: GenerateTreeRequest, db: Session = Depends(get_db),
    company: models.Company = Depends(get_current_company),
):
    owned_product(product_id, db, company)
    if not ai_enabled():
        raise HTTPException(503, "Gemini is disabled. Configure GEMINI_API_KEY or create a tree from JSON.")
    manual = (payload.manual_text or "").strip()
    if not manual:
        manual = "\n\n".join(map(str, search_documents(db, payload.symptom, product_id, n_results=8)))
    if not manual:
        raise HTTPException(422, "Upload a matching text-based PDF or paste an excerpt from the manual.")
    try:
        tree = generate_tree_data(payload.symptom, manual)
    except Exception:
        logging.warning("Gemini diagnostic generation failed", exc_info=True)
        raise HTTPException(502, "Gemini could not generate a draft. Check the model configuration and try again.") from None
    if not validate_tree(tree):
        raise HTTPException(502, "Gemini returned an invalid tree. Try a more specific symptom or use the JSON editor.")
    return save_draft(db, product_id, payload.symptom, tree)


@router.get("/products/{product_id}/trees", response_model=list[TreeOut])
def list_trees(product_id: int, db: Session = Depends(get_db), company: models.Company = Depends(get_current_company)):
    owned_product(product_id, db, company)
    return db.query(DiagnosticTree).filter_by(product_id=product_id).order_by(DiagnosticTree.id.desc()).all()


@router.put("/products/{product_id}/trees/{tree_id}", response_model=TreeOut)
def update_status(
    product_id: int, tree_id: int, payload: TreeStatus, db: Session = Depends(get_db),
    company: models.Company = Depends(get_current_company),
):
    owned_product(product_id, db, company)
    tree = db.query(DiagnosticTree).filter_by(id=tree_id, product_id=product_id).first()
    if not tree:
        raise HTTPException(404, "Diagnostic tree not found.")
    if payload.status == "published":
        try:
            valid = validate_tree(json.loads(tree.tree_json))
        except (TypeError, ValueError):
            valid = False
        if not valid:
            raise HTTPException(422, "Only a valid diagnostic tree can be published.")
        db.query(DiagnosticTree).filter(
            DiagnosticTree.product_id == product_id,
            DiagnosticTree.symptom == tree.symptom,
            DiagnosticTree.id != tree_id,
            DiagnosticTree.status == "published",
        ).update({"status": "archived"})
        tree.published_at = datetime.now(timezone.utc)
    tree.status = payload.status
    db.commit()
    return tree
