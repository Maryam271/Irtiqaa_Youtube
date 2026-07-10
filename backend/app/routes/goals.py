from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.models import Goal, Milestone, Task

router = APIRouter(tags=["Goals"])


@router.get("/goals/{user_id}")
async def get_user_goals(user_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Goal)
        .where(Goal.user_id == user_id)
        .options(
            selectinload(Goal.milestones).selectinload(Milestone.tasks)
        )
        .order_by(Goal.id.desc())
    )
    goals = result.scalars().all()

    goal_list = []
    for goal in goals:
        milestones_sorted = sorted(goal.milestones, key=lambda m: m.order)
        ms_list = []
        for ms in milestones_sorted:
            tasks_sorted = sorted(ms.tasks, key=lambda t: t.order)
            ms_list.append({
                "id": ms.id,
                "goal_id": ms.goal_id,
                "title": ms.title,
                "order": ms.order,
                "tasks": [
                    {
                        "id": t.id,
                        "milestone_id": t.milestone_id,
                        "title": t.title,
                        "completed": t.completed,
                        "rescheduled": t.rescheduled,
                        "locked": t.locked,
                        "scheduled_date": str(t.scheduled_date),
                        "order": t.order,
                    }
                    for t in tasks_sorted
                ],
            })

        goal_list.append({
            "id": goal.id,
            "user_id": goal.user_id,
            "title": goal.title,
            "refined_goal": goal.refined_goal,
            "created_at": str(goal.created_at) if goal.created_at else "",
            "milestones": ms_list,
        })

    return goal_list
