from celery import Celery
from kombu import Queue

import config

app = Celery("zomato_worker", broker=config.CELERY_BROKER_URL)
app.conf.update(
    task_default_queue=config.CELERY_SINGLE_QUEUE,
    task_queues=(
        Queue(
            config.CELERY_SINGLE_QUEUE,
            queue_arguments={"x-max-priority": config.CELERY_QUEUE_MAX_PRIORITY},
        ),
    ),
    task_default_priority=config.CELERY_TASK_DEFAULT_PRIORITY,
    task_queue_max_priority=config.CELERY_QUEUE_MAX_PRIORITY,
    task_routes={
        "zomato_worker.process_restaurant": {"queue": config.CELERY_SINGLE_QUEUE},
    },
    worker_concurrency=config.CELERY_WORKER_CONCURRENCY,
    worker_prefetch_multiplier=config.CELERY_WORKER_PREFETCH_MULTIPLIER,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_ignore_result=True,
    imports=("tasks",),
)
