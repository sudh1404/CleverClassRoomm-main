import json

from pydantic import ValidationError

from app.agents.sandbox import run_test_cases
from app.llm_client import generate
from app.llm_config import get_api_key
from app.schemas.llm_outputs import CodeGradeOut, code_score, parse_json_reply


async def grade_code_submission(description: str, code: str, test_cases: list) -> dict:
    # 1. Run the real test cases first, in an isolated sandbox process.
    test_results = await run_test_cases(code, test_cases)
    results_str = ""
    if test_results and "error" not in test_results:
        results_str = f"PRE-EVALUATION RESULTS: Code passed {test_results['passed']}/{test_results['total']} test cases."
    elif test_results:
        results_str = f"PRE-EVALUATION RESULTS: Test run failed ({test_results['error']})."
    pass_rate = test_results.get("pass_rate") if test_results else None

    if not get_api_key():
        if pass_rate is not None:
            return {"score": round(pass_rate * 100, 1), "feedback": f"AI not configured. {results_str}", "tests": test_results}
        return {"score": 50, "feedback": "AI Not Configured. Defaulting to 50."}

    prompt = f"""
You are an expert AI software engineering instructor grading a student's coding assignment.
You must use a WEIGHTED SCORING MODEL to ensure fairness.

Assignment Task: {description}
Student's Code:
---
{code}
---
Test Cases/Requirements: {json.dumps(test_cases)}
{results_str}

Your task is to evaluate the code based on these FOUR categories:

1. Approach (40%): Correctness of logic, algorithm choice, and problem-solving strategy.
2. Readability (20%): Code style, variable naming, and helpful comments.
3. Structure (20%): Modularity, use of functions/classes, and organization.
4. Effort (20%): The visible attempt, complexity of code written, and completeness.

SCORING RULE: 
- If the code solves the problem partially but is well-structured and shows high effort, the student should still receive a good grade (e.g. 60-70+) even if it doesn't pass all tests. 
- Never give a 0 if there is any relevant code. 
- Reward "Effort" points for any substantial logic written.

Return ONLY a valid JSON object (the final weighted score is computed by the system):
{{
  "breakdown": {{
    "approach": <0-100>,
    "readability": <0-100>,
    "structure": <0-100>,
    "effort": <0-100>
  }},
  "feedback": "Detailed explanation mentioning why they got their scores in each category...",
  "concepts_identified": ["concept1", "concept2"],
  "complexity": "e.g. O(N)"
}}
"""

    try:
        reply = await generate(prompt, json_mode=True, temperature=0.2)
        graded = CodeGradeOut.model_validate(parse_json_reply(reply))

        # 2. The final grade is computed in code from the rubric and the real test pass rate.
        score = code_score(graded.breakdown, pass_rate)
        b = graded.breakdown
        feedback = (
            f"{graded.feedback}\n\n--- Evaluation Breakdown ---\n"
            f"• Approach: {b.approach:.0f}/100\n• Readability: {b.readability:.0f}/100\n"
            f"• Structure: {b.structure:.0f}/100\n• Effort: {b.effort:.0f}/100"
        )
        if test_results and "error" not in test_results:
            feedback += f"\n• Test cases passed: {test_results['passed']}/{test_results['total']}"

        print(f"SUCCESS: Code Grader score {score}")
        return {
            "score": score,
            "breakdown": b.model_dump(),
            "feedback": feedback,
            "concepts_identified": graded.concepts_identified,
            "complexity": graded.complexity,
            "tests": test_results,
        }

    except (ValidationError, json.JSONDecodeError) as e:
        print(f"Code Grader returned invalid structured output: {e}")
    except Exception as e:
        print(f"Code Grader call failed: {e}")

    if pass_rate is not None:
        return {
            "score": round(pass_rate * 100, 1),
            "feedback": f"AI grading was unavailable, so the grade is based on test cases only. {results_str}",
            "concepts_identified": [],
            "tests": test_results,
        }
    return {
        "score": 60.0,
        "feedback": "AI grading failed due to connectivity issues. Generic effort score applied.",
        "concepts_identified": [],
    }
