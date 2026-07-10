import json
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from groq import Groq

from app.config import settings
from app.database import get_db
from app import models
from app.prompts import SYSTEM_INSTRUCTION

router = APIRouter()

class GenerateRequest(BaseModel):
    user_id: str
    goal_prompt: str

@router.post("/roadmap/generate")
async def generate_roadmap(req: GenerateRequest, db: AsyncSession = Depends(get_db)):
    # Initialize Groq client
    api_key = settings.GROQ_API_KEY or None
    try:
        client = Groq(api_key=api_key)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initialize Groq Client: {str(e)}")

    # Call Groq (Llama 3.1 8B)
    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {"role": "user", "content": req.goal_prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.7,
            max_tokens=2048
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Groq API call failed: {str(e)}")

    response_text = response.choices[0].message.content
    if not response_text:
        raise HTTPException(status_code=500, detail="Empty response received from Groq API.")

    # Parse JSON response
    try:
        text = response_text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        data = json.loads(text.strip())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse JSON response from Groq: {str(e)}")

    # Save to SQLite
    try:
        today = date.today()
        task_day_counter = 0

        db_goal = models.Goal(
            user_id=req.user_id,
            title=req.goal_prompt,
            refined_goal=data.get("goal", req.goal_prompt)
        )
        db.add(db_goal)
        await db.flush()

        for m_idx, m in enumerate(data.get("milestones", [])):
            db_milestone = models.Milestone(
                goal_id=db_goal.id,
                title=m.get("title"),
                order=m_idx
            )
            db.add(db_milestone)
            await db.flush()

            for t_idx, t in enumerate(m.get("tasks", [])):
                scheduled_date = today + timedelta(days=task_day_counter)
                db_task = models.Task(
                    milestone_id=db_milestone.id,
                    title=t.get("title"),
                    completed=False,
                    rescheduled=False,
                    locked=True,
                    scheduled_date=scheduled_date,
                    order=t_idx
                )
                db.add(db_task)
                task_day_counter += 1

        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Database transaction failed: {str(e)}")

    # Fetch and return the full roadmap
    result = await db.execute(
        select(models.Goal)
        .where(models.Goal.id == db_goal.id)
        .options(
            selectinload(models.Goal.milestones)
            .selectinload(models.Milestone.tasks)
        )
    )
    goal_obj = result.scalar_one_or_none()
    return goal_obj
