from datetime import date

from pydantic import Field

from .base import Model


class Period(Model):
    """Days with other working hours than usual, such as a holiday."""

    first_day: date

    last_day: date
    """The last day of the period itself, not the day after it."""

    hours_per_week: float = Field(default=0, ge=0)
    """Hours per week for this project during the period. 0 for a holiday."""

    title: str = ""
    """What the period is, such as "Summer holiday"."""


class Schedule(Model):
    """When someone works on a project, to calculate dates from hours.

    Dates are kept here because they depend on the person and the calendar. An objective
    only says how many hours it takes.
    """

    start: date
    """First day of the project."""

    hours_per_week: float = Field(gt=0, le=168)
    """Hours of focused work per week for this project only, on Monday to Friday."""

    target_end: date | None = None
    """Day on which the main objectives should be completed. None: no such wish."""

    periods: list[Period] = []
    """Holidays, breaks and weeks with other hours. They may not overlap."""
