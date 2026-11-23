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
    'itsm_worker',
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
    task_time_limit=300,  # 5 minutes (default; caiet_v2 jobs use their own)
    # Performance optimizations
    task_ignore_result=True,        # Don't store results by default (faster)
    task_acks_late=True,            # Acknowledge after completion (reliability)
    task_reject_on_worker_lost=True,# Re-queue if worker crashes
    worker_prefetch_multiplier=1,   # Process 1 task at a time (for long tasks)
    worker_max_tasks_per_child=500, # Restart worker after 500 tasks (memory leak prevention)
    result_expires=3600,            # Results expire after 1 hour
    # Caiet v2 (plan SS12): dedicated queue on the EXISTING worker — no new
    # container; concurrency 4 unchanged. Generation jobs get a 45min limit
    # (p95 45min per plan SS14) instead of the 5min default.
    task_routes={
        'caiet_v2.*': {'queue': os.environ.get('CAIET_V2_QUEUE', 'caiet_v2')},
    },
    # Task modules Celery must discover (breaks the main->task->worker
    # circular import: tasks import celery_app from here lazily).
    include=['tasks.caiet_v2_task', 'tasks.scada_sla_overdue',
             'tasks.scada_transcribe_call', 'tasks.scada_generate_minutes',
             'tasks.backup_scada_data', 'tasks.cleanup_scada_files'],
)

# Periodic tasks configuration
celery_app.conf.beat_schedule = {
    'check-sla-breaches-every-5-minutes': {
        'task': 'worker.check_sla_breaches',
        'schedule': 300.0,  # every 5 minutes
    },
    'send-email-queue-every-minute': {
        'task': 'worker.process_email_queue',
        'schedule': 60.0,  # every minute
    },
    'gdpr-retention-check-daily': {
        'task': 'tasks.run_retention_check',
        'schedule': 60 * 60 * 24,  # every 24h (off-peak hours ideally; 02:00 if scheduler supports it)
    },
    'aquakeys-check-expirations-daily': {
        'task': 'aquakeys.check_expirations',
        'schedule': 60 * 60 * 24,  # every 24h
    },
    # Caiet v2 (plan SS12): expire stale CLARIFY_WAIT jobs at TTL (72h).
    'caiet-v2-expire-clarify-hourly': {
        'task': 'caiet_v2.expire_clarify',
        'schedule': 60 * 60,  # hourly sweep
    },
    # Amendment 9 F7: job-uri blocate (worker mort / deps lipsă / restart
    # necesar) -> failed după 150 min fără progres. Deblochează
    # «409 GENERATION_IN_PROGRESS» fără intervenție manuală.
    'caiet-v2-expire-stuck-15min': {
        'task': 'caiet_v2.expire_stuck',
        'schedule': 900.0,
    },
    # D12: tichete SCADA cu SLA depășit -> overdue_flag + notificare sef_scada
    # (WS scada_admin + room-uri user_* + email best-effort).
    'scada-sla-overdue-every-5-minutes': {
        'task': 'worker.scada_sla_overdue',
        'schedule': 300.0,  # D12: badge roșu + notificare sef_scada la 5 min
    },
    # Faza 3 SCADA: retenție fișiere apeluri — duminică 04:03 (Constraint 9).
    'scada-cleanup-weekly': {
        'task': 'worker.scada_cleanup_scada_files',
        'schedule': crontab(hour=4, minute=3, day_of_week=0),
    },
    # Faza 3 SCADA: backup extern nightly 03:07 (catch-all peste triggerele de
    # eveniment; task-ul respectă enabled/trigger din ScadaBackupSettings).
    'scada-backup-nightly': {
        'task': 'worker.scada_backup_data',
        'args': ('nightly',),
        'schedule': crontab(hour=3, minute=7),
    },
}

# Tasks
@celery_app.task(name='worker.send_email')
def send_email(to: str, subject: str, body: str):
    """Background task pentru trimitere email"""
    print(f"[CELERY] Sending email to {to}")
    print(f"[CELERY] Subject: {subject}")
    # In productie, aici se integreaza cu SMTP/SendGrid/AWS SES
    # import smtplib
    # from email.mime.text import MIMEText
    # ...
    return {"status": "sent", "to": to, "timestamp": datetime.utcnow().isoformat()}

@celery_app.task(name='worker.check_sla_breaches')
def check_sla_breaches():
    """Task periodic: verifica incalcari SLA"""
    print(f"[CELERY] Checking SLA breaches at {datetime.utcnow()}")
    # Aici se conecteaza la DB si ruleaza WorkflowService.checkAndEscalateBreachedTickets()
    # Pentru a evita circular imports, folosim un helper
    from tasks.sla_checker import check_and_escalate
    return check_and_escalate()

@celery_app.task(name='worker.process_email_queue')
def process_email_queue():
    """Task periodic: proceseaza email-uri din queue"""
    print(f"[CELERY] Processing email queue at {datetime.utcnow()}")
    # Proceseaza email-uri din Redis queue
    return {"processed": 0}

@celery_app.task(name='worker.index_ticket_elasticsearch')
def index_ticket_elasticsearch(ticket_id: str, ticket_data: dict):
    """Index ticket in Elasticsearch pentru search"""
    print(f"[CELERY] Indexing ticket {ticket_id} in Elasticsearch")
    # Conectare la Elasticsearch si indexare
    from elasticsearch import Elasticsearch
    try:
        es = Elasticsearch([settings.ELASTICSEARCH_URL])
        es.index(index='tickets', id=ticket_id, document=ticket_data)
        return {"status": "indexed", "id": ticket_id}
    except Exception as e:
        print(f"[CELERY] Elasticsearch error: {e}")
        return {"status": "error", "message": str(e)}

@celery_app.task(name='worker.log_to_mongodb')
def log_to_mongodb(collection: str, data: dict):
    """Log event in MongoDB pentru audit"""
    print(f"[CELERY] Logging to MongoDB collection: {collection}")
    # Conectare la MongoDB si salvare
    from pymongo import MongoClient
    try:
        client = MongoClient(settings.MONGODB_URL)
        db = client[settings.MONGODB_DB]
        db[collection].insert_one({
            **data,
            'timestamp': datetime.utcnow()
        })
        return {"status": "logged"}
    except Exception as e:
        print(f"[CELERY] MongoDB error: {e}")
        return {"status": "error", "message": str(e)}

@celery_app.task(name='worker.publish_event')
def publish_event(topic: str, event_data: dict):
    """Publica event pe Kafka/RabbitMQ"""
    print(f"[CELERY] Publishing event to topic: {topic}")
    # In productie, aici se publica pe Kafka
    # from aiokafka import AIOKafkaProducer
    # ...
    return {"status": "published", "topic": topic}


@celery_app.task(
    name='worker.run_process406',
    time_limit=7200,       # 2 ore hard limit (fișiere >2GB)
    soft_time_limit=6600,  # 1h50m soft limit
    track_started=True,
    ignore_result=False,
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
