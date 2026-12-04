from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from app.models.quiz import Quiz, Question, QuizResult
from beanie import PydanticObjectId
from app.agents.quiz_agent import generate_quiz_questions
from app.rag.store import format_context, search
from app.agents.analytics import update_knowledge_profile
from app.api.access import (
    course_role,
    course_teacher_id,
    current_user,
    get_course_or_404,
    link_id,
    require_course_teacher,
)
from app.models.enrollment import Enrollment
from app.models.user import User

router = APIRouter()


class QuestionCreate(BaseModel):
    text: str
    options: List[str]
    correct_option_index: int
    explanation: Optional[str] = None
    topic_ids: List[str] = []


class QuizCreate(BaseModel):
    title: str
    course_id: PydanticObjectId
    questions: List[QuestionCreate]


class QuizSubmit(BaseModel):
    student_id: Optional[PydanticObjectId] = None  # ignored: the signed-in student submits
    answers: List[int]  # Indices of selected options


class AIQuizGenerate(BaseModel):
    course_id: PydanticObjectId
    topic: str
    title: Optional[str] = None
    num_questions: int = 5
    difficulty: str = "medium"
    user_id: Optional[str] = None


def _is_class_quiz(quiz: Quiz, teacher_id: str) -> bool:
    """Set by the class teacher (or an old quiz with no creator), so every student sees it."""
    return quiz.creator_id is None or quiz.creator_id == teacher_id


def _quiz_out(quiz: Quiz, *, with_answers: bool, teacher_id: str = "") -> dict:
    questions = []
    for q in quiz.questions:
        item = {"text": q.text, "options": q.options}
        if with_answers:
            item["correct_option_index"] = q.correct_option_index
            item["explanation"] = q.explanation
        questions.append(item)
    return {
        "_id": str(quiz.id),
        "title": quiz.title,
        "creator_id": quiz.creator_id,
        "official": _is_class_quiz(quiz, teacher_id),
        "created_at": quiz.created_at.isoformat() if quiz.created_at else None,
        "questions": questions,
    }


# ─── Create a quiz by hand (teacher only) ───────────────────────────────────
@router.post("/")
async def create_quiz(quiz_data: QuizCreate, user: User = Depends(current_user)):
    await require_course_teacher(quiz_data.course_id, user)
    if not quiz_data.title.strip():
        raise HTTPException(status_code=400, detail="Give the quiz a title.")
    if not quiz_data.questions:
        raise HTTPException(status_code=400, detail="Add at least one question.")
    questions = []
    for n, q in enumerate(quiz_data.questions, start=1):
        options = [o.strip() for o in q.options if o and o.strip()]
        if not q.text.strip() or len(options) < 2:
            raise HTTPException(status_code=400, detail=f"Question {n} needs text and at least two options.")
        if not 0 <= q.correct_option_index < len(options):
            raise HTTPException(status_code=400, detail=f"Pick the correct answer for question {n}.")
        questions.append(
            Question(
                text=q.text.strip(),
                options=options,
                correct_option_index=q.correct_option_index,
                explanation=(q.explanation or "").strip() or None,
                topic_ids=q.topic_ids or [quiz_data.title.strip().lower()],
            )
        )
    quiz = Quiz(
        title=quiz_data.title.strip(),
        course=quiz_data.course_id,
        questions=questions,
        creator_id=str(user.id),
    )
    await quiz.insert()
    return _quiz_out(quiz, with_answers=True, teacher_id=str(user.id))


# ─── AI-Generate a quiz ──────────────────────────────────────────────────────
@router.post("/ai-generate")
async def ai_generate_quiz(payload: AIQuizGenerate, user: User = Depends(current_user)):
    """
    Calls the Quiz Agent (Gemini or mock) to generate MCQ questions
    for the provided topic and saves the resulting Quiz to MongoDB. Teacher only:
    students practise with their own quizzes in the Study space.
    """
    await require_course_teacher(payload.course_id, user)
    # Ground the quiz in the course's own uploaded materials when they cover the topic.
    hits = await search(payload.topic, course_id=str(payload.course_id), k=6)
    context = format_context(hits, max_chars_per_chunk=900) if hits else ""

    raw_questions = await generate_quiz_questions(
        payload.topic,
        num_questions=payload.num_questions,
        difficulty=payload.difficulty,
        context=context,
    )

    questions = [
        Question(
            text=q["text"],
            options=q["options"],
            correct_option_index=q["correct_option_index"],
            explanation=q.get("explanation"),
            topic_ids=[payload.topic.strip().lower()],
        )
        for q in raw_questions
    ]

    title = payload.title or f"AI Quiz: {payload.topic}"
    quiz = Quiz(
        title=title,
        course=payload.course_id,
        questions=questions,
        creator_id=str(user.id),
    )
    await quiz.insert()

    return {
        "message": "AI quiz generated successfully",
        "quiz_id": str(quiz.id),
        "title": quiz.title,
        "question_count": len(questions),
        "grounded_in_materials": bool(hits),
    }


# ─── List quizzes for a course (filtered by privacy) ────────────────────────
@router.get("/course/{course_id}")
async def list_quizzes_for_course(
    course_id: PydanticObjectId,
    user: User = Depends(current_user),
):
    """Quizzes set by the class teacher, plus any old practice quiz this user made.
    Students don't get the answers until they submit."""
    course = await get_course_or_404(course_id)
    role = await course_role(course, user)
    if role == "none":
        raise HTTPException(status_code=403, detail="You are not a member of this class.")
    teacher_id = course_teacher_id(course)
    all_quizzes = await Quiz.find(Quiz.course.id == course_id).sort(-Quiz.created_at).to_list()
    visible = [q for q in all_quizzes if _is_class_quiz(q, teacher_id) or q.creator_id == str(user.id)]
    return [_quiz_out(q, with_answers=(role == "teacher"), teacher_id=teacher_id) for q in visible]


# ─── Get a single quiz (for quiz-taking) ────────────────────────────────────
@router.get("/{quiz_id}")
async def get_quiz(quiz_id: PydanticObjectId, user: User = Depends(current_user)):
    quiz = await Quiz.get(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    course = await get_course_or_404(link_id(quiz.course))
    role = await course_role(course, user)
    if role == "none":
        raise HTTPException(status_code=403, detail="You are not a member of this class.")
    return _quiz_out(quiz, with_answers=(role == "teacher"), teacher_id=course_teacher_id(course))


# ─── Scores for one quiz (teacher only) ─────────────────────────────────────
@router.get("/{quiz_id}/results")
async def quiz_results(quiz_id: PydanticObjectId, user: User = Depends(current_user)):
    quiz = await Quiz.get(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    course = await require_course_teacher(link_id(quiz.course), user)
    results = await QuizResult.find(QuizResult.quiz_id == quiz_id).to_list()
    by_student = {str(r.student_id): r for r in results}

    enrollments = await Enrollment.find(Enrollment.course_id == str(course.id)).to_list()
    student_ids = list(dict.fromkeys([str(e.student_id) for e in enrollments] + list(by_student)))
    rows = []
    for sid in student_ids:
        try:
            student = await User.get(PydanticObjectId(sid))
        except Exception:
            student = None
        r = by_student.get(sid)
        rows.append({
            "student_id": sid,
            "name": student.name if student else "Unknown student",
            "email": student.email if student else "",
            "submitted": r is not None,
            "score": r.score if r else None,
            "total": r.total if r else len(quiz.questions),
            "percentage": round(r.score / r.total * 100, 1) if r and r.total else None,
            "submitted_at": r.submitted_at.isoformat() if r and r.submitted_at else None,
        })
    rows.sort(key=lambda x: (not x["submitted"], -(x["percentage"] or 0), x["name"].lower()))
    taken = [x["percentage"] for x in rows if x["submitted"]]
    return {
        "quiz_id": str(quiz.id),
        "title": quiz.title,
        "submitted": len(taken),
        "students": len(rows),
        "average": round(sum(taken) / len(taken), 1) if taken else None,
        "results": rows,
    }


# ─── Submit a quiz (persists score) ─────────────────────────────────────────
@router.post("/{quiz_id}/submit")
async def submit_quiz(quiz_id: PydanticObjectId, submission: QuizSubmit, user: User = Depends(current_user)):
    quiz = await Quiz.get(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    course = await get_course_or_404(link_id(quiz.course))
    role = await course_role(course, user)
    if role == "teacher":
        raise HTTPException(status_code=400, detail="Teachers preview quizzes; only students submit them.")
    if role != "student" and quiz.creator_id != str(user.id):
        raise HTTPException(status_code=403, detail="You are not a member of this class.")
    submission.student_id = user.id

    # SINGLE SUBMISSION CHECK
    existing = await QuizResult.find_one(
        QuizResult.quiz_id == quiz_id,
        QuizResult.student_id == submission.student_id
    )
    if existing:
        raise HTTPException(status_code=400, detail="You have already submitted this quiz.")

    # Calculate score
    score = 0
    total = len(quiz.questions)
    for i, q in enumerate(quiz.questions):
        if i < len(submission.answers) and submission.answers[i] == q.correct_option_index:
            score += 1

    # Persist quiz result to DB
    result = QuizResult(
        quiz_id=quiz_id,
        student_id=submission.student_id,
        score=score,
        total=total,
        answers=submission.answers,
    )
    await result.insert()

    # Feed topic-level analytics from question performance.
    topic_stats: dict[str, dict[str, int]] = {}
    for i, q in enumerate(quiz.questions):
        selected = submission.answers[i] if i < len(submission.answers) else -1
        is_correct = selected == q.correct_option_index
        raw_topics = q.topic_ids if getattr(q, "topic_ids", None) else [quiz.title]

        for raw_topic in raw_topics:
            topic = (raw_topic or "general").strip().lower()
            if not topic:
                topic = "general"
            stat = topic_stats.get(topic, {"correct": 0, "total": 0})
            stat["total"] += 1
            if is_correct:
                stat["correct"] += 1
            topic_stats[topic] = stat

    for topic, stat in topic_stats.items():
        if stat["total"] <= 0:
            continue
        topic_score = (stat["correct"] / stat["total"]) * 100
        await update_knowledge_profile(
            submission.student_id,
            [topic],
            topic_score,
            source="quiz",
        )

    # Build answer review (correct answers for each question)
    review = [
        {
            "question": q.text,
            "your_answer": submission.answers[i] if i < len(submission.answers) else -1,
            "correct_answer": q.correct_option_index,
            "options": q.options,
            "explanation": q.explanation,
            "correct": (
                i < len(submission.answers)
                and submission.answers[i] == q.correct_option_index
            ),
        }
        for i, q in enumerate(quiz.questions)
    ]

    return {
        "message": "Quiz submitted",
        "result_id": str(result.id),
        "score": score,
        "total": total,
        "percentage": round(score / total * 100, 1) if total > 0 else 0,
        "review": review,
    }


# ─── Get quiz results for a student ─────────────────────────────────────────
@router.get("/student/{student_id}/results")
async def get_student_results(student_id: PydanticObjectId, user: User = Depends(current_user)):
    if str(student_id) != str(user.id):
        raise HTTPException(status_code=403, detail="You can only see your own results.")
    results = await QuizResult.find(QuizResult.student_id == student_id).to_list()
    return results


# ─── Review a completed quiz (get full answer breakdown) ────────────────────
@router.get("/{quiz_id}/review/{student_id}")
async def review_quiz(quiz_id: PydanticObjectId, student_id: PydanticObjectId, user: User = Depends(current_user)):
    quiz = await Quiz.get(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    if str(student_id) != str(user.id):
        await require_course_teacher(link_id(quiz.course), user)  # teachers can open any student's answers

    result = await QuizResult.find_one(
        QuizResult.quiz_id == quiz_id,
        QuizResult.student_id == student_id,
    )
    if not result:
        raise HTTPException(status_code=404, detail="No submission found for this quiz")

    review = [
        {
            "question": q.text,
            "your_answer": result.answers[i] if i < len(result.answers) else -1,
            "correct_answer": q.correct_option_index,
            "options": q.options,
            "explanation": q.explanation,
            "correct": (
                i < len(result.answers)
                and result.answers[i] == q.correct_option_index
            ),
        }
        for i, q in enumerate(quiz.questions)
    ]

    return {
        "quiz_id": str(quiz.id),
        "title": quiz.title,
        "score": result.score,
        "total": result.total,
        "percentage": round(result.score / result.total * 100, 1) if result.total > 0 else 0,
        "review": review,
    }


# ─── Delete a quiz (only creator can delete their practice quizzes) ────────
@router.delete("/{quiz_id}")
async def delete_quiz(quiz_id: PydanticObjectId, user: User = Depends(current_user)):
    quiz = await Quiz.get(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    # The class teacher can delete any quiz in the class; anyone can delete their own old practice quiz.
    course = await get_course_or_404(link_id(quiz.course))
    if course_teacher_id(course) != str(user.id) and quiz.creator_id != str(user.id):
        raise HTTPException(status_code=403, detail="Only the teacher of this class can delete this quiz.")

    # Also delete associated results
    await QuizResult.find(QuizResult.quiz_id == quiz_id).delete()
    await quiz.delete()

    return {"message": "Quiz deleted successfully"}



