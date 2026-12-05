<p align="center">
  <img src="docs/banner.svg" alt="CleverClassroom: study anything with AI" width="100%">
</p>

<p align="center">
  <a href="https://github.com/sudh1404/CleverClassroom/actions/workflows/tests.yml"><img src="https://github.com/sudh1404/CleverClassroom/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Next.js-frontend-000000?logo=nextdotjs&logoColor=white" alt="Next.js">
  <img src="https://img.shields.io/badge/MongoDB-database-47A248?logo=mongodb&logoColor=white" alt="MongoDB">
  <img src="https://img.shields.io/badge/Gemini-LLM%20%2B%20embeddings-4285F4?logo=googlegemini&logoColor=white" alt="Gemini">
  <img src="https://img.shields.io/badge/tests-173%20passing-2ea44f" alt="173 tests">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
</p>

<p align="center">
  <b>Upload any notes, slides, scans or links. Chat with them, get a structured summary, and practise with<br>
  flashcards and quizzes. Every answer is grounded in your material and cited to the page.</b>
</p>

<p align="center">
  🔗 <b>Live demo:</b> <a href="https://cleverclassroom.vercel.app">cleverclassroom.vercel.app</a><br>
  <sub>Runs on free hosting: the backend sleeps when idle, so the first request can take about a minute.</sub>
</p>

<p align="center">
  <a href="#-overview">Overview</a> ·
  <a href="#-see-it-in-action">Screenshots</a> ·
  <a href="#-features">Features</a> ·
  <a href="#%EF%B8%8F-architecture">Architecture</a> ·
  <a href="#-how-the-ai-works">How the AI works</a> ·
  <a href="#-run-it-locally">Run it</a> ·
  <a href="#%EF%B8%8F-deploy-it-for-free">Deploy</a> ·
  <a href="#%EF%B8%8F-known-limitations">Limitations</a>
</p>

---

## 💡 Overview

The night before an exam, a student has a 60-page scanned handout, two slide decks and a Google Doc of notes. Asking a
general chatbot gives confident answers that may not match what was taught, and there is no way to check where they
came from.

**CleverClassroom** is a learning platform for students and teachers built around that problem. A **Study space** lets a
student upload any document (or paste a link) and study it with four tools: a **chat** that answers only from the
document and cites the page, a **section-by-section summary**, **flashcards** and **quizzes**. Teachers run
**classrooms** with course materials, AI-generated quizzes and **AI grading** of assignments.

**What makes it different from a typical "chat with your PDF" demo:**

- 📌 **Every answer shows its source.** Answers cite passages as [1], [2], and clicking a citation scrolls the document
  to that page. If the material doesn't cover a question, the tutor says so.
- 🔎 **Hybrid retrieval, not just embeddings.** Questions are matched with BM25 keyword ranking *and* Gemini embeddings,
  fused with Reciprocal Rank Fusion, so exact terms ("3NF", "TLB") and paraphrases both work.
- 📁 **Any document, any name.** File types are detected from their contents, so a PDF saved as `notes` or `answer.py`
  still opens as a PDF. Scanned pages, photos and handwriting are read with OCR, and public Google Docs links work.
- 🧱 **Structured, validated AI output.** Summaries, flashcards, quizzes and grades are JSON checked against Pydantic
  schemas, with one self-repair retry, so the UI never receives half-formed data. Final grades are computed in code,
  anchored to real test results.
- 🛟 **Built to keep working.** Busy or rate-limited models are retried and swapped for backup models, slow work runs
  in the background, and 173 automated tests run on every push.

---

## 🎬 See it in action

<p align="center">
  <img src="docs/screenshots/study-summary.png" alt="Study workspace: the document on the left and a structured summary on the right" width="95%">
</p>
<p align="center"><sub>The Study workspace on a real project guide: the document on the left, a section-by-section summary
with page references and key terms on the right.</sub></p>

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/study-chat.png" alt="Chat answer with citations; clicking [3] scrolled the document to page 3"></td>
    <td width="50%"><img src="docs/screenshots/study-home.png" alt="Study home with upload area, link box and document list"></td>
  </tr>
  <tr>
    <td><sub><b>Chat with citations.</b> Clicking [3] scrolled the document to page 3.</sub></td>
    <td><sub><b>Study home.</b> Drop several files at once or paste a link; each document shows its status.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/flashcards.png" alt="Flashcards generated from the document, each linked to its page"></td>
    <td><img src="docs/screenshots/quiz.png" alt="Quiz with instant feedback and explanations"></td>
  </tr>
  <tr>
    <td><sub><b>Flashcards</b> covering the whole document, each linked to its page.</sub></td>
    <td><sub><b>Quizzes</b> with instant feedback and an explanation for every answer.</sub></td>
  </tr>
</table>

<p align="center">
  <img src="docs/screenshots/classrooms.png" alt="Classrooms home with class codes" width="80%">
</p>
<p align="center"><sub>Classrooms: teachers create a class and share its code; students join and get the tutor, quizzes and
assignments for that course.</sub></p>

---

## ✨ Features

### For students

| Feature | What it does |
|---|---|
| 📚 **Study space** | Upload one or many files (or paste a link) and study each in a split view: the document on the left, and **Chat**, **Summary**, **Flashcards** and **Quiz** on the right. |
| 💬 **Cited chat** | Answers come from the document's most relevant passages, with clickable citations that jump to the page. Short follow-ups ("explain more") keep the context. |
| 📝 **Summaries, flashcards, quizzes** | Generated from the whole document as validated JSON, cached per document, and linked back to pages. |
| 🧑‍🏫 **Course tutor** | The same cited chat over everything a teacher uploaded to a class, plus any file the student attaches. |
| 📅 **Planner and progress** | A study planner that focuses on weak topics, a per-topic mastery profile, calendar and to-do list. |

### For teachers

| Feature | What it does |
|---|---|
| 🏫 **Classrooms** | Create classes with join codes, organise materials by topic; uploads are indexed for the tutor automatically. |
| 🔐 **Accounts and permissions** | Sign up with Google or email as a teacher or a student. Sessions are signed tokens (JWT), and only a class's teacher can post notes, set quizzes and assignments, grade or post class events: the backend checks every request, not just the UI. |
| ❓ **Quizzes** | Write a quiz by hand or generate one from the class notes (all of them, one topic or one file). Students get the answers only after submitting; teachers see every student's score. |
| 📅 **Class calendar and reminders** | Teachers post dates for the whole class; anyone can add private reminders. A reminders bell shows work due, quizzes not taken and submissions waiting to be graded. |
| ✅ **AI grading** | Code is run against test cases in an isolated sandbox; Gemini scores a rubric; the final grade is computed in code. Theory answers get a rubric too. |
| 📊 **Class insights** | AI-written reports on class health, mastery gaps and students falling behind. |

### Documents it can read

PDFs (including scanned ones), photos and images, Word, PowerPoint (including picture-only slides), Excel, OpenDocument,
EPUB, HTML, RTF, CSV and any text or code file, recognised from their contents whatever their name. Public **Google
Docs, Slides, Sheets and Drive** links, web pages and direct file links can be pasted in. Old `.doc/.ppt/.xls` files are
converted automatically when LibreOffice is installed.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    U([Student / Teacher]) --> W[Next.js app]
    W <--> A[FastAPI]
    A --> IN[Ingestion<br/>type detection · conversion · OCR]
    IN --> IX[Indexer<br/>page-aware chunks · embeddings]
    IX --> DB[(MongoDB<br/>documents · chunks · chats)]
    A --> T[Tutor / Study chat]
    A --> S[Summary · Flashcards · Quiz]
    A --> G[Graders]
    T --> R[Hybrid retriever<br/>BM25 + vectors + RRF]
    R --> DB
    G --> SB[Sandbox<br/>subprocess · timeout · limits]
    T & S & G & IN --> L[LLM client<br/>retries · backup models]
    L --> GM[Gemini]
```

### How a question is answered

1. **Ingestion.** An upload is identified from its bytes, converted if needed (images and picture-only slides become
   PDFs), and scanned pages are read with OCR. This runs in the background, so uploads return instantly.
2. **Indexing.** Text is split into overlapping, page-aware chunks, embedded with `gemini-embedding-001` and stored in
   MongoDB.
3. **Retrieval.** A question is ranked against the chunks with BM25 and with embedding similarity; the two rankings are
   fused with Reciprocal Rank Fusion. Short follow-ups are expanded with the previous question first.
4. **Answer.** The top passages are numbered and given to Gemini, which must cite them as [1], [2]. The app returns the
   answer plus the sources, and the UI turns each citation into a link to its page.

### Where things live

| Layer | Path |
|---|---|
| Retrieval: chunking, BM25, embeddings, hybrid search, storage | [`backend/app/rag/`](backend/app/rag) |
| File type detection, link import, OCR | [`backend/app/utils/`](backend/app/utils) |
| Agents: tutor, study tools, quiz, graders, planner, analysis | [`backend/app/agents/`](backend/app/agents) |
| Structured output schemas and grade calculation | [`backend/app/schemas/llm_outputs.py`](backend/app/schemas/llm_outputs.py) |
| LLM client with retries and backup models | [`backend/app/llm_client.py`](backend/app/llm_client.py) |
| API routes | [`backend/app/api/`](backend/app/api) |
| Frontend | [`frontend/src/`](frontend/src) |
| Evaluation scripts | [`backend/evals/`](backend/evals) |

---

## 🧠 How the AI works

<details>
<summary><b>Hybrid retrieval with citations</b></summary>

<br>

Chunks never cross a page boundary, so every passage can be cited with its page number. BM25 catches exact terms and
acronyms that embeddings can blur; embeddings catch paraphrases that share no words with the text. Reciprocal Rank
Fusion (`score = Σ 1 / (60 + rank)`) combines the two without having to calibrate their scores against each other.
For broad requests such as "help me study this", which match no single passage, the opening passages of the document
are added so the model always sees the material.
</details>

<details>
<summary><b>Structured outputs that can't break the UI</b></summary>

<br>

Every generated artifact has a Pydantic schema: quiz questions (exactly four unique options, a valid answer index, no
"all of the above"), summaries (sections with points and pages, key terms), flashcards and grading rubrics. Gemini is
called in JSON mode (or with the schema itself), the reply is validated, and on failure the validation errors are sent
back for one repair attempt before a safe fallback. For grading, the model only scores the rubric; the weighted grade is
computed in code, and for code assignments the "approach" score is anchored to the real test pass rate.
</details>

<details>
<summary><b>OCR for scans, photos and handwriting</b></summary>

<br>

Only pages without selectable text are sent to Gemini's vision, about five pages per request, with a JSON schema for the
reply. Oversized batches are split automatically, the recognised text is cached next to the file so each page is read
once, and mixed PDFs keep their real text. If OCR fails, the student gets a specific reason (free-tier limit, model,
API key) instead of an empty document.
</details>

<details>
<summary><b>Safe grading of student code</b></summary>

<br>

Student code never runs inside the API process. It runs in a separate Python process with restricted builtins (no
`import`, `open` or `eval`), a timeout, and CPU and memory limits on Linux. An infinite loop or a crash only affects that
process, and the grade falls back to the test results if the model is unavailable.
</details>

<details>
<summary><b>Resilience</b></summary>

<br>

All model calls go through one client. A busy model (503) is retried with backoff; a busy or rate-limited model is then
swapped for the next backup in `FALLBACK_MODELS`, each with its own free-tier quota. Errors reach the student as plain
sentences ("Gemini is very busy right now…"). Document processing runs in the background, one document at a time, and
resumes after a restart.
</details>

---

## 📏 Evaluation

**Quiz generation** (10 topics × 3 questions, `gemini-3.5-flash-lite`, JSON mode + Pydantic validation):

| Metric | Result |
|---|---:|
| Valid on the first try | **10 / 10 (100%)** |
| Fell back to built-in questions | 0 / 10 |
| Median time per quiz | **7.3 s** |

Full report: [`backend/evals/results/quiz_latest.md`](backend/evals/results/quiz_latest.md).

Both evaluations run with real Gemini calls and write a report to `backend/evals/results/`:

```bash
cd backend
python -m evals.run_evals quiz                                    # quiz JSON validity and latency over 10 topics
python -m evals.run_evals retrieval --pdf notes1.pdf notes2.pdf   # Hit@1, Hit@5 and MRR: BM25 vs vector vs hybrid
```

The retrieval eval builds its own test set: for sampled chunks, Gemini writes a paraphrased question that the chunk
answers, and the script checks whether each search method finds that chunk. Generated questions are cached so runs are
comparable.

---

## 🧰 Tech stack

**Backend:** Python · FastAPI · Beanie (MongoDB ODM) · google-genai (Gemini, embeddings, vision) · NumPy · PyMuPDF ·
python-docx · python-pptx · openpyxl · httpx · pytest
**Frontend:** Next.js · React · TypeScript · Tailwind CSS · react-markdown · Recharts
**Infrastructure:** MongoDB · Docker Compose · GitHub Actions

---

## 🚀 Run it locally

You need **Python 3.11+**, **Node.js 20+**, **MongoDB** ([Community Server](https://www.mongodb.com/try/download/community),
installed as a service, or a free [Atlas](https://www.mongodb.com/atlas) cluster) and a free Gemini API key from
[Google AI Studio](https://aistudio.google.com).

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

### Configuration (`backend/.env`)

| Variable | Purpose | Default |
|---|---|---|
| `GOOGLE_API_KEY` | Gemini API key (required for AI features) | |
| `GEMINI_MODEL` | Main model for chat, summaries, quizzes and grading | `gemini-flash-latest` |
| `FALLBACK_MODELS` | Backup models, tried in order when the main one is busy or out of quota | `gemini-3.1-flash-lite,gemini-3.8-flash,gemini-2.5-flash` |
| `OCR_MODEL` | Model used to read scanned pages | same as `GEMINI_MODEL` |
| `EMBEDDING_MODEL` | Embedding model for search | `gemini-embedding-001` |
| `MONGO_URL` | MongoDB connection string | `mongodb://localhost:27017` |
| `PUBLIC_API_BASE_URL` | Address the browser uses to reach the API | `http://127.0.0.1:8001` |

Restart the backend after editing `.env`. Course files uploaded before indexing existed can be indexed with
`POST /api/v1/courses/{course_id}/reindex`.

---

## ☁️ Deploy it for free

The whole app runs on free tiers:

| Part | Free service | Notes |
|---|---|---|
| Database and file storage | [MongoDB Atlas](https://www.mongodb.com/atlas) free cluster | 512 MB. Uploaded files are stored here too (GridFS), because free hosts wipe their disks. |
| Backend | [Render](https://render.com) free web service | One-click setup from [`render.yaml`](render.yaml). Sleeps after 15 minutes idle. |
| Frontend | [Vercel](https://vercel.com) Hobby | Set the root directory to `frontend` and `NEXT_PUBLIC_API_BASE_URL` to the backend URL. |
| AI | [Gemini API](https://aistudio.google.com) free tier | Retries and backup models soften the rate limits. |

1. **Atlas:** create a free cluster, a database user, and allow access from anywhere (`0.0.0.0/0`); copy the
   `mongodb+srv://...` connection string.
2. **Render:** New → Blueprint → this repository. Fill in `GOOGLE_API_KEY`, `MONGO_URL`, `PUBLIC_API_BASE_URL` (the
   Render URL) and `FRONTEND_ORIGINS` (the Vercel URL).
3. **Vercel:** import the repository, set the root directory to `frontend`, add `NEXT_PUBLIC_API_BASE_URL` (the Render
   URL), and deploy.
4. **Google sign-in (optional):** in Google Cloud Console create an OAuth client ID (type "Web application") with the
   Vercel URL as an authorised JavaScript origin, and set it as `GOOGLE_CLIENT_ID` on Render. The button appears by
   itself once it is set.

---

## 🧪 Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest -q
```

**173 tests** run on every push with GitHub Actions, with no API key or database needed, and the frontend is
type-checked and built in CI too. The tests cover file storage that survives a wiped disk, file-type detection
for every format (with missing and wrong extensions), Google Docs and link import, background processing, OCR batching
and caching, model retries and backup models, chunking, BM25 and hybrid ranking, PDF-to-citation retrieval, schema
validation and repair, grade calculation, the code sandbox (timeouts, blocked imports, crashing code) and the eval
pipeline.

<details>
<summary><b>Project structure</b></summary>

```
backend/
  main.py              FastAPI app and startup
  app/api/             Routes: study, chatbot, courses, quizzes, assignments, evaluator, planner, ...
  app/agents/          Tutor, study tools, quiz, code and theory graders, planner, analysis
  app/rag/             Chunking, BM25, embeddings, hybrid retriever, chunk storage
  app/utils/           File type detection, text extraction, OCR, link import
  app/schemas/         Pydantic schemas for every structured AI output
  app/llm_client.py    Gemini client with retries and backup models
  app/storage.py       Uploaded files on disk, with a copy in MongoDB (GridFS)
  evals/               Quiz and retrieval evaluations
  scripts/             One-off database maintenance helpers
  tests/               173 tests
frontend/
  src/app/             Next.js pages: dashboard, study, courses (tutor, quizzes, assignments, ...)
  src/components/      Layout and shared components
docs/                  Banner and screenshots
render.yaml            One-click backend deployment on Render
```
</details>

---

## ⚠️ Known limitations

- **Free-tier limits.** Gemini's free tier is rate-limited; retries and backup models help, but heavy use (large scans,
  many quizzes) can still hit the daily quota. On free hosting the backend sleeps when idle (about a minute to wake up)
  and uploads are capped at 15 MB to fit the free database.
- **Search scale.** A course's chunks are ranked in memory, which is fast for classroom-sized material (thousands of
  chunks). Much larger libraries would move to a vector index such as MongoDB Atlas Vector Search.
- **Authentication is basic.** Users are identified by ID in requests; there are no tokens or sessions yet.
- **The sandbox is not a full security boundary.** It restricts builtins and resources; production use should run
  untrusted code in containers.
- **Page numbers for non-paged files.** Word, web and text files have no pages, so their citations and summaries point
  to the document rather than a page.

## 🗺️ Roadmap

- [x] Hybrid RAG tutor with page citations
- [x] Study space: chat, summary, flashcards and quiz for any document
- [x] OCR for scans and photos; any file type; Google Docs and link import
- [x] Structured outputs with validation and repair; sandboxed grading
- [x] Retries, backup models and background processing
- [ ] Audio and video: lecture recordings and YouTube links
- [ ] Spaced-repetition scheduling for flashcards
- [ ] Token-based authentication
- [x] Free deployment (Vercel, Render, MongoDB Atlas)

---

<p align="center">
  Built by <a href="https://github.com/sudh1404">Sudharshana Suryanarayanan</a> ·
  <a href="https://www.linkedin.com/in/sudharshana-suryanarayanan-381878289/">LinkedIn</a>
</p>
