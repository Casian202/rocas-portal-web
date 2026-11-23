import sys
import os

# Ensure /app is in Python path for forked worker processes
if '/app' not in sys.path:
    sys.path.insert(0, '/app')

from celery import Celery
from celery.schedules import crontab
from config import settings
from datetime import datetime, timezone

# Create Celery app
celery_app = Celery(
    '{{APP_SLUG}}_worker',
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=500,
    result_expires=3600,
    beat_schedule={
        'send-email-queue-every-minute': {
            'task': 'worker.process_email_queue',
            'schedule': 60.0,
        },
        # {{PERIODIC_TASKS}} — înregistrează aici task-urile periodice ale proiectului
    },
)
def run_process406(execution_id: str, process_id: str, user_id: str):
    """Celery task: rulează Process406 (procesare GeneralLedgerEntries.xml)"""
    print(f"[CELERY] Process406 started: execution={execution_id}, process={process_id}")
    from tasks.process406_task import run_process406 as _run
    result = _run(execution_id, process_id, user_id)
    print(f"[CELERY] Process406 finished: {result.get('status', 'unknown')}")
    return result


@celery_app.task(
    name='worker.run_custom_process',
    time_limit=3600,        # 1 ora hard limit
    soft_time_limit=3300,   # 55 minute soft limit
    track_started=True,
    ignore_result=False,
)
def run_custom_process(execution_id: str, process_id: str, user_id: str, process_type: str):
    """Celery task: rulează un proces custom din tasks/custom/"""
    import importlib.util
    import os

    print(f"[CELERY] Custom process started: type={process_type}, execution={execution_id}")

    custom_dir = os.path.join(os.path.dirname(__file__), "tasks", "custom")
    script_path = os.path.join(custom_dir, f"{process_type}.py")

    if not os.path.exists(script_path):
        print(f"[CELERY] Custom process script not found: {script_path}")
        return {"status": "failed", "error": f"Script {process_type}.py not found"}

    try:
        spec = importlib.util.spec_from_file_location(f"custom_{process_type}", script_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        if not hasattr(mod, "run_process") or not callable(mod.run_process):
            return {"status": "failed", "error": "Script-ul nu conține funcția run_process()"}

        result = mod.run_process(execution_id, process_id, user_id)
        print(f"[CELERY] Custom process finished: {result.get('status', 'unknown')}")
        return result

    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
        print(f"[CELERY] Custom process error: {error_msg}")
        return {"status": "failed", "error": error_msg}


if __name__ == '__main__':
    celery_app.start()
