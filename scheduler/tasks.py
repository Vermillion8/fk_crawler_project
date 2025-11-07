from apscheduler.schedulers.asyncio import AsyncIOScheduler
from crawler.scraper import run_full_crawl
from datetime import datetime, timedelta

# Create the scheduler instance that will run in the background
scheduler = AsyncIOScheduler(timezone="UTC")


def schedule_jobs():
    """
    Adds all scheduled jobs to the scheduler.
    This is called by the main API on startup.
    """
    print("Adding jobs to scheduler...")

    scheduler.add_job(
        run_full_crawl, trigger="cron", hour=2, minute=0, name="daily_book_crawl"
    )
    print("-> Daily crawl scheduled for 2:00 UTC.")

    run_time = datetime.now() + timedelta(seconds=15)
    scheduler.add_job(
        run_full_crawl,
        trigger="date",
        run_date=run_time,
        name="initial_book_crawl",
    )
    print(f"-> Initial test crawl scheduled to run at: {run_time.isoformat()}")
