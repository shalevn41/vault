"""Adds a second round of chat activity across all three demo organizations,
so the analytics dashboard has enough volume/variety to actually show
something: multiple active users per org, a usage chart spread over several
days, and a handful of genuine low-confidence ("not found") answers next to
the grounded ones.

Reuses ask_question from seed_demo.py — same real pipeline (embed, search,
generate) as every other seeded question, not fabricated text.

NOT idempotent by design: running it twice adds the same questions twice.
It's meant to be run once as a one-off top-up, not as part of the regular
seed flow.

Run from backend/:  python scripts/seed_more_questions.py
"""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import Organization, User  # noqa: E402
from scripts.seed_demo import LOW_CONFIDENCE_THRESHOLD, ask_question  # noqa: E402

# (asker_email, question, days_ago) — days_ago spreads the usage chart across
# the last week instead of piling everything on today. Questions marked
# "out of scope" are deliberately unrelated to that org's documents.
ROUNDS = [
    {
        "org_slug": "global-logistics",
        "questions": [
            ("viewer@globallogistics.demo", "מה קורה אם מכולה מגיעה עם קרע במעטפת?", 6),
            ("editor@globallogistics.demo", "איזה טופס צריך למלא כשמתגלה נזק במשלוח?", 5),
            ("admin@globallogistics.demo", "מי מאשר את מעמד עמיל עצמאי לאחר 90 יום?", 4),
            ("viewer@globallogistics.demo", "האם אפשר לקבל החזר מס יבוא אם המוצר הוחזר לספק?", 3),
            ("editor@globallogistics.demo", "מה ההבדל בין נזק ניכר לנזק קוסמטי?", 2),
            ("admin@globallogistics.demo", "מה מזג האוויר היום באילת?", 0),  # out of scope
        ],
    },
    {
        "org_slug": "nordic-freight",
        "questions": [
            ("editor@nordicfreight.demo", "מה זה קוד HS ולמה הוא נחוץ?", 6),
            ("viewer1@nordicfreight.demo", "איך משקללים מכולה לצורך VGM?", 5),
            ("viewer2@nordicfreight.demo", "מה זה בול IMDG?", 4),
            ("admin@nordicfreight.demo", "כמה זמן אחרי הגעה נחשב עיכוב מכס?", 3),
            ("editor@nordicfreight.demo", "מה זה Demurrage?", 1),
            ("viewer1@nordicfreight.demo", "איזה מסעדת דגים הכי טובה בברגן?", 0),  # out of scope
        ],
    },
    {
        "org_slug": "meridian-legal",
        "questions": [
            ("editor@meridianlegal.demo", "מה זה KYC ומתי עושים את זה?", 5),
            ("admin@meridianlegal.demo", "מי מחליט אם יש ניגוד עניינים אמיתי?", 4),
            ("viewer1@meridianlegal.demo", "מה זה חומת סיני?", 3),
            ("viewer2@meridianlegal.demo", "מה כולל הסכם שכר טרחה?", 2),
            ("editor@meridianlegal.demo", "איך סוגרים תיק במערכת?", 1),
            ("admin@meridianlegal.demo", "איזה סרט משפטי הכי טוב לצפייה?", 0),  # out of scope
        ],
    },
]


def run_round(db, org_slug: str, questions: list[tuple[str, str, int]]) -> None:
    org = db.scalar(select(Organization).where(Organization.slug == org_slug))
    if org is None:
        raise SystemExit(f"organization not found: {org_slug} — run the matching seed script first")

    print(f"=== {org.name} ===")
    for email, question, days_ago in questions:
        asker = db.scalar(select(User).where(User.email == email))
        if asker is None:
            raise SystemExit(f"user not found: {email}")

        asked_at = datetime.now(timezone.utc) - timedelta(days=days_ago, hours=days_ago % 5)
        result = ask_question(db, org, asker, question, asked_at=asked_at)
        db.commit()

        status = "OK" if result["confidence"] >= LOW_CONFIDENCE_THRESHOLD else "LOW CONFIDENCE"
        print(f"  [{status}] ({result['confidence']:.2f}) {days_ago}d ago, {email}: {question}")


def main() -> None:
    with SessionLocal() as db:
        for round_spec in ROUNDS:
            run_round(db, round_spec["org_slug"], round_spec["questions"])


if __name__ == "__main__":
    main()
