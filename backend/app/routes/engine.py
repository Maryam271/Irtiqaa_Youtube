from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.database import get_db
from app import models

router = APIRouter()

class RerouteRequest(BaseModel):
    goal_id: int
    missed_task_id: int

@router.post("/roadmap/reroute")
async def reroute_roadmap(req: RerouteRequest, db: AsyncSession = Depends(get_db)):
    # Fetch all tasks belonging to the milestones of the goal
    result = await db.execute(
        select(models.Task)
        .join(models.Milestone)
        .where(models.Milestone.goal_id == req.goal_id)
    )
    tasks = result.scalars().all()

    # Find the missed task
    missed_task = next((t for t in tasks if t.id == req.missed_task_id), None)
    if not missed_task:
        raise HTTPException(status_code=404, detail="Missed task not found under this goal")

    # Store original date of the missed task
    original_date = missed_task.scheduled_date

    # Mark missed task as rescheduled and shift its date by +1 day
    missed_task.rescheduled = True
    missed_task.scheduled_date = original_date + timedelta(days=1)

    # Shift all future locked tasks by +1 day
    for t in tasks:
        if t.id == missed_task.id:
            continue
        
        # If the task is scheduled after the missed task's original date and is locked, shift it
        if t.scheduled_date >= original_date and t.locked:
            t.scheduled_date = t.scheduled_date + timedelta(days=1)

    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Database commit failed: {str(e)}")

    # Fetch and return the updated goal structure with all milestones and tasks
    updated_goal_result = await db.execute(
        select(models.Goal)
        .where(models.Goal.id == req.goal_id)
        .options(
            selectinload(models.Goal.milestones)
            .selectinload(models.Milestone.tasks)
        )
    )
    return updated_goal_result.scalar_one_or_none()
