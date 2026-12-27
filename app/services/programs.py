"""Multi-week programs built from routines."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from ..models import Plan, Program, ProgramDay, Workout
from .training import NotFoundError, ValidationError

UNSET = object()

WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DEFAULT_WEEKDAYS = {
    1: [0],
    2: [0, 3],
    3: [0, 2, 4],
    4: [0, 1, 3, 4],
    5: [0, 1, 2, 3, 4],
    6: [0, 1, 2, 3, 4, 5],
    7: [0, 1, 2, 3, 4, 5, 6],
}


def default_schedule_days(days_per_week):
    return list(DEFAULT_WEEKDAYS.get(int(days_per_week), list(range(int(days_per_week)))))


def clean_schedule_days(value, days_per_week):
    """Clean schedule weekdays; UNSET -> evenly spaced default, None -> legacy."""
    days_per_week = _clean_int(days_per_week, "days_per_week", 1, 7)
    if value is UNSET:
        return default_schedule_days(days_per_week)
    if value is None or value == "" or value == []:
        return None
    if isinstance(value, str):
        raw = value.replace(",", " ").split()
    elif isinstance(value, (list, tuple)):
        raw = list(value)
    else:
        raise ValidationError("schedule_days must be a list of weekdays")
    days = []
    for item in raw:
        if isinstance(item, bool):
            raise ValidationError("schedule_days must contain weekdays 0-6")
        try:
            number = int(item)
        except (TypeError, ValueError):
            raise ValidationError("schedule_days must contain weekdays 0-6")
        if number < 0 or number > 6:
            raise ValidationError("schedule_days must contain weekdays 0-6")
        days.append(number)
    days = sorted(set(days))
    if len(days) != days_per_week:
        raise ValidationError("schedule_days must contain one weekday for each day_per_week")
    return days


def _clean_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "on", "yes")
    return bool(value)


def _clean_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("date must be YYYY-MM-DD")


def _clean_name(value):
    text = str(value or "").strip()
    if not text:
        raise ValidationError("name is required")
    if len(text) > 80:
        raise ValidationError("name must be 80 characters or fewer")
    return text


def _clean_int(value, name, low, high):
    if isinstance(value, bool):
        raise ValidationError("%s must be an integer" % name)
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError("%s must be an integer" % name)
    if number < low or number > high:
        raise ValidationError("%s must be between %s and %s" % (name, low, high))
    return number


def list_programs(session):
    return session.query(Program).order_by(Program.name.asc(), Program.id.asc()).all()


def get_program(session, program_id):
    program = session.get(Program, program_id)
    if program is None:
        raise NotFoundError("program not found")
    return program


def create_program(session, name, weeks=4, days_per_week=3, goal="hypertrophy",
                   notes="", start_date=None, schedule_days=UNSET):
    clean_name = _clean_name(name)
    weeks = _clean_int(weeks, "weeks", 1, 52)
    days_per_week = _clean_int(days_per_week, "days_per_week", 1, 7)
    schedule = clean_schedule_days(schedule_days, days_per_week)
    program = Program(
        name=clean_name,
        notes=str(notes or ""),
        goal=str(goal or "hypertrophy"),
        weeks=weeks,
        days_per_week=days_per_week,
        start_date=_clean_date(start_date),
        schedule_days=schedule,
    )
    session.add(program)
    session.flush()
    for week_index in range(weeks):
        for day_index in range(days_per_week):
            program.days.append(ProgramDay(
                week_index=week_index, day_index=day_index,
                title="Week %d · Day %d" % (week_index + 1, day_index + 1)))
    session.flush()
    return program


def update_program(session, program_id, name=UNSET, notes=UNSET, goal=UNSET,
                   start_date=UNSET, weeks=UNSET, days_per_week=UNSET,
                   schedule_days=UNSET):
    program = get_program(session, program_id)
    if name is not UNSET:
        program.name = _clean_name(name)
    if notes is not UNSET:
        program.notes = str(notes or "")
    if goal is not UNSET:
        program.goal = str(goal or "hypertrophy")
    if start_date is not UNSET:
        program.start_date = _clean_date(start_date)
    new_weeks = program.weeks if weeks is UNSET else _clean_int(
        weeks, "weeks", 1, 52)
    new_days = program.days_per_week if days_per_week is UNSET else _clean_int(
        days_per_week, "days_per_week", 1, 7)
    if schedule_days is not UNSET:
        new_schedule = clean_schedule_days(schedule_days, new_days)
    elif new_days != program.days_per_week:
        if program.schedule_days is None:
            new_schedule = None
        else:
            new_schedule = clean_schedule_days(UNSET, new_days)
    else:
        new_schedule = program.schedule_days
    if new_weeks != program.weeks or new_days != program.days_per_week:
        wanted = {(w, d) for w in range(new_weeks) for d in range(new_days)}
        for day in list(program.days):
            if (day.week_index, day.day_index) not in wanted:
                program.days.remove(day)
                session.delete(day)
        existing = {(day.week_index, day.day_index) for day in program.days}
        for week_index in range(new_weeks):
            for day_index in range(new_days):
                if (week_index, day_index) not in existing:
                    program.days.append(ProgramDay(
                        week_index=week_index, day_index=day_index,
                        title="Week %d · Day %d" % (week_index + 1, day_index + 1)))
        program.weeks = new_weeks
        program.days_per_week = new_days
    program.schedule_days = new_schedule
    session.flush()
    return program


def delete_program(session, program_id):
    program = get_program(session, program_id)
    session.delete(program)
    session.flush()


def _day(program, week_index, day_index):
    for day in program.days:
        if day.week_index == week_index and day.day_index == day_index:
            return day
    return None


def set_program_day(session, program_id, week_index, day_index, plan_id=UNSET,
                    title=UNSET, override_date=UNSET, skipped=UNSET):
    program = get_program(session, program_id)
    week_index = _clean_int(week_index, "week_index", 0, program.weeks - 1)
    day_index = _clean_int(day_index, "day_index", 0, program.days_per_week - 1)
    if plan_id is not UNSET and plan_id not in (None, ""):
        try:
            plan_id = int(plan_id)
        except (TypeError, ValueError):
            raise ValidationError("plan_id must be an integer")
        if session.get(Plan, plan_id) is None:
            raise ValidationError("unknown plan: %s" % plan_id)
    elif plan_id in (None, ""):
        plan_id = None
    day = _day(program, week_index, day_index)
    if day is None:
        day = ProgramDay(week_index=week_index, day_index=day_index, title="")
        program.days.append(day)
    if plan_id is not UNSET:
        day.plan_id = plan_id
    if title is not UNSET and title is not None:
        day.title = str(title or "")[:80]
    if override_date is not UNSET:
        day.override_date = _clean_date(override_date)
    if skipped is not UNSET:
        day.skipped = _clean_bool(skipped)
    session.flush()
    return day


def scheduled_date(program, week_index, day_index):
    day = _day(program, week_index, day_index)
    if day is not None and day.override_date is not None:
        return day.override_date
    if program.start_date is None:
        return None
    schedule = program.schedule_days
    if not schedule:
        return program.start_date + timedelta(days=week_index * 7 + day_index)
    if day_index >= len(schedule):
        return None
    monday = program.start_date - timedelta(days=program.start_date.weekday())
    return monday + timedelta(days=week_index * 7 + int(schedule[day_index]))


def program_progress(session, program, today=None):
    today = today or date.today()
    if isinstance(today, datetime):
        today = today.date()
    if not isinstance(today, date):
        today = _clean_date(today)
    finished = (session.query(Workout)
                .filter(Workout.finished_at.is_not(None))
                .all())
    entries = []
    for week_index in range(program.weeks):
        for day_index in range(program.days_per_week):
            day = _day(program, week_index, day_index)
            scheduled = scheduled_date(program, week_index, day_index)
            completed = False
            if day is not None and day.id is not None:
                completed = any(w.program_day_id == day.id for w in finished)
            if not completed and scheduled is not None and day is not None:
                matching = [w for w in finished if w.started_at.date() == scheduled]
                if day.plan_id is not None:
                    matching = [w for w in matching if w.plan_id == day.plan_id]
                completed = bool(matching)
            skipped = bool(day.skipped) if day is not None else False
            entries.append({
                "day_id": day.id if day is not None else None,
                "week_index": week_index,
                "day_index": day_index,
                "title": day.title if day else "",
                "plan_id": day.plan_id if day else None,
                "scheduled_date": scheduled.isoformat() if scheduled else None,
                "override_date": day.override_date.isoformat()
                if day is not None and day.override_date else None,
                "skipped": skipped,
                "completed": completed,
                "is_today": scheduled == today,
            })
    return {
        "program_id": program.id,
        "program_name": program.name,
        "start_date": program.start_date.isoformat() if program.start_date else None,
        "weeks": program.weeks,
        "days_per_week": program.days_per_week,
        "schedule_days": program.schedule_days,
        "entries": entries,
        "completed": sum(1 for entry in entries if entry["completed"]),
        "total": len(entries),
    }


def today_schedule(session, today=None, catalogue=None):
    today = today or date.today()
    if isinstance(today, datetime):
        today = today.date()
    results = []
    for program in list_programs(session):
        progress = program_progress(session, program, today=today)
        for entry in progress["entries"]:
            if entry["is_today"] and entry["plan_id"] is not None:
                plan = session.get(Plan, entry["plan_id"])
                results.append({
                    "program_id": program.id,
                    "program_name": program.name,
                    "day_id": entry.get("day_id"),
                    "week_index": entry["week_index"],
                    "day_index": entry["day_index"],
                    "title": entry["title"],
                    "plan_id": entry["plan_id"],
                    "plan_name": plan.name if plan else None,
                    "scheduled_date": entry["scheduled_date"],
                    "completed": entry["completed"],
                    "skipped": entry.get("skipped", False),
                })
    return results


def program_to_dict(session, program, catalogue=None, today=None):
    progress = program_progress(session, program, today=today)
    plans = {}
    from ..models import Plan as PlanModel

    for day in program.days:
        if day.plan_id and day.plan_id not in plans:
            plan = session.get(PlanModel, day.plan_id)
            plans[day.plan_id] = plan.name if plan else None
    return {
        "id": program.id,
        "name": program.name,
        "notes": program.notes,
        "goal": program.goal,
        "weeks": program.weeks,
        "days_per_week": program.days_per_week,
        "start_date": program.start_date.isoformat() if program.start_date else None,
        "schedule_days": program.schedule_days,
        "created_at": program.created_at.isoformat(timespec="seconds") + "Z"
        if program.created_at else None,
        "days": [
            {
                "id": day.id,
                "week_index": day.week_index,
                "day_index": day.day_index,
                "title": day.title,
                "plan_id": day.plan_id,
                "plan_name": plans.get(day.plan_id),
                "override_date": day.override_date.isoformat()
                if day.override_date else None,
                "skipped": bool(day.skipped),
                "scheduled_date": programs_date(program, day.week_index, day.day_index),
            }
            for day in sorted(program.days,
                              key=lambda d: (d.week_index, d.day_index))
        ],
        "progress": progress,
    }


def programs_date(program, week_index, day_index):
    value = scheduled_date(program, week_index, day_index)
    return value.isoformat() if value else None
