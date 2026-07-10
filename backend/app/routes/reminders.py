from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Goal, Milestone, Task

router = APIRouter(prefix="/api/v1/reminders", tags=["Reminders"])


@router.get("/{user_id}")
async def get_reminders(user_id: str, db: AsyncSession = Depends(get_db)):
    """Fetch all tasks where scheduled_date == today and completed == False."""
    today = date.today()

    # Load goals with milestones and tasks for this user
    result = await db.execute(
        select(Goal)
        .where(Goal.user_id == user_id)
        .options(
            selectinload(Goal.milestones)
            .selectinload(Milestone.tasks)
        )
    )
    goals = result.scalars().all()

    pending_tasks = []
    for goal in goals:
        for milestone in goal.milestones:
            for task in milestone.tasks:
                if task.scheduled_date == today and not task.completed:
                    pending_tasks.append({
                        "task_id": task.id,
                        "task_title": task.title,
                        "milestone_title": milestone.title,
                        "goal_title": goal.title,
                    })

    return {"reminders": pending_tasks, "count": len(pending_tasks)}
