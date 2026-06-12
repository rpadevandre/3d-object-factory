"""Scheduler: dispara los ciclos periodicos de la fabrica."""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from factory.memory.redis_bus import EventBus
from factory.models import Task
from factory.settings import get_ops_config


def build_scheduler(bus: EventBus) -> AsyncIOScheduler:
    cfg = get_ops_config().get("cycles", {})
    sched = AsyncIOScheduler(timezone="UTC")

    async def push(agent: str, task_type: str):
        await bus.push_task(agent, Task(type=task_type))

    sched.add_job(push, CronTrigger.from_crontab(cfg.get("market_research_cron", "0 6 * * *")),
                  args=["market_research", "research_daily"], id="research")
    sched.add_job(push, IntervalTrigger(minutes=cfg.get("sales_tracking_minutes", 60)),
                  args=["sales_tracker", "track_sales"], id="tracking")
    sched.add_job(push, CronTrigger.from_crontab(cfg.get("learning_cron", "0 4 * * 0")),
                  args=["learning", "learn_now"], id="learning")
    return sched
