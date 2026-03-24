"""APScheduler setup for timed category automation in IST."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.constants import CATEGORY_SPECS
from app.services.automation_agent import DailyAutomationAgent

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SchedulerJobView:
    id: str
    next_run_time: str

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "next_run_time": self.next_run_time,
        }


class SchedulerService:
    """Manages background cron jobs for each category."""

    def __init__(self, automation_agent: DailyAutomationAgent, timezone: str = "Asia/Kolkata") -> None:
        self._automation_agent = automation_agent
        self._timezone = ZoneInfo(timezone)
        self._scheduler = BackgroundScheduler(timezone=self._timezone)
        self._started = False

    def _run_job(self, category_key: str) -> None:
        logger.info("Scheduled job started for category=%s", category_key)
        try:
            result = self._automation_agent.run_for_category(category_key)
            logger.info("Scheduled job completed category=%s status=%s", category_key, result.status)
        except Exception:
            logger.exception("Scheduled job failed category=%s", category_key)

    def register_jobs(self) -> None:
        for spec in CATEGORY_SPECS.values():
            job_id = f"category_{spec.key}"
            if self._scheduler.get_job(job_id):
                continue

            trigger = CronTrigger(
                hour=spec.hour,
                minute=spec.minute,
                timezone=self._timezone,
            )
            self._scheduler.add_job(
                self._run_job,
                trigger=trigger,
                kwargs={"category_key": spec.key},
                id=job_id,
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=60 * 30,
            )
            logger.info(
                "Registered scheduler job id=%s category=%s time=%02d:%02d tz=%s",
                job_id,
                spec.key,
                spec.hour,
                spec.minute,
                self._timezone,
            )

    def start(self) -> None:
        if self._started:
            return
        self.register_jobs()
        self._scheduler.start()
        self._started = True
        logger.info("Scheduler started with timezone=%s", self._timezone)

    def shutdown(self) -> None:
        if not self._started:
            return
        self._scheduler.shutdown(wait=False)
        self._started = False
        logger.info("Scheduler stopped")

    def trigger_now(self, category_key: str) -> dict:
        result = self._automation_agent.run_for_category(category_key)
        return result.to_dict()

    def list_jobs(self) -> list[SchedulerJobView]:
        jobs: list[SchedulerJobView] = []
        for job in self._scheduler.get_jobs():
            next_run_time = job.next_run_time.isoformat() if job.next_run_time else ""
            jobs.append(SchedulerJobView(id=job.id, next_run_time=next_run_time))
        return jobs
