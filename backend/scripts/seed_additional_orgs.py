"""Seeds two more demo organizations, each from a different industry, to
demonstrate real multi-tenant isolation (not just Global Logistics again):

- Nordic Freight AS       — freight forwarding / customs
- Meridian Legal Partners — law firm

Reuses the pipeline functions from seed_demo.py (org/user creation, document
ingestion, chat Q&A) rather than duplicating them. Idempotent and additive.

Run from backend/:  python scripts/seed_additional_orgs.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import SessionLocal  # noqa: E402
from app.models import Role  # noqa: E402
from scripts.seed_demo import (  # noqa: E402
    LOW_CONFIDENCE_THRESHOLD,
    ask_question,
    get_or_create_org,
    get_or_create_users,
    ingest_documents,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

ORGS = [
    {
        "name": "Nordic Freight AS",
        "slug": "nordic-freight",
        "docs_dir": REPO_ROOT / "demo_docs_nordic_freight",
        "doc_titles": {
            "01": "נוהל הצהרת מכס ליצוא/יבוא ימי",
            "02": "נוהל אריזה וסימון למשלוח ימי",
            "03": "נוהל טיפול בעיכוב שחרור מטען במכס",
        },
        "users": [
            ("admin@nordicfreight.demo", "אנדרס אדמין", Role.org_admin, "NordicAdmin123"),
            ("editor@nordicfreight.demo", "לארס עורך", Role.editor, "NordicEditor123"),
            ("viewer1@nordicfreight.demo", "אינגריד צופה", Role.viewer, "NordicViewer123"),
            ("viewer2@nordicfreight.demo", "פרייה צופה", Role.viewer, "NordicViewer456"),
        ],
        "editor_email": "editor@nordicfreight.demo",
        "asker_email": "admin@nordicfreight.demo",
        "verification_questions": [
            "מה זה VGM ומתי צריך להגיש אותו?",
            "מה עושים כשיש עיכוב בשחרור מטען במכס?",
            "אילו מסמכים נדרשים לפני הגשת הצהרת מכס?",
        ],
    },
    {
        "name": "Meridian Legal Partners",
        "slug": "meridian-legal",
        "docs_dir": REPO_ROOT / "demo_docs_meridian_legal",
        "doc_titles": {
            "01": "נוהל קליטת לקוח חדש",
            "02": "נוהל בדיקת ניגוד עניינים",
            "03": "נוהל ארכוב תיקים וסגירת תיק",
        },
        "users": [
            ("admin@meridianlegal.demo", 'עו"ד רונית אדמין', Role.org_admin, "MeridianAdmin123"),
            ("editor@meridianlegal.demo", 'עו"ד תומר עורך', Role.editor, "MeridianEditor123"),
            ("viewer1@meridianlegal.demo", 'עו"ד גלית צופה', Role.viewer, "MeridianViewer123"),
            ("viewer2@meridianlegal.demo", 'עו"ד אורי צופה', Role.viewer, "MeridianViewer456"),
        ],
        "editor_email": "editor@meridianlegal.demo",
        "asker_email": "admin@meridianlegal.demo",
        "verification_questions": [
            "מה השלבים בבדיקת ניגוד עניינים ללקוח חדש?",
            "כמה זמן צריך לשמור תיק סגור לפני שאפשר להשמיד אותו?",
            "מה נדרש בפגישת האינטייק עם לקוח חדש?",
        ],
    },
]


def seed_org(db, spec: dict) -> None:
    org, created = get_or_create_org(db, name=spec["name"], slug=spec["slug"])
    print(f"organization: {org.name} ({'created' if created else 'already existed'})")

    users = get_or_create_users(db, org, spec["users"])
    db.commit()

    if not spec["docs_dir"].exists():
        raise SystemExit(f"{spec['docs_dir']} not found — run the matching generate_org_*_docs.py first")

    editor = users[spec["editor_email"]]
    docs = ingest_documents(db, org, editor, docs_dir=spec["docs_dir"], doc_titles=spec["doc_titles"])
    db.commit()
    print(f"documents ingested: {docs}")

    asker = users[spec["asker_email"]]
    print("verification questions:")
    for question in spec["verification_questions"]:
        result = ask_question(db, org, asker, question)
        db.commit()
        status = "OK" if result["confidence"] >= LOW_CONFIDENCE_THRESHOLD else "LOW CONFIDENCE"
        print(f"  [{status}] ({result['confidence']:.2f}) {question}")
        print(f"      sources: {', '.join(result['sources']) or '(none)'}")
        print(f"      answer: {result['answer'][:150].replace(chr(10), ' ')}...")

    print("accounts:")
    for email, _, role, password in spec["users"]:
        print(f"  {role.value:<10} {email}  /  {password}")
    print()


def main() -> None:
    with SessionLocal() as db:
        for spec in ORGS:
            seed_org(db, spec)


if __name__ == "__main__":
    main()
