from celery import shared_task
import json
import asyncio
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import SessionLocal
from app.models import ProcessingJob, Video, Summary, Quiz, Download
from app.services.transcript_service import transcript_service
from app.services.ai_service import ai_service
from app.services.storage_service import storage_service
from app.pdf_generator import generate_summary_pdf, generate_notes_pdf, generate_quiz_pdf
import os

async def _update_job_status(job_id: str, status: str, error_message: str = None):
    async with SessionLocal() as db:
        job = await db.get(ProcessingJob, job_id)
        if job:
            job.status = status
            if error_message:
                job.error_message = error_message
            await db.commit()

async def _update_video_status(video_id: int, status: str):
    async with SessionLocal() as db:
        video = await db.get(Video, video_id)
        if video:
            video.status = status
            await db.commit()

async def _update_quiz_status(quiz_id: int, status: str):
    async with SessionLocal() as db:
        quiz = await db.get(Quiz, quiz_id)
        if quiz:
            quiz.status = status
            await db.commit()

async def _process_video_async(job_id: str, video_id: int, youtube_url: str, difficulty: str, question_count: int):
    try:
        await _update_job_status(job_id, "video_received")
        
        # 1. Fetch Transcript
        await _update_job_status(job_id, "fetching_transcript")
        transcript_text = transcript_service.get_transcript(str(video_id), youtube_url)
        if not transcript_text:
            raise Exception("Failed to extract transcript from YouTube and fallback Whisper API.")

        # Update transcript in DB
        async with SessionLocal() as db:
            video = await db.get(Video, video_id)
            video.transcript = transcript_text
            await db.commit()

        # 2. AI Processing
        await _update_job_status(job_id, "generating_ai")
        system_instruction = (
            "You are a highly efficient AI learning engine. Convert the provided YouTube video transcript "
            "into structured learning material. You must output valid JSON matching this schema exactly:\n"
            "{\n"
            "  \"summary\": {\n"
            "    \"bullet_points\": [],\n"
            "    \"tldr\": \"\",\n"
            "    \"key_points\": []\n"
            "  },\n"
            "  \"notes\": {\n"
            "    \"sections\": [\n"
            "      {\n"
            "        \"title\": \"\",\n"
            "        \"content\": []\n"
            "      }\n"
            "    ]\n"
            "  },\n"
            "  \"quiz\": [\n"
            "    {\n"
            "      \"question\": \"\",\n"
            "      \"options\": [\"\", \"\", \"\", \"\"],\n"
            "      \"answer\": \"\"\n"
            "    }\n"
            "  ],\n"
            "  \"topics\": [\n"
            "    \"Introduction\",\n"
            "    \"Main Concept\",\n"
            "    \"Explanation\",\n"
            "    \"Conclusion\"\n"
            "  ]\n"
            "}\n\n"
            "Rules:\n"
            "1. Summary bullet_points: max 8 strings.\n"
            "2. Summary tldr: max 3 lines/sentences.\n"
            "3. Summary key_points: max 5 strings.\n"
            "4. Notes sections: 4 to 6 sections. Each section must have a title and a content list containing short structured educational sentences.\n"
            f"5. Quiz: Generate exactly {question_count} MCQs. The difficulty of these questions must be {difficulty}. Each question must have: question, options (exactly 4 strings), and answer (which must exactly match one of the options).\n"
            "6. Topics: Always return exactly: \"Introduction\", \"Main Concept\", \"Explanation\", \"Conclusion\".\n"
            "7. No markdown formatting. No commentary. Output valid raw JSON only."
        )
        
        prompt = f"Transcript:\n{transcript_text}"
        ai_response = ai_service.generate_content(prompt=prompt, system_instruction=system_instruction)
        data = json.loads(ai_response)
        
        # 3. Save to DB
        async with SessionLocal() as db:
            summary_data = data.get("summary", {})
            notes_data = data.get("notes", {})
            quiz_data = data.get("quiz", [])
            
            summary = Summary(
                video_id=video_id,
                bullet_summary=json.dumps(summary_data.get("bullet_points", [])),
                short_summary=summary_data.get("tldr", ""),
                key_points=json.dumps(summary_data.get("key_points", [])),
                notes=json.dumps(notes_data.get("sections", []))
            )
            db.add(summary)
            
            # Format quiz
            questions = []
            answers = []
            for q in quiz_data:
                questions.append({
                    "question": q.get("question", ""),
                    "options": q.get("options", [])
                })
                answers.append(q.get("answer", ""))
                
            quiz = Quiz(
                video_id=video_id,
                questions=json.dumps(questions),
                answers=json.dumps(answers),
                status="completed"
            )
            db.add(quiz)
            await db.flush()
            quiz_id = quiz.id
            await db.commit()

        # 4. Generate PDF & Upload
        await _update_job_status(job_id, "creating_pdf")
        try:
            sum_pdf = generate_summary_pdf(str(video_id), summary_data)
            notes_pdf = generate_notes_pdf(str(video_id), notes_data)
            quiz_pdf = generate_quiz_pdf(str(video_id), quiz_data)
            
            async with SessionLocal() as db:
                downloads = [
                    Download(video_id=video_id, file_type="summary", file_path=f"/static/downloads/summary_{video_id}.pdf"),
                    Download(video_id=video_id, file_type="notes", file_path=f"/static/downloads/notes_{video_id}.pdf"),
                    Download(video_id=video_id, file_type="quiz", file_path=f"/static/downloads/quiz_{video_id}.pdf")
                ]
                db.add_all(downloads)
                await db.commit()
        except Exception as e:
            print(f"Failed to generate PDF: {e}")
            # Non-fatal error
            
        await _update_job_status(job_id, "completed")
        await _update_video_status(video_id, "completed")
    except Exception as e:
        error_message = str(e)
        print(f"Task failed: {error_message}")
        await _update_job_status(job_id, "failed", error_message)
        await _update_video_status(video_id, "failed")

async def _regenerate_quiz_async(job_id: str, video_id: int, transcript_text: str, difficulty: str, question_count: int, previous_quiz_id: int):
    try:
        await _update_job_status(job_id, "generating_ai")
        if previous_quiz_id:
            await _update_quiz_status(previous_quiz_id, "processing")
            
        system_instruction = (
            "You are a highly efficient AI learning engine. Generate a quiz based on the provided video transcript. "
            "You must output a valid JSON array exactly matching this schema:\n"
            "[\n"
            "  {\n"
            "    \"question\": \"\",\n"
            "    \"options\": [\"\", \"\", \"\", \"\"],\n"
            "    \"answer\": \"\"\n"
            "  }\n"
            "]\n\n"
            "Rules:\n"
            f"1. Generate exactly {question_count} MCQs.\n"
            f"2. The difficulty of these questions must be {difficulty}.\n"
            "3. Each question must have exactly 4 options. The answer must exactly match one of the options.\n"
            "4. No markdown formatting. Output valid raw JSON array only."
        )
        
        prompt = f"Transcript:\n{transcript_text}"
        ai_response = ai_service.generate_content(prompt=prompt, system_instruction=system_instruction)
        data = json.loads(ai_response)
        
        if isinstance(data, dict) and "quiz" in data:
            data = data["quiz"]
        if isinstance(data, list):
            data = data[:question_count]
            
        questions = []
        answers = []
        for q in data:
            questions.append({
                "question": q.get("question", ""),
                "options": q.get("options", [])
            })
            answers.append(q.get("answer", ""))
            
        async with SessionLocal() as db:
            quiz = await db.get(Quiz, previous_quiz_id)
            if quiz:
                quiz.questions = json.dumps(questions)
                quiz.answers = json.dumps(answers)
                quiz.status = "completed"
                await db.commit()
                
        # Generate PDF & Upload
        await _update_job_status(job_id, "creating_pdf")
        try:
            pdf_path = generate_quiz_pdf(str(video_id), data)
            url = storage_service.upload_file(pdf_path)
            async with SessionLocal() as db:
                download = Download(
                    video_id=video_id,
                    file_type="quiz",
                    file_path=url
                )
                db.add(download)
                await db.commit()
        except Exception as e:
            print(f"Failed to generate/upload regenerated PDF: {e}")

        await _update_job_status(job_id, "completed")
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        await _update_job_status(job_id, "failed", str(e))
        if previous_quiz_id:
            await _update_quiz_status(previous_quiz_id, "failed")

@shared_task(name="process_video_task")
def process_video_task(job_id: str, video_id: int, youtube_url: str, difficulty: str, question_count: int):
    # Run the async core logic in a synchronous Celery task
    asyncio.run(_process_video_async(job_id, video_id, youtube_url, difficulty, question_count))

@shared_task(name="regenerate_quiz_task")
def regenerate_quiz_task(job_id: str, video_id: int, transcript_text: str, difficulty: str, question_count: int, previous_quiz_id: int):
    asyncio.run(_regenerate_quiz_async(job_id, video_id, transcript_text, difficulty, question_count, previous_quiz_id))
