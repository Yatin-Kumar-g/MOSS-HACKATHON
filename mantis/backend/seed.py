"""Install the optional local demo catalog and a published troubleshooting flow."""
import json
from datetime import datetime, timezone

import pymupdf as fitz

from auth import get_password_hash
from database import Base, SessionLocal, engine
from models import Company, Document, Product
from storage import UPLOADS_DIR
from tree_models import DiagnosticTree

DEMO_EMAIL = "demo@mantis.example.com"
DEMO_PASSWORD = "MantisDemo2026!"
PRODUCT_NAME = "SoundLeaf Mini"
MANUAL_NAME = "SoundLeaf Mini Demo Guide.pdf"


def leaf(diagnosis: str, action: str) -> dict:
    return {"type": "leaf", "diagnosis": diagnosis, "action": action, "reference": f"{MANUAL_NAME}, page 1"}


TREE = {
    "root": "power",
    "nodes": {
        "power": {"type": "question", "text": "Does the speaker show a status light?", "options": {"Yes": "nearby", "No": "charge"}},
        "nearby": {"type": "question", "text": "Is the speaker within one metre of your phone?", "options": {"Yes": "discoverable", "No": "distance"}},
        "discoverable": {"type": "question", "text": "Is the status light blinking blue?", "options": {"Yes": "select", "No": "pair_mode"}},
        "charge": leaf("The speaker may need charging.", "Connect the supplied USB cable. Retry after the status light comes on."),
        "distance": leaf("The phone may be too far away to pair.", "Move the speaker within one metre of the phone and try pairing again."),
        "select": leaf("The speaker is ready to pair.", "Open Bluetooth settings and select SoundLeaf Mini."),
        "pair_mode": leaf("The speaker is not in pairing mode.", "Press the Bluetooth button until the light blinks blue, then select SoundLeaf Mini on your phone."),
    },
}


def write_demo_manual(path):
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((54, 65), "SoundLeaf Mini", fontsize=22)
        page.insert_text((54, 95), "Fictional demo product | Support guide", fontsize=12)
        page.insert_textbox(
            fitz.Rect(54, 125, 535, 750),
            "Bluetooth pairing\n"
            "Move the speaker within one metre of your phone. Press the Bluetooth button "
            "until the status light blinks blue. Open Bluetooth settings and select SoundLeaf Mini.\n\n"
            "Charging\n"
            "If there is no status light, connect the supplied USB cable and wait for the light. "
            "An amber light shows that the speaker is charging.\n\n"
            "Low volume\n"
            "First check the volume on your phone, then raise the speaker volume one step at a time. "
            "Check that the phone is playing audio through SoundLeaf Mini.",
            fontsize=12,
        )
        pdf.save(path)


def seed_db():
    Base.metadata.create_all(bind=engine)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    with SessionLocal.begin() as db:
        company = db.query(Company).filter_by(email=DEMO_EMAIL).first()
        if not company:
            company = Company(name="Mantis Demo Studio", email=DEMO_EMAIL, password_hash=get_password_hash(DEMO_PASSWORD))
            db.add(company)
            db.flush()
        product = db.query(Product).filter_by(company_id=company.id, name=PRODUCT_NAME).first()
        if not product:
            product = Product(
                company_id=company.id, name=PRODUCT_NAME, category="Audio",
                description="A fictional Bluetooth speaker with a searchable manual and a guided pairing walkthrough.",
            )
            db.add(product)
            db.flush()

        filename = "soundleaf_mini_demo.pdf"
        path = UPLOADS_DIR / filename
        if not path.exists():
            write_demo_manual(path)
        if not db.query(Document).filter_by(product_id=product.id, file_path=f"uploads/{filename}").first():
            db.add(Document(product_id=product.id, file_name=MANUAL_NAME, file_path=f"uploads/{filename}", file_type="pdf"))
        if not db.query(DiagnosticTree).filter_by(product_id=product.id, symptom="Bluetooth pairing").first():
            db.add(DiagnosticTree(
                product_id=product.id, symptom="Bluetooth pairing", version=1, status="published",
                coverage_score=1.0, tree_json=json.dumps(TREE), published_at=datetime.now(timezone.utc),
            ))
    print(f"Demo ready: {PRODUCT_NAME}. Local company login: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    seed_db()
