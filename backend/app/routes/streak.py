from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import date, timedelta
from pydantic import BaseModel
from app.database import get_db
from app.models import Streak, Task

router = APIRouter(tags=["Streak"])


class CompleteTaskRequest(BaseModel):
    user_id: str
    task_id: str


@router.get("/streak/{user_id}")
async def get_streak(user_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Streak).where(Streak.user_id == user_id))
    streak = result.scalar_one_or_none()
    if not streak:
        return {"current_streak": 0, "longest_streak": 0, "total_completed": 0}
    return {
        "current_streak": streak.current_streak,
        "longest_streak": streak.longest_streak,
        "total_completed": streak.total_completed,
        "last_active_date": str(streak.last_active_date),
    }


@router.post("/task/complete")
async def complete_task(payload: CompleteTaskRequest, db: AsyncSession = Depends(get_db)):
    # Mark task as completed
    task_result = await db.execute(select(Task).where(Task.id == int(payload.task_id)))
    task = task_result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.completed = True

    # Update streak
    streak_result = await db.execute(
        select(Streak).where(Streak.user_id == payload.user_id)
    )
    streak = streak_result.scalar_one_or_none()
    today = date.today()

    if not streak:
        streak = Streak(
            user_id=payload.user_id,
            current_streak=1,
            longest_streak=1,
            last_active_date=today,
            total_completed=1,
        )
        db.add(streak)
    else:
        streak.total_completed += 1
        if streak.last_active_date == today:
            pass  # Already counted today
        elif streak.last_active_date == today - timedelta(days=1):
            streak.current_streak += 1  # Consecutive day!
            if streak.current_streak > streak.longest_streak:
                streak.longest_streak = streak.current_streak
        else:
            streak.current_streak = 1  # Streak broken
        streak.last_active_date = today

    await db.commit()
    return {
        "status": "completed",
        "current_streak": streak.current_streak,
        "longest_streak": streak.longest_streak,
        "total_completed": streak.total_completed,
        "message": f"🔥 {streak.current_streak} day streak!",
    }
