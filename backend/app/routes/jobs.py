from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.models import User, ProcessingJob, Video
from app.routes.auth import get_current_user
import json

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

@router.get("/{job_id}")
async def get_job_status(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(ProcessingJob).where(ProcessingJob.id == job_id, ProcessingJob.user_id == current_user.id))
    job = result.scalars().first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    response = {
        "job_id": job.id,
        "status": job.status,
        "job_type": job.job_type,
        "video_id": job.video_id,
        "error_message": job.error_message
    }
    
    # If completed, fetch the generated video data to return to the frontend
    if job.status == "completed" and job.video_id:
        video_res = await db.execute(
            select(Video)
            .options(
                selectinload(Video.summary),
                selectinload(Video.quizzes),
                selectinload(Video.downloads)
            )
            .where(Video.id == job.video_id)
        )
        video = video_res.scalars().first()
        if video:
            # Format the output identically to the old synchronous /api/video/process endpoint
            sum_data = video.summary
            quiz_data = video.quizzes[0] if video.quizzes else None
            
            # Zip answers back to questions for the frontend to check answers
            questions_list = json.loads(quiz_data.questions) if quiz_data else []
            answers_list = json.loads(quiz_data.answers) if quiz_data and quiz_data.answers else []
            for idx, q in enumerate(questions_list):
                if idx < len(answers_list):
                    q["answer"] = answers_list[idx]

            response["result"] = {
                "video_id": video.id,
                "youtube_url": video.youtube_url,
                "title": video.title,
                "is_pinned": bool(video.is_pinned),
                "transcript": video.transcript,
                "summary": {
                    "bullet_points": json.loads(sum_data.bullet_summary) if sum_data else [],
                    "tldr": sum_data.short_summary if sum_data else "",
                    "key_points": json.loads(sum_data.key_points) if sum_data else []
                },
                "notes": {"sections": json.loads(sum_data.notes)} if sum_data else {"sections": []},
                "quiz": questions_list,
                "downloads": [
                    {"file_type": d.file_type, "download_id": d.id}
                    for d in video.downloads
                ]
            }

    return response
