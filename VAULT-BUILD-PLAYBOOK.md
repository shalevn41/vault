<div dir="rtl">

# Vault — מתודולוגיית הבנייה (Playbook)

המסמך מתעד את שיטת הבנייה של הפרויקט: המערכת נבנתה בשבעה שלבים עצמאיים, כאשר כל שלב מסתיים בקבוצת בדיקות אימות מוגדרת מראש. השלב הבא מתחיל רק אחרי שהאימות של הקודם עבר במלואו.

לכל שלב מתועדים כאן ההגדרה שהוזנה לסוכן הבנייה ובדיקות הקבלה שלו — כך שאפשר לשחזר את התהליך או לבקר כל שלב בנפרד.

**כלל זהב: לא עוברים שלב לפני שהאימות של השלב הקודם ירוק.**

---

## ✅ Phase 0 — תשתית (הושלם)

postgres + qdrant רצים בDocker. שים לב: דשבורד Qdrant של Vault בפורט **6335** (לא 6333).

---

## Phase 1 — ליבת Backend + התחברות

מה נבנה: שרת FastAPI, טבלאות במסד הנתונים, מערכת התחברות (JWT), ויצירת המשתמש הראשי שלך (super_admin).

פרומפט להדבקה:

```
Phase 0 is confirmed working. Move to Phase 1: FastAPI core backend,
SQLAlchemy models for all tables in CLAUDE.md, first Alembic migration,
auth (login/JWT/refresh/roles), and seed the super_admin user from env
variables. Explain each step in Hebrew, use Plan mode before writing code.
Stop after Phase 1 and give me exact curl commands to verify login works
before moving to Phase 2.
```

אימות בסוף השלב:
- השרת עולה בלי שגיאות
- פקודת curl להתחברות מחזירה access_token
- התחברות עם סיסמה שגויה מחזירה שגיאת 401

---

## Phase 2 — ארגונים, משתמשים והרשאות

מה נבנה: ניהול ארגונים (super_admin), ניהול משתמשים (org_admin), בידוד מלא בין ארגונים, יומן audit.

פרומפט להדבקה:

```
Phase 1 is confirmed working. Move to Phase 2: organizations and users
CRUD endpoints, role-based permissions exactly as defined in CLAUDE.md,
the shared org-isolation dependency (org_id always derived from JWT,
never from client), and the audit_log. Explain in Hebrew, Plan mode first.
Stop after Phase 2 and give me curl commands proving that two different
organizations cannot see each other's users.
```

אימות בסוף השלב:
- יצרת שני ארגונים לדוגמה
- משתמש מארגון א' לא רואה משתמשים מארגון ב'
- viewer מקבל 403 כשמנסה ליצור משתמש

---

## Phase 3 — צינור המסמכים (הלב של המערכת)

מה נבנה: העלאת PDF/Word ← פירוק לטקסט ← חיתוך לקטעים ← Embeddings ← שמירה בQdrant. כאן נכנס מפתח הOpenAI שלך לשימוש ראשון.

פרומפט להדבקה:

```
Phase 2 is confirmed working. Move to Phase 3: the document pipeline.
Upload endpoint (PDF + DOCX), parsing, chunking (~600 tokens, 100 overlap),
OpenAI text-embedding-3-large, upsert to Qdrant with org_id payload,
background processing with status tracking (processing/ready/failed).
Also create the 8 fictional Hebrew demo documents in /demo_docs as
described in CLAUDE.md. Explain in Hebrew, Plan mode first. Stop after
Phase 3 — I will upload a demo doc and check the chunks in the Qdrant
dashboard (port 6335) before Phase 4.
```

אימות בסוף השלב:
- העלאת מסמך דמו מסתיימת בסטטוס ready
- בדשבורד Qdrant (localhost:6335/dashboard) רואים collection עם נקודות
- לפני השלב הזה: ודא שהדבקת את מפתח הOpenAI האמיתי בקובץ .env

---

## Phase 4 — הצ'אט (RAG)

מה נבנה: שאלה בעברית ← חיפוש בQdrant ← תשובה מבוססת נהלים בלבד עם ציון מקורות ← תיעוד מלא של כל שאלה.

פרומפט להדבקה:

```
Phase 3 is confirmed working. Move to Phase 4: the RAG chat endpoint.
Embed the question, Qdrant search top_k=6 filtered by org_id,
low-confidence handling (<0.35 returns the "not found" Hebrew answer
and logs it), gpt-4.1-mini answering ONLY from context with source titles,
full message logging (chunks, confidence, latency) and conversations.
Explain in Hebrew, Plan mode first. Stop after Phase 4 and give me curl
commands to ask a Hebrew question and see a grounded Hebrew answer.
```

אימות בסוף השלב:
- שאלה על נוהל מהדמו מחזירה תשובה נכונה בעברית + שם המסמך
- שאלה על נושא שלא קיים מחזירה "לא מצאתי תשובה לכך בנהלים"
- שתי השאלות נרשמו במסד הנתונים

---

## Phase 5 — הממשק (Frontend)

מה נבנה: אפליקציית הWeb עצמה — התחברות, צ'אט, מסמכים, בעיצוב הכהה היוקרתי.

פרומפט להדבקה:

```
Phase 4 is confirmed working. Move to Phase 5: the React frontend.
Build in this order: login screen, chat screen, then documents, users,
orgs screens. Follow the "Dark Vault" design language in CLAUDE.md
EXACTLY (#050507 background, #CCFF00 accent used sparingly, Heebo
typography, massive display headings, RTL Hebrew-first, role-based
sidebar). Explain in Hebrew, Plan mode first. Stop after login + chat
work in the browser so I can review the design before the rest.
```

אימות בסוף השלב:
- מסך התחברות נפתח בדפדפן ונראה לפי העיצוב
- התחברות עובדת ומגיעים לצ'אט
- שאלה בצ'אט מחזירה תשובה עם מקורות
- הכל מיושר נכון בעברית (RTL)

---

## Phase 6 — אנליטיקס, פידבק וסיום

מה נבנה: הדשבורד למנהלים (שאלות נפוצות, שאלות שנכשלו, שימוש), פידבק 👍👎, טעינת ארגון הדמו, וdocker-compose סופי עם כל 4 השירותים.

פרומפט להדבקה:

```
Phase 5 is confirmed working. Move to Phase 6: analytics endpoints and
dashboard (summary cards, top questions, failed questions, usage chart),
thumbs up/down feedback, seed script for the demo org with sample users
per role, and the final docker-compose with all 4 services. Explain in
Hebrew, Plan mode first. Finish with a full end-to-end demo checklist
I can run.
```

אימות בסוף השלב:
- docker compose up מרים את כל המערכת מקצה לקצה
- מתחברים כviewer — רואים רק צ'אט
- מתחברים כeditor — רואים מסמכים ואנליטיקס
- הדשבורד מציג את השאלות ששאלת בבדיקות

---

## 🎉 אחרי Phase 6 — יש לך MVP מלא

הצעדים הבאים (מחוץ לבנייה): הקלטת דמו קצר, העלאת הriפו לGitHub (נכס לקורות החיים), והכנת הצגה לUPS. את זה נעשה ביחד בצ'אט.

## אם משהו נשבר בדרך

1. העתק את השגיאה המלאה ושלח לClaude Code — ברוב המקרים הוא יתקן לבד
2. אם הוא מסתבך או חוזר על אותה שגיאה — פתח שיחה עם Claude ("המשך Vault, תקוע בPhase X") עם צילום מסך
3. לעולם אל תמחק את תיקיית הפרויקט — הכל שמור בgit וניתן לשחזור

</div>
