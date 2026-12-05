<p align="center">
  <img src="docs/banner.svg" alt="CleverClassroom: an AI classroom and study space" width="100%">
</p>

<p align="center">
  <a href="https://github.com/sudh1404/CleverClassroom/actions/workflows/tests.yml"><img src="https://github.com/sudh1404/CleverClassroom/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/tests-178%20passing-2ea44f" alt="178 tests">
  <img src="https://img.shields.io/badge/Python-FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Next.js-React-000000?logo=nextdotjs&logoColor=white" alt="Next.js">
  <img src="https://img.shields.io/badge/MongoDB-Atlas-47A248?logo=mongodb&logoColor=white" alt="MongoDB">
  <img src="https://img.shields.io/badge/Gemini-RAG%20%2B%20OCR-4285F4?logo=googlegemini&logoColor=white" alt="Gemini">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
</p>

<h3 align="center">
  Upload any notes, slides, scans or links and study them with AI.<br>
  Every answer is grounded in your material and cited to the page.
</h3>

<p align="center">
  <a href="https://cleverclassroom.vercel.app"><b>Try the live app →</b></a><br>
  <sub>Free hosting: the server sleeps when idle, so the first request can take about a minute.</sub>
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#features">Features</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#evaluation">Evaluation</a> ·
  <a href="#run-it-locally">Run it</a> ·
  <a href="#deploy-it-for-free">Deploy</a> ·
  <a href="#tests">Tests</a>
</p>

---

## Overview

The night before an exam, a student has a 60-page scanned handout, two slide decks and a Google Doc of notes. A general
chatbot gives confident answers that may not match what was taught, with no way to check where they came from.

**CleverClassroom** is built around that problem, for both sides of a class:

- **Students** get a **Study space**: upload any document and study it with a **chat that answers only from the
  document and cites the page**, a **section-by-section summary**, **flashcards** and **quizzes**.
- **Teachers** get **Google Classroom-style classes**: a class code, a stream for announcements, notes, quizzes
  generated from their own notes, assignments with **AI grading**, a shared calendar and class insights.

What sets it apart from a typical "chat with your PDF" demo:

| Highlight | Why it matters |
|---|---|
| 📌 **Answers you can check** | Every answer cites passages as [1], [2]; clicking one scrolls the document to that page. If the material doesn't cover a question, it says so. |
| 🔎 **Hybrid retrieval** | BM25 keyword ranking *and* Gemini embeddings, fused with Reciprocal Rank Fusion, so exact terms ("3NF", "TLB") and paraphrases both work. |
| 📁 **Any document** | File types are detected from their contents; scanned pages, photos and handwriting are read with OCR; Google Docs links and Drive files work. |
| 🧱 **Validated AI output** | Summaries, flashcards, quizzes and grades are JSON checked against Pydantic schemas, with a self-repair retry. Final grades are computed in code. |
| 🔐 **Real permissions** | Signed session tokens, and teacher/student rights checked on every request by the backend, not just hidden in the UI. |
| 🛟 **Keeps working** | Busy or rate-limited models are retried and swapped for backups; slow work runs in the background; 178 tests run on every push. |

---

## Screenshots

<sub>Screenshots use sample class data.</sub>

### Study space

<p align="center">
  <img src="docs/screenshots/study-summary.png" alt="Study workspace: the document on the left and a structured summary on the right" width="100%">
</p>
<p align="center"><sub>The document on the left; a section-by-section summary with page references and key terms on the right.</sub></p>

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/study-chat.png" alt="Chat answer with citations; clicking [1] scrolled the document to page 3"></td>
    <td width="50%"><img src="docs/screenshots/quiz.png" alt="Quiz with instant feedback and explanations"></td>
  </tr>
  <tr>
    <td><sub><b>Cited chat.</b> Clicking [1] scrolled the document to page 3.</sub></td>
    <td><sub><b>Quizzes</b> with instant feedback and an explanation for every answer.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/flashcards.png" alt="Flashcards linked to their page"></td>
    <td><img src="docs/screenshots/study-home.png" alt="Study home with upload area, link box and document list"></td>
  </tr>
  <tr>
    <td><sub><b>Flashcards</b> covering the whole document, each linked to its page.</sub></td>
    <td><sub><b>Study home.</b> Drop several files, paste a link or import from Google Drive.</sub></td>
  </tr>
</table>

### Classrooms

<p align="center">
  <img src="docs/screenshots/class-stream.png" alt="A class page: header with class code, upcoming work, and the stream with an announcement and class comments" width="100%">
</p>
<p align="center"><sub>A class as the teacher sees it: the class code, what's coming up, and the stream with announcements and class comments.</sub></p>

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/quiz-generate.png" alt="Generating a quiz from the class notes"></td>
    <td width="50%"><img src="docs/screenshots/quiz-scores.png" alt="Every student's score on a quiz"></td>
  </tr>
  <tr>
    <td><sub><b>Quizzes from your notes.</b> All notes, one topic or one file, with an optional focus.</sub></td>
    <td><sub><b>Student scores</b> for each quiz, with the class average and who hasn't submitted.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/calendar.png" alt="Class calendar with exams, deadlines, holidays and private reminders"></td>
    <td><img src="docs/screenshots/classrooms.png" alt="Teacher home with reminders and class cards"></td>
  </tr>
  <tr>
    <td><sub><b>Class calendar.</b> Teachers post dates for everyone; anyone can add private reminders.</sub></td>
    <td><sub><b>Home.</b> Reminders for work to grade and deadlines, and every class with its code.</sub></td>
  </tr>
</table>

### On your phone, in light or dark mode

<p align="center">
  <img src="docs/screenshots/phones.png" alt="The app on a phone: home with reminders, a class stream, and the study chat in dark mode" width="90%">
</p>

---

## Features

### For students

| Feature | What it does |
|---|---|
| 📚 **Study space** | Upload one or many files (or paste a link, or pick from Google Drive) and study each in a split view: the document on the left, and **Chat**, **Summary**, **Flashcards** and **Quiz** on the right. |
| 💬 **Cited chat** | Answers come from the most relevant passages, with clickable citations that jump to the page. Short follow-ups ("explain more") keep the context. |
| 🧑‍🏫 **Class tutor** | The same cited chat over everything the teacher uploaded to a class. |
| ✅ **Quizzes and assignments** | Take the quizzes your teacher sets (answers are revealed only after submitting) and submit code or written work before the due date. |
| ⏰ **Reminders** | A reminders bell and "Coming up" lists for work due, quizzes not taken and exams, plus an optional email the day before. |
| 📅 **Calendar and to-do** | Class dates and deadlines in one calendar, plus private reminders only you can see. |

### For teachers

| Feature | What it does |
|---|---|
| 🏫 **Classes** | Create a class, share its code, and organise notes by topic. Uploads are indexed for the tutor automatically. |
| 📣 **Stream** | Post announcements; students comment underneath. Announcements can also be emailed to the class. |
| ❓ **Quizzes** | Write a quiz by hand or generate one from your notes (all of them, one topic or one file). See every student's score. |
| 📝 **AI grading** | Code is run against test cases in an isolated sandbox and Gemini scores a rubric; written answers get a rubric too. The final grade is computed in code, and results are sent to students when you choose. |
| 📊 **Insights** | Class standings, score distributions and an AI-written report on mastery gaps and students falling behind. |
| 📅 **Calendar** | Post exams, deadlines and holidays for the whole class, or add private reminders. |

### For everyone

- **Accounts:** sign up as a teacher or a student with email and password (Google sign-in can be switched on).
  Forgotten passwords are reset by email.
- **Works on phones** and has a **dark mode**.
- **Reads almost anything:** PDFs (including scans), photos, Word, PowerPoint (including picture-only slides), Excel,
  OpenDocument, EPUB, HTML, RTF, CSV and text or code files, recognised from their contents whatever their name. Public
  Google Docs, Slides, Sheets and Drive links, web pages and direct file links can be pasted in.

---

## How it works

```mermaid
flowchart LR
    U([Student / Teacher]) --> W[Next.js app]
    W <-->|session token| A[FastAPI]
    A --> IN[Ingestion<br/>type detection · conversion · OCR]
    IN --> IX[Indexer<br/>page-aware chunks · embeddings]
    IX --> DB[(MongoDB Atlas<br/>users · classes · chunks · files)]
    A --> T[Tutor / Study chat]
    A --> S[Summary · Flashcards · Quiz]
    A --> G[Graders]
    T --> R[Hybrid retriever<br/>BM25 + vectors + RRF]
    R --> DB
    G --> SB[Sandbox<br/>subprocess · timeout · limits]
    T & S & G & IN --> L[LLM client<br/>retries · backup models]
    L --> GM[Gemini]
    GH[GitHub Action<br/>daily] -->|reminder emails| A
```

### How a question is answered

1. **Ingestion.** An upload is identified from its bytes, converted if needed (images and picture-only slides become
   PDFs), and scanned pages are read with OCR. This runs in the background, so uploads return straight away.
2. **Indexing.** Text is split into overlapping, page-aware chunks, embedded with `gemini-embedding-001` and stored in
   MongoDB.
3. **Retrieval.** The question is ranked against the chunks with BM25 and with embedding similarity, and the two
   rankings are fused with Reciprocal Rank Fusion. Short follow-ups are expanded with the previous question first.
4. **Answer.** The top passages are numbered and given to Gemini, which must cite them as [1], [2]. The app returns the
   answer and its sources, and the UI turns each citation into a link to its page.

<details>
<summary><b>Hybrid retrieval with citations</b></summary>

<br>

Chunks never cross a page boundary, so every passage can be cited with its page number. BM25 catches exact terms and
acronyms that embeddings can blur; embeddings catch paraphrases that share no words with the text. Reciprocal Rank
Fusion (`score = Σ 1 / (60 + rank)`) combines the two without calibrating their scores against each other. For broad
requests such as "help me study this", which match no single passage, the opening passages are added so the model
always sees the material.
</details>

<details>
<summary><b>Quizzes grounded in the teacher's notes</b></summary>

<br>

With a focus ("price elasticity"), the most relevant passages are retrieved; without one, passages are spread evenly
across every selected file so the quiz covers all of the notes, not just the first pages. The prompt requires every
question to be answerable from those passages. Each question is validated (exactly four unique options, a valid answer
index, no "all of the above"), and a failed batch is sent back with its validation errors for one repair attempt.
</details>

<details>
<summary><b>Structured outputs that can't break the UI</b></summary>

<br>

Every generated artifact has a Pydantic schema: quiz questions, summaries (sections with points and pages, key terms),
flashcards and grading rubrics. Gemini is called in JSON mode, the reply is validated, and on failure the errors are sent
back for one repair attempt before a safe fallback. For grading, the model only scores the rubric; the weighted grade is
computed in code, and for code assignments the "approach" score is anchored to the real test pass rate.
</details>

<details>
<summary><b>OCR for scans, photos and handwriting</b></summary>

<br>

Only pages without selectable text are sent to Gemini's vision, about five pages per request, with a JSON schema for the
reply. Oversized batches are split automatically, recognised text is cached next to the file so each page is read once,
and mixed PDFs keep their real text. If OCR fails, the user gets a specific reason instead of an empty document.
</details>

<details>
<summary><b>Accounts and permissions</b></summary>

<br>

Signing in returns a signed JWT that the app sends with every request. Accounts are teachers (create classes) or
students (join with a code). Inside a class, only its teacher can post notes, announcements, quizzes, assignments and
class events, grade work or see class-wide results; students only see their own scores, and quiz answers are sent only
after submitting. Password reset links are single-use, expire after an hour, and only a hash of the token is stored.
</details>

<details>
<summary><b>Safe grading of student code</b></summary>

<br>

Student code never runs inside the API process. It runs in a separate Python process with restricted builtins (no
`import`, `open` or `eval`), a timeout, and CPU and memory limits on Linux. An infinite loop or a crash only affects that
process.
</details>

<details>
<summary><b>Resilience</b></summary>

<br>

All model calls go through one client. A busy model (503) is retried with backoff, then swapped for the next backup in
`FALLBACK_MODELS`, each with its own free-tier quota. Errors reach users as plain sentences ("Gemini is very busy right
now…"). Document processing runs in the background, one document at a time, and resumes after a restart. Uploaded files
are also stored in MongoDB (GridFS), because free hosts wipe their disks.
</details>

### Where things live

| Part | Path |
|---|---|
| Retrieval: chunking, BM25, embeddings, hybrid search, notes for quizzes | [`backend/app/rag/`](backend/app/rag) |
| File type detection, text extraction, OCR, link import | [`backend/app/utils/`](backend/app/utils) |
| AI agents: tutor, study tools, quiz, graders, planner, analysis | [`backend/app/agents/`](backend/app/agents) |
| Structured output schemas and grade calculation | [`backend/app/schemas/llm_outputs.py`](backend/app/schemas/llm_outputs.py) |
| Sessions and permissions | [`backend/app/api/access.py`](backend/app/api/access.py) |
| API routes | [`backend/app/api/`](backend/app/api) |
| LLM client with retries and backup models | [`backend/app/llm_client.py`](backend/app/llm_client.py) |
| Frontend pages and components | [`frontend/src/`](frontend/src) |
| Evaluation scripts | [`backend/evals/`](backend/evals) |

---

## Evaluation

**Quiz generation** (10 topics × 3 questions, `gemini-3.5-flash-lite`, JSON mode + Pydantic validation):

| Metric | Result |
|---|---:|
| Valid on the first try | **10 / 10 (100%)** |
| Fell back to built-in questions | 0 / 10 |
| Median time per quiz | **7.3 s** |

Both evaluations make real Gemini calls and write a full report to `backend/evals/results/` (for example
`quiz_latest.md`):

```bash
cd backend
python -m evals.run_evals quiz                                    # quiz validity and latency over 10 topics
python -m evals.run_evals retrieval --pdf notes1.pdf notes2.pdf   # Hit@1, Hit@5 and MRR: BM25 vs vector vs hybrid
```

The retrieval eval builds its own test set: for sampled chunks, Gemini writes a paraphrased question that the chunk
answers, and the script checks whether each search method finds that chunk.

---

## Tech stack

| Layer | Tools |
|---|---|
| **Backend** | Python · FastAPI · Beanie (MongoDB) · google-genai (Gemini, embeddings, vision) · NumPy · PyMuPDF · python-jose (JWT) · pytest |
| **Frontend** | Next.js · React · TypeScript · Tailwind CSS · Framer Motion · Recharts |
| **Infrastructure** | MongoDB Atlas · Render · Vercel · GitHub Actions · Docker |

---

## Run it locally

You need **Python 3.11+**, **Node.js 20+**, **MongoDB** (a local
[Community Server](https://www.mongodb.com/try/download/community) or a free [Atlas](https://www.mongodb.com/atlas)
cluster) and a free Gemini API key from [Google AI Studio](https://aistudio.google.com).

```powershell
# 1. Backend
cd backend
python -m venv venv
.\venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env             # then put your GOOGLE_API_KEY in .env
uvicorn main:app --reload --port 8001

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev                        # open http://localhost:3000
```

Prefer Docker? `docker compose up --build` starts MongoDB and the backend together.

### Settings (`backend/.env`)

| Variable | Purpose |
|---|---|
| `GOOGLE_API_KEY` | Gemini API key (**required** for the AI features) |
| `MONGO_URL` | MongoDB connection string (default `mongodb://localhost:27017`) |
| `GEMINI_MODEL`, `FALLBACK_MODELS` | Main model, and backups tried in order when it is busy or out of quota |
| `OCR_MODEL`, `EMBEDDING_MODEL` | Models for reading scans and for search embeddings |
| `PUBLIC_API_BASE_URL` | Address the browser uses to reach the API (default `http://127.0.0.1:8001`) |
| `JWT_SECRET` | Signs session tokens (optional: derived from the database URL if not set) |
| `BREVO_API_KEY`, `EMAIL_FROM` | Email for password resets, reminders and announcements (optional: printed to the log if not set) |
| `CRON_SECRET` | Lets the daily GitHub Action trigger reminder emails (optional) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_PICKER_API_KEY` | "Continue with Google" and "Import from Google Drive" (optional) |

Restart the backend after editing `.env`.

---

## Deploy it for free

| Part | Free service | Notes |
|---|---|---|
| Database and files | [MongoDB Atlas](https://www.mongodb.com/atlas) M0 | 512 MB. Uploaded files are stored here too (GridFS). |
| Backend | [Render](https://render.com) free web service | One-click setup from [`render.yaml`](render.yaml). Sleeps after 15 minutes idle. |
| Frontend | [Vercel](https://vercel.com) Hobby | Root directory `frontend`. |
| AI | [Gemini API](https://aistudio.google.com) free tier | Retries and backup models soften the rate limits. |
| Email (optional) | [Brevo](https://www.brevo.com) free | 300 emails a day from a verified sender address. |

1. **Atlas:** create a free cluster and a database user, allow access from anywhere (`0.0.0.0/0`), and copy the
   `mongodb+srv://...` connection string.
2. **Render:** New → Blueprint → this repository. Fill in `GOOGLE_API_KEY`, `MONGO_URL`, `PUBLIC_API_BASE_URL` (the
   Render URL) and `FRONTEND_ORIGINS` (the Vercel URL).
3. **Vercel:** import the repository, set the root directory to `frontend`, add `NEXT_PUBLIC_API_BASE_URL` (the Render
   URL), and deploy.

<details>
<summary><b>Optional extras</b></summary>

<br>

- **Email:** verify a sender address in Brevo, then set `BREVO_API_KEY` and `EMAIL_FROM` on Render.
- **Daily reminder emails:** set `CRON_SECRET` on Render, and add `API_URL` (the Render URL) and the same `CRON_SECRET`
  as GitHub repository secrets. [`.github/workflows/reminders.yml`](.github/workflows/reminders.yml) runs every morning
  and can be started by hand from the Actions tab.
- **Google sign-in:** create an OAuth client ID (Web application) in Google Cloud with the Vercel URL as an authorised
  JavaScript origin, and set `GOOGLE_CLIENT_ID` on Render. The button appears once it is set.
- **Import from Google Drive:** enable the Google Picker API and Google Drive API, create an API key restricted to your
  site, and set `GOOGLE_PICKER_API_KEY` on Render.
</details>

---

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest -q
```

**178 tests** run on every push with GitHub Actions, with no API key or database needed; the frontend is type-checked
and built in CI too. They cover sessions and permissions (teacher vs student, Google sign-in, password resets), file
storage that survives a wiped disk, file-type detection for every format, Google Docs and link import, OCR batching and
caching, model retries and backup models, chunking and hybrid ranking, quizzes built from notes, reminders, schema
validation and repair, grade calculation, the code sandbox and the eval pipeline.

<details>
<summary><b>Project structure</b></summary>

```
backend/
  main.py              FastAPI app and startup
  app/api/             Routes: auth, courses, announcements, quizzes, assignments, calendar, reminders, study, ...
  app/agents/          Tutor, study tools, quiz, code and theory graders, planner, analysis
  app/rag/             Chunking, BM25, embeddings, hybrid retriever, chunk storage
  app/utils/           File type detection, text extraction, OCR, link import
  app/schemas/         Pydantic schemas for every structured AI output
  app/llm_client.py    Gemini client with retries and backup models
  app/mailer.py        Email through Brevo, Resend or SMTP
  app/storage.py       Uploaded files on disk, with a copy in MongoDB (GridFS)
  evals/               Quiz and retrieval evaluations
  tests/               178 tests
frontend/
  src/app/             Pages: landing, sign-in, dashboard, study, classes (stream, quizzes, notes, ...)
  src/components/      Layout, calendar, quiz builder, stream, reminders, uploads
docs/                  Banner and screenshots
render.yaml            One-click backend deployment on Render
```
</details>

---

## Known limitations

- **Free-tier limits.** Gemini's free tier is rate-limited, so heavy use (large scans, many quizzes) can hit the daily
  quota. The free backend sleeps when idle (about a minute to wake up), and uploads are capped at 15 MB.
- **Search scale.** A class's chunks are ranked in memory, which is fast at classroom scale. Much larger libraries would
  move to a vector index such as MongoDB Atlas Vector Search.
- **Email deliverability.** Emails sent from a personal address through a free provider can land in spam until a domain
  is set up.
- **The sandbox is not a full security boundary.** It restricts builtins and resources; production use should run
  untrusted code in containers.
- **Page numbers for non-paged files.** Word, web and text files have no pages, so their citations point to the
  document rather than a page.

## Roadmap

- [x] Hybrid RAG tutor with page citations
- [x] Study space: chat, summary, flashcards and quizzes for any document
- [x] OCR for scans and photos; any file type; Google Docs, link and Drive import
- [x] Teacher and student accounts with signed sessions and server-side permissions
- [x] Class stream, quiz builder, calendar, reminders and email
- [x] Mobile layout and dark mode
- [x] Free deployment (Vercel, Render, MongoDB Atlas)
- [ ] Audio and video: lecture recordings and YouTube links
- [ ] Spaced-repetition scheduling for flashcards

---

<p align="center">
  Built by <a href="https://github.com/sudh1404">Sudharshana Suryanarayanan</a> ·
  <a href="https://www.linkedin.com/in/sudharshana-suryanarayanan-381878289/">LinkedIn</a>
</p>
