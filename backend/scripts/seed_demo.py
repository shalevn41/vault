"""Seeds the demo organization: Global Logistics Ltd.

Creates the org, one user per role, ingests the 8 fictional Hebrew procedures
from /demo_docs, and generates a sample chat history so the analytics screen
has something to show.

The chat history is DEMO DATA generated for presentation purposes — the
questions are scripted here, though the answers are produced by the real RAG
pipeline against the demo documents, and the timestamps are backdated across
the last ~10 days so the usage chart is not a single column.

The core functions (get_or_create_org, get_or_create_users, ingest_documents)
are reused by scripts/seed_additional_orgs.py for the other demo orgs.

Idempotent and additive: existing organizations and users are never touched.

Run from backend/:  python scripts/seed_demo.py
"""

import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Conversation,
    Document,
    DocumentStatus,
    Message,
    MessageRole,
    Organization,
    OrgStatus,
    Role,
    User,
    UserStatus,
)
from app.services.chunking import chunk_text  # noqa: E402
from app.services.embeddings import embed_texts  # noqa: E402
from app.services.llm import generate_answer  # noqa: E402
from app.services.parsing import parse_docx  # noqa: E402
from app.services.vectorstore import ensure_collection, search_chunks, upsert_chunks  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_DOCS_DIR = REPO_ROOT / "demo_docs"

ORG_NAME = "Global Logistics Ltd"
ORG_SLUG = "global-logistics"

# (email, full_name, role, password)
DEMO_USERS = [
    ("admin@globallogistics.demo", "מיכל אדמין", Role.org_admin, "DemoAdmin123"),
    ("editor@globallogistics.demo", "יוסי עורך", Role.editor, "DemoEditor123"),
    ("viewer@globallogistics.demo", "דנה צופה", Role.viewer, "DemoViewer123"),
]

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# Titles keyed by the numeric filename prefix, so the demo org gets proper
# Hebrew titles rather than transliterated filenames.
DOC_TITLES = {
    "01": "נוהל שחרור משלוח אישי",
    "02": "נוהל טיפול בחוסר מסמכים",
    "03": "נוהל עמיל מכס חדש",
    "04": "נוהל בדיקת תקינות מכולה בנמל",
    "05": "נוהל טיפול במשלוח פגום או ניזוק",
    "06": "נוהל חישוב והחזר מס יבוא",
    "07": "נוהל אישור תקן ובטיחות למוצרי חשמל מיובאים",
    "08": "נוהל ביטול הזמנת שילוח",
}

# (question, days_ago) — a few are deliberately outside the procedures so the
# "failed questions" report has genuine low-confidence entries.
DEMO_QUESTIONS = [
    ("מה עושים כשמשלוח מגיע עם חוסר במסמכים?", 9),
    ("כמה ימים יש ללקוח להשלים מסמכים חסרים?", 8),
    ("מה הנוהל כשמכולה מגיעה עם חותם שבור?", 7),
    ("מי אחראי על אישור פריקה בנמל?", 7),
    ("איך מחשבים את בסיס המס על משלוח מיובא?", 5),
    ("מה קורה למוצר חשמלי שנכשל בבדיקת מעבדה?", 4),
    ("עד מתי אפשר לבטל הזמנת שילוח בלי עלות?", 3),
    ("מה עושים עם משלוח שהגיע פגום?", 2),
    ("מה שעות הפעילות של המשרד בחיפה?", 2),
    ("איזה מלון מומלץ באילת?", 1),
    ("מה נדרש כדי לקלוט עמיל מכס חדש?", 1),
]

LOW_CONFIDENCE_THRESHOLD = 0.35
NOT_FOUND_ANSWER = "לא מצאתי תשובה לכך בנהלים"


def get_or_create_org(db, *, name: str, slug: str) -> tuple[Organization, bool]:
    org = db.scalar(select(Organization).where(Organization.slug == slug))
    if org:
        return org, False
    org = Organization(name=name, slug=slug, status=OrgStatus.active)
    db.add(org)
    db.flush()
    return org, True


def get_or_create_users(db, org: Organization, users_spec: list[tuple[str, str, Role, str]]) -> dict[str, User]:
    """Keyed by email, not role — an org can have more than one user per role
    (e.g. two viewers), which a role-keyed dict would silently collapse."""
    users: dict[str, User] = {}
    for email, full_name, role, password in users_spec:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                org_id=org.id,
                email=email,
                password_hash=hash_password(password),
                full_name=full_name,
                role=role,
                status=UserStatus.active,
            )
            db.add(user)
            db.flush()
            print(f"  user created: {email} ({role.value})")
        users[email] = user
    return users


def ingest_documents(
    db,
    org: Organization,
    uploader: User,
    *,
    docs_dir: Path,
    doc_titles: dict[str, str],
) -> int:
    ensure_collection()
    created = 0
    for path in sorted(docs_dir.glob("*.docx")):
        prefix = path.name.split("_")[0]
        title = doc_titles.get(prefix, path.stem)

        if db.scalar(select(Document).where(Document.org_id == org.id, Document.filename == path.name)):
            continue

        data = path.read_bytes()
        document = Document(
            org_id=org.id,
            title=title,
            filename=path.name,
            mime_type=DOCX_MIME,
            size_bytes=len(data),
            status=DocumentStatus.processing,
            uploaded_by=uploader.id,
            version=1,
        )
        db.add(document)
        db.flush()

        chunks = chunk_text(parse_docx(data))
        vectors = embed_texts(chunks)
        upsert_chunks(
            org_id=org.id,
            document_id=document.id,
            document_title=title,
            chunks=chunks,
            vectors=vectors,
        )
        document.status = DocumentStatus.ready
        created += 1
        print(f"  document ingested: {title} ({len(chunks)} chunks)")
    return created


def ask_question(db, org: Organization, asker: User, question: str, *, asked_at: datetime | None = None) -> dict:
    """Runs a question through the real RAG pipeline and persists it like a
    genuine chat turn. Returns a dict with the answer, confidence and sources
    for callers that want to print/verify the result."""
    asked_at = asked_at or datetime.now(timezone.utc)

    conversation = Conversation(org_id=org.id, user_id=asker.id, started_at=asked_at)
    db.add(conversation)
    db.flush()

    start = time.perf_counter()
    results = search_chunks(org.id, embed_texts([question])[0], top_k=6)
    top_score = results[0].score if results else 0.0

    if top_score < LOW_CONFIDENCE_THRESHOLD:
        answer = NOT_FOUND_ANSWER
        sources: list[str] = []
    else:
        chunks = [r.payload for r in results]
        answer = generate_answer(question, chunks)
        sources = list(dict.fromkeys(c["document_title"] for c in chunks))
    latency_ms = int((time.perf_counter() - start) * 1000)

    # created_at must be set explicitly: the column default is now(), which
    # would put every seeded message on today and flatten the usage chart
    # when asked_at is backdated.
    db.add(Message(conversation_id=conversation.id, role=MessageRole.user, content=question, created_at=asked_at))
    db.flush()
    db.add(
        Message(
            conversation_id=conversation.id,
            role=MessageRole.assistant,
            content=answer,
            retrieved_chunk_ids=[str(r.id) for r in results],
            confidence=top_score,
            latency_ms=latency_ms,
            created_at=asked_at,
        )
    )

    return {"answer": answer, "confidence": top_score, "sources": sources}


def seed_chat_history(db, org: Organization, users: dict[str, User]) -> int:
    if db.scalar(select(Conversation).where(Conversation.org_id == org.id)):
        print("  chat history already present — skipping")
        return 0

    askers = [users["viewer@globallogistics.demo"], users["editor@globallogistics.demo"]]
    created = 0

    for index, (question, days_ago) in enumerate(DEMO_QUESTIONS):
        asker = askers[index % len(askers)]
        asked_at = datetime.now(timezone.utc) - timedelta(days=days_ago, hours=index % 7)
        result = ask_question(db, org, asker, question, asked_at=asked_at)
        created += 1
        flag = "low confidence" if result["confidence"] < LOW_CONFIDENCE_THRESHOLD else f"{result['confidence']:.2f}"
        print(f"  q{index + 1:02d} ({days_ago}d ago) [{flag}] {question}")

    return created


def main() -> None:
    if not DEMO_DOCS_DIR.exists():
        raise SystemExit(f"demo_docs not found at {DEMO_DOCS_DIR} — run scripts/generate_demo_docs.py first")

    with SessionLocal() as db:
        org, org_created = get_or_create_org(db, name=ORG_NAME, slug=ORG_SLUG)
        print(f"organization: {org.name} ({'created' if org_created else 'already existed'})")

        users = get_or_create_users(db, org, DEMO_USERS)
        db.commit()

        editor = users["editor@globallogistics.demo"]
        docs = ingest_documents(db, org, editor, docs_dir=DEMO_DOCS_DIR, doc_titles=DOC_TITLES)
        db.commit()
        print(f"documents ingested: {docs}")

        conversations = seed_chat_history(db, org, users)
        db.commit()
        print(f"demo conversations created: {conversations}")

    print("\nDemo accounts:")
    for email, _, role, password in DEMO_USERS:
        print(f"  {role.value:<10} {email}  /  {password}")


if __name__ == "__main__":
    main()
