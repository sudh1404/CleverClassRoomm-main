import os
import time
import json
from typing import List, Dict, Any

from langchain_core.prompts import PromptTemplate

from app.llm_client import friendly_error, generate
from app.llm_config import clean_secret, get_api_key
from app.llm_config import GEMINI_MODEL

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
GOOGLE_API_KEYS = os.getenv("GOOGLE_API_KEYS", "")
_KEY_COOLDOWN_UNTIL: dict[str, float] = {}

chat_prompt = PromptTemplate.from_template(
    """
You are an exceptionally patient, supportive, and world-class academic tutor. Your primary goal is to nurture the student's understanding by providing clear and educational explanations.

Class Context (Topics & Materials):
{class_context}

Student Mastery Snapshot:
{student_snapshot}

Retrieved Excerpts (from course materials and any file the student uploaded):
{retrieved_context}

Conversation History:
{history}

Current Query:
{question}

Instructions:
1. **Adaptive Detail**: Tailor your response length and depth to the user's query. 
   - If they ask a simple question (e.g., "What is ML?"), provide a solid, well-rounded answer that is clear but not overwhelmingly deep.
   - If they ask for a "brief" or "short" explanation, be concise.
   - If they ask for a "detailed" explanation, or if they ask you to explain a complex mechanism, go deep with step-by-step breakdowns and examples.
2. **Patience & Tone**: Imagine you are sitting next to the student, patiently walking them through the concept. Use a warm, encouraging tone.
3. **Diagrams**: Use Markdown `mermaid` diagrams (e.g., flowchart LR, sequenceDiagram) *only when helpful* to explain relationships, flows, or architectures. Do not force a diagram if the question is simple.
4. **Grounding & Citations**: Base your answer on the Retrieved Excerpts whenever they are relevant, and cite them inline as [1], [2] etc. matching the excerpt numbers. Never invent a citation number. If the excerpts do not cover the question, say so briefly and answer from general knowledge without citations. When the student attached a file, its passages are in the excerpts: never ask them to describe or paste its contents. For broad requests like "help me study this", outline the main topics from the excerpts and offer to go deeper into each.
5. **Formatting**: Use Markdown formatting (headers, bold text, bullet points) naturally to make the response visually organized and easy to read. Do not use a rigid, robotic output structure; let the structure flow naturally based on the question.
"""
)


def _candidate_keys() -> List[str]:
    keys: List[str] = []
    
    # Dedicated chatbot API key (separate quota from quiz generation)
    chat_key = clean_secret(os.getenv("CHATBOT_API_KEY", ""), "CHATBOT_API_KEY")
    if chat_key:
        keys.append(chat_key)
        
    # Fallback to general API key
    main_key = get_api_key()
    if main_key:
        keys.append(main_key)
        
    # Support multiple rotation keys if provided
    if GOOGLE_API_KEYS:
        parts = [clean_secret(k) for k in GOOGLE_API_KEYS.split(",") if clean_secret(k)]
        keys.extend(parts)
        
    return list(dict.fromkeys(keys))


def _available_keys() -> List[str]:
    now = time.time()
    return [k for k in _candidate_keys() if _KEY_COOLDOWN_UNTIL.get(k, 0) < now]


def _cooldown_key(key: str, seconds: int) -> None:
    pass


def _safe_json_parse(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return {}


def _select_relevant_class_points(question: str, class_context: str) -> list[str]:
    ctx = _safe_json_parse(class_context)
    topics = ctx.get("topics", []) if isinstance(ctx.get("topics", []), list) else []
    q = question.lower()

    ranked: list[tuple[int, str]] = []
    for topic in topics:
        title = str(topic.get("title", "")).strip()
        desc = str(topic.get("description", "")).strip()
        materials = topic.get("materials", []) if isinstance(topic.get("materials", []), list) else []
        score = 0

        if title and title.lower() in q:
            score += 4
        for token in title.lower().split():
            if len(token) > 2 and token in q:
                score += 1

        material_titles = [str(m.get("title", "")).strip() for m in materials[:3]]
        if any(mt and mt.lower() in q for mt in material_titles):
            score += 2

        if title:
            summary = f"Topic: {title}"
            if desc:
                summary += f" - {desc[:140]}"
            if material_titles:
                summary += f" | Materials: {', '.join(material_titles)}"
            ranked.append((score, summary))

    ranked.sort(key=lambda x: x[0], reverse=True)
    selected = [item[1] for item in ranked[:3] if item[0] > 0]
    if not selected:
        selected = [item[1] for item in ranked[:2]]
    return selected


def _fallback_answer(question: str, student_snapshot: str, class_context: str) -> str:
    return (
        "I couldn't reach the AI model just now, so I can't write a full answer. "
        "Please try again in a minute. If this keeps happening, check that the backend is running "
        "with a valid `GOOGLE_API_KEY` and `GEMINI_MODEL` in `backend/.env` (restart it after editing `.env`)."
    )


async def generate_personalized_student_answer(
    question: str,
    student_snapshot: str,
    class_context: str,
    history: str,
    retrieved_context: str = "",
) -> Dict[str, Any]:
    keys = _available_keys()
    if not keys:
        return {
            "answer": _fallback_answer(question, student_snapshot, class_context),
            "mode": "fallback",
        }

    # Format the prompt text using the template
    prompt_text = chat_prompt.format(
        question=question,
        student_snapshot=student_snapshot,
        class_context=class_context,
        retrieved_context=retrieved_context or "No relevant course material was found.",
        history=history,
    )

    last_error_msg = ""
    for key in keys:
        try:
            answer = await generate(prompt_text, api_key=key, temperature=0.7, max_output_tokens=8192)
            return {"answer": answer, "mode": "model"}
        except Exception as e:
            last_error_msg = friendly_error(e)
            print(f"[Tutor] Model call failed (model={GEMINI_MODEL}, key {key[:5]}...): {e}")
            continue

    if last_error_msg:
        return {"answer": last_error_msg, "mode": "fallback"}
        
    return {
        "answer": _fallback_answer(question, student_snapshot, class_context),
        "mode": "fallback",
    }
