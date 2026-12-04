import json

from pydantic import ValidationError

from app.llm_client import generate
from app.llm_config import get_api_key
from app.schemas.llm_outputs import TheoryGradeOut, parse_json_reply, theory_score


async def grade_theory_submission(description: str, text: str) -> dict:
    if not get_api_key():
        return {"score": 50, "feedback": "AI Not Configured."}

    prompt = f"""
You are an expert AI teaching assistant grading a student's theory assignment.
You must use a WEIGHTED SCORING MODEL to evaluate the submission.

Assignment Prompt: {description}
Student's Essay/Response:
---
{text}
---

Your task is to evaluate the response based on these THREE categories:

1. Factual Accuracy (40%): How correct and detailed the information provided is.
2. Concept Coverage (30%): Did the student mention all key points requested in the prompt?
3. Writing Quality (30%): Clarity, professionalism, and depth of explanation.

SCORING RULE:
- Reward effort. If a student wrote a long, thoughtful response that has minor inaccuracies, focus on "Coverage" and "Quality" points.
- Never give a 0 if there is any relevant text.

Return ONLY a valid JSON object in this format (the final weighted score is computed by the system):
{{
  "breakdown": {{
    "accuracy": <0-100>,
    "coverage": <0-100>,
    "quality": <0-100>
  }},
  "feedback": "Detailed feedback explaining the score in each category...",
  "concepts_identified": ["topic1", "topic2"]
}}
"""

    try:
        reply = await generate(prompt, json_mode=True, temperature=0.2)
        graded = TheoryGradeOut.model_validate(parse_json_reply(reply))
        score = theory_score(graded.breakdown)
        b = graded.breakdown
        feedback = (
            f"{graded.feedback}\n\n--- Evaluation Breakdown ---\n"
            f"• Accuracy: {b.accuracy:.0f}/100\n• Coverage: {b.coverage:.0f}/100\n• Writing Quality: {b.quality:.0f}/100"
        )
        print(f"SUCCESS: Theory Grader score {score}")
        return {
            "score": score,
            "breakdown": b.model_dump(),
            "feedback": feedback,
            "concepts_identified": graded.concepts_identified,
        }
    except (ValidationError, json.JSONDecodeError) as e:
        print(f"Theory Grader returned invalid structured output: {e}")
    except Exception as e:
        print(f"Theory Grader call failed: {e}")

    return {
        "score": 75.0,
        "feedback": "Error connecting to AI grader. Generic effort score assigned.",
        "concepts_identified": [],
    }
