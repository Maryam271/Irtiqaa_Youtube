import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import engine, Base
from app import models
from datetime import date, timedelta
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"

@pytest.mark.anyio
async def test_health():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

@pytest.mark.anyio
async def test_reroute():
    # Setup test tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    
    async with async_session() as session:
        # Create a Goal, Milestone, and Tasks
        goal = models.Goal(user_id="test_user", title="Test Goal", refined_goal="Refined Goal")
        session.add(goal)
        await session.flush()
        
        milestone = models.Milestone(goal_id=goal.id, title="Milestone 1", order=0)
        session.add(milestone)
        await session.flush()
        
        today = date.today()
        task1 = models.Task(milestone_id=milestone.id, title="Task 1", completed=False, rescheduled=False, locked=True, scheduled_date=today, order=0)
        task2 = models.Task(milestone_id=milestone.id, title="Task 2", completed=False, rescheduled=False, locked=True, scheduled_date=today + timedelta(days=1), order=1)
        task3 = models.Task(milestone_id=milestone.id, title="Task 3", completed=False, rescheduled=False, locked=True, scheduled_date=today + timedelta(days=2), order=2)
        
        session.add_all([task1, task2, task3])
        await session.commit()
        
        goal_id = goal.id
        missed_task_id = task1.id
        task2_id = task2.id

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/v1/roadmap/reroute", json={
            "goal_id": goal_id,
            "missed_task_id": missed_task_id
        })
        
    assert response.status_code == 200
    
    # Reload from database to verify
    async with async_session() as session:
        t1 = await session.get(models.Task, missed_task_id)
        t2 = await session.get(models.Task, task2_id)
        
        assert t1.rescheduled is True
        assert t1.scheduled_date == today + timedelta(days=1)
        assert t2.scheduled_date == today + timedelta(days=2) # shifted +1 day
