from celery import Celery
from app.config import settings

broker_url = getattr(settings, "REDIS_URL", None)
if not broker_url:
    broker_url = "sqla+sqlite:///celery_broker.db"

backend_url = getattr(settings, "REDIS_URL", None)
if not backend_url:
    backend_url = "db+sqlite:///celery_backend.db"

celery_app = Celery(
    "goal_architect_worker",
    broker=broker_url,
    backend=backend_url,
    include=['app.workers.tasks']
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],  
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=1800, # 30 mins
)
