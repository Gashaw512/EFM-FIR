"""Bank business-date helpers; independent of the host operating-system timezone."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import Settings, get_settings


def business_now(settings: Settings | None = None) -> datetime:
    config = settings or get_settings()
    return datetime.now(ZoneInfo(config.business_timezone))


def business_date(settings: Settings | None = None) -> date:
    return business_now(settings).date()
