import os
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from beanie import PydanticObjectId
from app.models.assignment import Assignment, Submission, SubmissionStatus
from app.models.course import Course
from app.agents.evaluator_agent import evaluate_submission
from app.models.user import User
from app.utils.file_utils import extract_text_from_file
from app.storage import ensure_local
from pathlib import Path
from app.api.access import current_user, link_id, require_course_teacher

BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

router = APIRouter()


async def _teacher_assignment(assignment_id: PydanticObjectId, user: User) -> Assignment:
    """The assignment, if the signed-in user teaches its class."""
    assignment = await Assignment.get(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    await require_course_teacher(link_id(assignment.course), user)
    return assignment

async def _get_submission_file_text(submission: Submission) -> str:
    if not submission.submission_file_url:
        return ""
    
    # Extract filename from URL (e.g., http://...:8001/uploads/uuid.pdf -> uuid.pdf)
    filename = submission.submission_file_url.split("/")[-1]
    local = await ensure_local(filename)  # restored from MongoDB if the disk was wiped
    if local is not None:
        return extract_text_from_file(str(local))
    return ""

@router.post("/{assignment_id}/{submission_id}/evaluate")
async def evaluate_single_submission(assignment_id: PydanticObjectId, submission_id: PydanticObjectId, user: User = Depends(current_user)):
    assignment = await _teacher_assignment(assignment_id, user)
        
    submission = await Submission.get(submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    file_text = await _get_submission_file_text(submission)
    result = await evaluate_submission(assignment, submission, file_text=file_text)
    
    submission.score = result.get("score", 0)
    submission.feedback = result.get("feedback", "No feedback provided.")
    submission.status = SubmissionStatus.EVALUATED
    await submission.save()
    
    return {"message": "Submission evaluated", "score": submission.score, "feedback": submission.feedback}

@router.post("/{assignment_id}/evaluate-all")
async def evaluate_all_submissions(assignment_id: PydanticObjectId, user: User = Depends(current_user)):
    assignment = await _teacher_assignment(assignment_id, user)
        
    # v2.1: We removed the PENDING filter so teachers can re-grade everyone if needed
    submissions = await Submission.find(
        Submission.assignment.id == assignment_id
    ).to_list()
    
    count = 0
    for sub in submissions:
        file_text = await _get_submission_file_text(sub)
        result = await evaluate_submission(assignment, sub, file_text=file_text)
        sub.score = result.get("score", 0)
        sub.feedback = result.get("feedback", "No feedback provided.")
        sub.status = SubmissionStatus.EVALUATED
        await sub.save()
        count += 1
        
    return {"message": f"Evaluated {count} submissions"}

@router.post("/{assignment_id}/{submission_id}/send")
async def send_single_result(assignment_id: PydanticObjectId, submission_id: PydanticObjectId, user: User = Depends(current_user)):
    await _teacher_assignment(assignment_id, user)
    submission = await Submission.get(submission_id)
    if not submission or submission.assignment.id != assignment_id:
        raise HTTPException(status_code=404, detail="Submission not found")
        
    if submission.status != SubmissionStatus.EVALUATED:
        raise HTTPException(status_code=400, detail="Submission must be evaluated before sending.")
        
    submission.status = SubmissionStatus.SENT
    await submission.save()
    
    return {"message": "Result sent to student"}

@router.post("/{assignment_id}/send-all")
async def send_all_results(assignment_id: PydanticObjectId, user: User = Depends(current_user)):
    await _teacher_assignment(assignment_id, user)
    # Update all EVALUATED submissions to SENT
    await Submission.find(
        Submission.assignment.id == assignment_id,
        Submission.status == SubmissionStatus.EVALUATED
    ).set({Submission.status: SubmissionStatus.SENT})
    
    return {"message": "All evaluated results sent to students"}

@router.get("/dashboard/course/{course_id}")
async def get_course_leaderboard(course_id: PydanticObjectId, user: User = Depends(current_user)):
    course = await require_course_teacher(course_id, user)
        
    assignments = await Assignment.find(Assignment.course.id == course_id).to_list()
    assignment_ids = [a.id for a in assignments]
    assignment_titles = {str(a.id): a.title for a in assignments}
    
    # Get all submissions for these assignments
    all_submissions = await Submission.find(
        fetch_links=True
    ).to_list()
    
    # Filter manually for assignment matches to ensure Link compatibility
    course_submissions = [
        s for s in all_submissions 
        if s.assignment and (
            (hasattr(s.assignment, "id") and s.assignment.id in assignment_ids) or 
            (s.assignment in assignment_ids)
        )
    ]
    
    # Group by student
    student_stats = {} # student_id -> { name, assignments: { ass_id: score }, total }
    
    for sub in course_submissions:
        if not sub.student:
            continue
        sid = str(sub.student.id)
        if sid not in student_stats:
            name = getattr(sub.student, "name", "Student")
            if not name or name == "Unknown student":
                 # Fallback to email or ID if name is missing
                 name = getattr(sub.student, "email", f"Student {sid[:5]}")
            
            student_stats[sid] = {
                "name": name,
                "assignments": {},
                "total": 0
            }
        
        score = sub.score or 0
        aid = str(sub.assignment.id)
        student_stats[sid]["assignments"][aid] = score
        student_stats[sid]["total"] += score
        
    # Convert to list and sort by total descending
    leaderboard = list(student_stats.values())
    leaderboard.sort(key=lambda x: x["total"], reverse=True)
    
    return {
        "assignments": [{"id": aid, "title": title} for aid, title in assignment_titles.items()],
        "leaderboard": leaderboard
    }
