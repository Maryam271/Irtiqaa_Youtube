from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
import json
import os
from typing import List

from app.database import get_db
from app.models import User, Video, Summary, Quiz, Download
from app.routes.auth import get_current_user
from app.gemini_service import extract_youtube_id
from app.config import settings
from app.workers.tasks import process_video_task
import uuid

router = APIRouter(prefix="/api", tags=["video"])

class ProcessRequest(BaseModel):
    youtube_url: str
    difficulty: str = "Medium"
    question_count: int = 5

@router.post("/video/process")
async def process_video(
    req: ProcessRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    url = req.youtube_url.strip()
    video_id = extract_youtube_id(url)
    if not video_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid YouTube URL format."
        )

    if req.question_count < 1 or req.question_count > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Question count must be between 1 and 100"
        )

    # Always dispatch to background worker, but return immediately
    job_id = str(uuid.uuid4())
    
    # Always create a new video record first so we have an ID to track
    new_video = Video(
        user_id=current_user.id,
        youtube_url=url,
        status="pending",
        transcript="",
    )
    db.add(new_video)
    await db.flush()
    
    from app.models import ProcessingJob
    job = ProcessingJob(
        id=job_id,
        user_id=current_user.id,
        video_id=new_video.id,
        job_type="process_video",
        status="pending"
    )
    db.add(job)
    await db.commit()
    
    # Dispatch Celery task if Redis is configured, else use BackgroundTasks for local Windows dev
    from app.config import settings
    if getattr(settings, "REDIS_URL", None):
        process_video_task.delay(job_id, new_video.id, url, req.difficulty, req.question_count)
    else:
        from fastapi import BackgroundTasks
        from app.workers.tasks import _process_video_async
        import asyncio
        asyncio.create_task(_process_video_async(job_id, new_video.id, url, req.difficulty, req.question_count))
    
    return {"job_id": job_id, "message": "Video processing started"}

class QuizRegenerateRequest(BaseModel):
    difficulty: str = "Medium"
    question_count: int = 5

@router.post("/videos/{video_id}/quiz")
async def regenerate_quiz(
    video_id: int,
    req: QuizRegenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Video)
        .options(selectinload(Video.quizzes), selectinload(Video.downloads))
        .where(Video.id == video_id, Video.user_id == current_user.id)
    )
    video = result.scalars().first()
    if not video:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")

    if req.question_count < 1 or req.question_count > 100:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question count must be between 1 and 100")

    from app.models import ProcessingJob
    from app.workers.tasks import regenerate_quiz_task
    
    job_id = str(uuid.uuid4())
    
    quiz_id = video.quizzes[0].id if video.quizzes else None
    if quiz_id:
        video.quizzes[0].status = "pending"
        
    job = ProcessingJob(
        id=job_id,
        user_id=current_user.id,
        video_id=video.id,
        job_type="regenerate_quiz",
        status="pending"
    )
    db.add(job)
    await db.commit()
    # Dispatch Celery task if Redis is configured, else use asyncio for local Windows dev
    from app.config import settings
    if getattr(settings, "REDIS_URL", None):
        regenerate_quiz_task.delay(
            job_id, video.id, video.transcript, req.difficulty, req.question_count, quiz_id
        )
    else:
        from app.workers.tasks import _regenerate_quiz_async
        import asyncio
        asyncio.create_task(_regenerate_quiz_async(
            job_id, video.id, video.transcript, req.difficulty, req.question_count, quiz_id
        ))
    
    return {"job_id": job_id, "message": "Quiz regeneration started"}


@router.get("/history")
async def get_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Video)
        .options(
            selectinload(Video.summary),
            selectinload(Video.quizzes),
            selectinload(Video.downloads)
        )
        .where(Video.user_id == current_user.id)
        .order_by(Video.is_pinned.desc(), Video.created_at.desc())
    )
    videos = result.scalars().all()
    
    history_list = []
    for v in videos:
        sum_data = v.summary
        quiz_data = v.quizzes[0] if v.quizzes else None
        
        # Zip answers back to questions for the frontend to check answers
        questions_list = json.loads(quiz_data.questions) if quiz_data else []
        answers_list = json.loads(quiz_data.answers) if quiz_data and quiz_data.answers else []
        for idx, q in enumerate(questions_list):
            if idx < len(answers_list):
                q["answer"] = answers_list[idx]

        history_list.append({
            "video_id": v.id,
            "youtube_url": v.youtube_url,
            "title": v.title,
            "is_pinned": bool(v.is_pinned),
            "created_at": v.created_at.isoformat(),
            "summary": {
                "bullet_points": json.loads(sum_data.bullet_summary) if sum_data else [],
                "tldr": sum_data.short_summary if sum_data else "",
                "key_points": json.loads(sum_data.key_points) if sum_data else []
            },
            "notes": {"sections": json.loads(sum_data.notes)} if sum_data else {"sections": []},
            "quiz": questions_list,
            "downloads": [
                {"file_type": d.file_type, "download_id": d.id}
                for d in v.downloads
            ]
        })
    return history_list

class UpdateVideoRequest(BaseModel):
    title: str = None
    is_pinned: bool = None

@router.patch("/videos/{video_id}")
async def update_video(
    video_id: int,
    req: UpdateVideoRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Video).where(Video.id == video_id, Video.user_id == current_user.id))
    video = result.scalars().first()
    if not video:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
    
    if req.title != None:
        video.title = req.title
    if req.is_pinned != None:
        video.is_pinned = 1 if req.is_pinned else 0
        
    await db.commit()
    return {"message": "Updated successfully"}

@router.delete("/videos/{video_id}")
async def delete_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Video).options(selectinload(Video.downloads)).where(Video.id == video_id, Video.user_id == current_user.id))
    video = result.scalars().first()
    if not video:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
        
    for dl in video.downloads:
        if os.path.exists(dl.file_path):
            try:
                os.remove(dl.file_path)
            except:
                pass
                
    await db.delete(video)
    await db.commit()
    return {"message": "Deleted successfully"}

@router.get("/downloads/{download_id}")
async def download_file(
    download_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Fetch download record
    result = await db.execute(
        select(Download).where(Download.id == download_id)
    )
    download = result.scalars().first()
    if not download:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Download item not found"
        )
        
    # Verify ownership of video
    video_result = await db.execute(
        select(Video)
        .options(selectinload(Video.summary), selectinload(Video.quizzes))
        .where(Video.id == download.video_id, Video.user_id == current_user.id)
    )
    video = video_result.scalars().first()
    if not video:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this file."
        )

    # Resolve the virtual path to physical path
    disk_path = download.file_path
    if disk_path.startswith("/static/"):
        disk_path = os.path.join(settings.STATIC_DIR, disk_path[len("/static/"):])
        
    # If PDF file is missing on disk, regenerate it from stored data
    if not os.path.exists(disk_path):
        try:
            if download.file_type == "quiz":
                quiz_record = video.quizzes[0] if video.quizzes else None
                if not quiz_record:
                    raise HTTPException(status_code=404, detail="No quiz data found to regenerate PDF.")
                # Zip answers to questions for PDF generation
                questions_list = json.loads(quiz_record.questions)
                answers_list = json.loads(quiz_record.answers) if quiz_record.answers else []
                for idx, q in enumerate(questions_list):
                    if idx < len(answers_list):
                        q["answer"] = answers_list[idx]
                new_path = generate_quiz_pdf(str(video.id), questions_list)
            elif download.file_type == "summary":
                sum_record = video.summary
                if not sum_record:
                    raise HTTPException(status_code=404, detail="No summary data found to regenerate PDF.")
                summary_data = {
                    "tldr": sum_record.short_summary,
                    "bullet_points": json.loads(sum_record.bullet_summary),
                    "key_points": json.loads(sum_record.key_points)
                }
                new_path = generate_summary_pdf(str(video.id), summary_data)
            elif download.file_type == "notes":
                sum_record = video.summary
                if not sum_record:
                    raise HTTPException(status_code=404, detail="No notes data found to regenerate PDF.")
                notes_data = {"sections": json.loads(sum_record.notes)}
                new_path = generate_notes_pdf(str(video.id), notes_data)
            else:
                raise HTTPException(status_code=404, detail="PDF file does not exist on disk.")
            
            # Update the stored path in DB
            download.file_path = f"/static/downloads/{os.path.basename(new_path)}"
            await db.commit()
            disk_path = new_path
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to regenerate PDF: {str(e)}")
        
    return FileResponse(
        disk_path,
        media_type="application/pdf",
        filename=os.path.basename(disk_path)
    )
