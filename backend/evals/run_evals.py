"""Evaluate the AI features with real Gemini calls and write the results to evals/results/.

Usage (from backend/, with GOOGLE_API_KEY in .env):
    python -m evals.run_evals quiz
    python -m evals.run_evals retrieval --pdf path/to/notes1.pdf path/to/notes2.pdf

quiz       Generates quizzes for 10 topics and measures how often Gemini's JSON passes schema
           validation on the first try, after one repair retry, or falls back.
retrieval  Builds a test set from your PDFs: for sampled chunks, Gemini writes a question that
           the chunk answers (paraphrased, not copied). It then measures whether BM25, vector
           search and hybrid search find that chunk: Hit@1, Hit@5 and MRR.
"""
import argparse
import asyncio
import json
import random
import statistics
import sys
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
load_dotenv(BACKEND / ".env")

from app.agents.quiz_agent import generate_quiz_with_meta  # noqa: E402
from app.llm_client import generate  # noqa: E402
from app.llm_config import EMBEDDING_MODEL, GEMINI_MODEL, get_api_key  # noqa: E402
from app.rag.chunking import chunk_pages  # noqa: E402
from app.rag.embeddings import GeminiEmbedder  # noqa: E402
from app.rag.retriever import Candidate, hybrid_search  # noqa: E402
from app.schemas.llm_outputs import parse_json_reply  # noqa: E402
from app.utils.file_utils import extract_pages  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"

QUIZ_TOPICS = [
    "Binary search trees", "Dynamic programming", "TCP vs UDP", "Database normalization",
    "Gradient descent", "Process scheduling in operating systems", "Hash tables",
    "Overfitting and regularization", "SQL joins", "Graph traversal (BFS and DFS)",
]


async def eval_quiz(num_questions: int, delay: float) -> None:
    rows = []
    print(f"Generating {len(QUIZ_TOPICS)} quizzes with {GEMINI_MODEL} (about 10-30s each)...", flush=True)
    for n_done, topic in enumerate(QUIZ_TOPICS, start=1):
        print(f"  [{n_done}/{len(QUIZ_TOPICS)}] {topic} ...", end=" ", flush=True)
        _, meta = await generate_quiz_with_meta(topic, num_questions, "medium")
        rows.append({"topic": topic, **meta})
        print(f"{meta['source']} ({meta.get('latency_s', 0):.1f}s)", flush=True)
        if meta["issues"]:
            print(f"      issue: {meta['issues'][-1][:200]}", flush=True)
        await asyncio.sleep(delay)

    n = len(rows)
    first = sum(r["source"] == "model" for r in rows)
    repaired = sum(r["source"] == "repair" for r in rows)
    fallback = n - first - repaired
    latencies = [r["latency_s"] for r in rows if "latency_s" in r]
    lines = [
        f"# Quiz generation eval ({date.today()})",
        "",
        f"Model: `{GEMINI_MODEL}` · {n} topics × {num_questions} questions · JSON mode + Pydantic validation",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| Valid on first try | {first}/{n} ({first / n:.0%}) |",
        f"| Valid after one repair retry | {first + repaired}/{n} ({(first + repaired) / n:.0%}) |",
        f"| Fell back to built-in questions | {fallback}/{n} |",
        f"| Median latency | {statistics.median(latencies):.1f}s |" if latencies else "",
        "",
        "| Topic | Result | Latency |",
        "|---|---|---:|",
        *[f"| {r['topic']} | {r['source']} | {r.get('latency_s', 0):.1f}s |" for r in rows],
    ]
    _write("quiz_latest.md", lines)


QUESTION_PROMPT = """You are building a test set for a study-notes search engine.
Read the passage and write ONE question a student might ask that this passage answers.
Paraphrase: do not copy distinctive phrases from the passage. Return JSON: {{"question": "..."}}

Passage:
{passage}
"""


async def eval_retrieval(pdfs: list[str], samples: int, delay: float, seed: int) -> None:
    candidates: list[Candidate] = []
    for pdf in pdfs:
        for c in chunk_pages(extract_pages(pdf)):
            candidates.append(Candidate(text=c.text, metadata={"title": Path(pdf).name, "page": c.page}))
    if len(candidates) < 10:
        sys.exit("Need at least 10 chunks; add more or longer PDFs.")
    print(f"  {len(candidates)} chunks from {len(pdfs)} file(s)")

    embedder = GeminiEmbedder(get_api_key())
    vectors = await embedder.embed_documents([c.text for c in candidates])
    for c, v in zip(candidates, vectors):
        c.embedding = v

    # Cache generated questions so re-runs are cheap and comparable.
    cache_path = RESULTS / "retrieval_questions.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    rng = random.Random(seed)
    pool = [i for i, c in enumerate(candidates) if len(c.text.split()) >= 60]
    picked = rng.sample(pool, min(samples, len(pool)))

    tests = []
    for i in picked:
        key = candidates[i].text[:200]
        if key not in cache:
            reply = await generate(QUESTION_PROMPT.format(passage=candidates[i].text), json_mode=True, temperature=0.3)
            cache[key] = parse_json_reply(reply)["question"]
            cache_path.write_text(json.dumps(cache, indent=2))
            await asyncio.sleep(delay)
        tests.append((cache[key], i))
    print(f"  {len(tests)} test questions")

    metrics = {}
    for mode in ("bm25", "vector", "hybrid"):
        hit1 = hit5 = rr = 0.0
        for question, target in tests:
            qvec = await embedder.embed_query(question) if mode != "bm25" else None
            hits = hybrid_search(question, candidates, query_vec=qvec, k=10, mode=mode)
            ranked = [candidates.index(h.candidate) for h in hits]
            if target in ranked:
                rank = ranked.index(target) + 1
                hit1 += rank == 1
                hit5 += rank <= 5
                rr += 1 / rank
        n = len(tests)
        metrics[mode] = (hit1 / n, hit5 / n, rr / n)
        print(f"  {mode:7s} Hit@1 {hit1 / n:.0%}  Hit@5 {hit5 / n:.0%}  MRR {rr / n:.2f}")

    lines = [
        f"# Retrieval eval ({date.today()})",
        "",
        f"Corpus: {len(candidates)} chunks from {len(pdfs)} PDF(s) · {len(tests)} generated questions · "
        f"embeddings: `{EMBEDDING_MODEL}`",
        "",
        "| Method | Hit@1 | Hit@5 | MRR |",
        "|---|---:|---:|---:|",
        *[f"| {m} | {h1:.0%} | {h5:.0%} | {mrr:.2f} |" for m, (h1, h5, mrr) in metrics.items()],
    ]
    _write("retrieval_latest.md", lines)


def _write(name: str, lines: list[str]) -> None:
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / name
    path.write_text("\n".join(l for l in lines if l is not None) + "\n", encoding="utf-8")
    print(f"\nSaved {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    q = sub.add_parser("quiz")
    q.add_argument("--questions", type=int, default=5)
    q.add_argument("--delay", type=float, default=4.0, help="seconds between calls (free-tier rate limits)")
    r = sub.add_parser("retrieval")
    r.add_argument("--pdf", nargs="+", required=True)
    r.add_argument("--samples", type=int, default=40)
    r.add_argument("--delay", type=float, default=4.0)
    r.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    if not get_api_key():
        sys.exit("Set GOOGLE_API_KEY in backend/.env first.")
    started = time.perf_counter()
    if args.mode == "quiz":
        asyncio.run(eval_quiz(args.questions, args.delay))
    else:
        asyncio.run(eval_retrieval(args.pdf, args.samples, args.delay, args.seed))
    print(f"Done in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
