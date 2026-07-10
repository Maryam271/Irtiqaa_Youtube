from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from groq import Groq
from app.database import get_db
from app.models import Goal, Milestone, Task
from app.config import settings
import random

router = APIRouter(prefix="/api/v1/ai", tags=["AI Features"])
client = Groq(api_key=settings.GROQ_API_KEY)

class MotivationRequest(BaseModel):
    user_id: str
    goal_title: str
    current_streak: int

class HealthCheckRequest(BaseModel):
    goal_id: str
    user_id: str

@router.post("/motivation")
async def get_motivation(payload: MotivationRequest):
    try:
        prompt = f"""User is working on goal: "{payload.goal_title}". Current streak: {payload.current_streak} days. Generate ONE warm motivational message (2 sentences), diary-like tone. Return ONLY the message."""
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.9,
            max_tokens=150
        )
        return {"message": response.choices[0].message.content.strip()}
    except Exception as e:
        return {"message": f"Keep going! Error: {str(e)[:100]}"}

@router.post("/health-check")
async def goal_health_check(payload: HealthCheckRequest, db: AsyncSession = Depends(get_db)):
    progress_pct = 0
    completed_tasks = 0
    total_tasks = 0
    missed_tasks = 0
    try:
        goal_id_int = int(payload.goal_id)
        goal_result = await db.execute(select(Goal).where(Goal.id == goal_id_int))
        goal = goal_result.scalar_one_or_none()
        if not goal:
            return {"feedback": f"Goal {goal_id_int} not found", "progress_pct": 0, "completed": 0, "total": 0, "missed": 0}

        ms_result = await db.execute(select(Milestone).where(Milestone.goal_id == goal_id_int))
        milestones = ms_result.scalars().all()

        for ms in milestones:
            task_result = await db.execute(select(Task).where(Task.milestone_id == ms.id))
            tasks = task_result.scalars().all()
            for t in tasks:
                total_tasks += 1
                if t.completed:
                    completed_tasks += 1
                elif t.rescheduled:
                    missed_tasks += 1

        progress_pct = int((completed_tasks / total_tasks * 100)) if total_tasks > 0 else 0

        prompt = f"""Goal: "{goal.title}". Progress: {completed_tasks}/{total_tasks} tasks ({progress_pct}%). Give a 3-sentence health check. Diary-like tone. Return ONLY the analysis."""

        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=200
        )
        return {
            "feedback": response.choices[0].message.content.strip(),
            "progress_pct": progress_pct,
            "completed": completed_tasks,
            "total": total_tasks,
            "missed": missed_tasks
        }
    except Exception as e:
        if "429" in str(e) or "rate_limit" in str(e).lower():
            return {"feedback": "You are making great progress! Keep completing your daily tasks consistently.", "progress_pct": progress_pct, "completed": completed_tasks, "total": total_tasks, "missed": missed_tasks}
        return {"feedback": "Keep working on your goals! Every completed task brings you closer.", "progress_pct": progress_pct, "completed": completed_tasks, "total": total_tasks, "missed": missed_tasks}
