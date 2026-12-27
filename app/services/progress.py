"""Progress aggregates: overview stats, calendar, charts, muscles and PRs."""

from __future__ import annotations

import calendar as pycalendar
from collections import defaultdict, OrderedDict
from datetime import date, datetime, timedelta

from . import training
from .settings import get_settings

RANGES = {"1m": 30, "3m": 90, "6m": 180, "1y": 365, "all": None}
CHART_METRICS = ("1rm", "max_weight", "volume", "reps", "sets", "duration", "distance")


def _today(value=None):
    if value is None:
        return date.today()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def _week_start(day, week_start="monday"):
    offset = day.weekday()  # Monday = 0
    if week_start == "sunday":
        offset = (day.weekday() + 1) % 7
    return day - timedelta(days=offset)


def _completed_rows(session, start_date=None, end_date=None):
    query = (session.query(training.WorkoutSet)
             .join(training.WorkoutExercise,
                   training.WorkoutSet.workout_exercise_id == training.WorkoutExercise.id)
             .join(training.Workout,
                   training.WorkoutExercise.workout_id == training.Workout.id)
             .filter(training.Workout.finished_at.is_not(None))
             .filter(training.WorkoutSet.completed.is_(True))
             .filter(training.WorkoutSet.set_type != "warmup"))
    rows = query.all()
    if start_date is not None:
        rows = [r for r in rows if r.exercise.workout.started_at.date() >= start_date]
    if end_date is not None:
        rows = [r for r in rows if r.exercise.workout.started_at.date() <= end_date]
    return rows


def _workouts_finished(session):
    return training.finished_workouts(session)


def _volume(rows):
    return sum((r.weight or 0) * (r.reps or 0) for r in rows)


def overview(session, today=None, settings=None, days=90, catalogue=None):
    settings = settings or get_settings(session)
    today = _today(today)
    try:
        days = int(days)
    except (TypeError, ValueError):
        raise training.ValidationError("days must be an integer")
    if days < 1 or days > 3650:
        raise training.ValidationError("days must be between 1 and 3650")
    workouts = _workouts_finished(session)
    rows = _completed_rows(session)
    total_duration = sum(training.workout_stats(row)["duration_seconds"] or 0
                         for row in workouts)
    week_start = _week_start(today, settings.get("week_start", "monday"))
    next_week = week_start + timedelta(days=7)
    this_rows = [r for r in rows
                 if week_start <= r.exercise.workout.started_at.date() < next_week]
    last_start = week_start - timedelta(days=7)
    last_rows = [r for r in rows
                 if last_start <= r.exercise.workout.started_at.date() < week_start]
    this_workouts = [w for w in workouts
                     if week_start <= w.started_at.date() < next_week]
    last_workouts = [w for w in workouts
                     if last_start <= w.started_at.date() < week_start]

    week_days = {_week_start(w.started_at.date(), settings.get("week_start", "monday"))
                 for w in workouts}
    cursor = week_start if week_start in week_days else week_start - timedelta(days=7)
    streak = 0
    while cursor in week_days:
        streak += 1
        cursor -= timedelta(days=7)

    goal = int(settings.get("weekly_goal", 4) or 4)

    period_start = today - timedelta(days=days - 1)
    period_rows = [r for r in rows
                   if period_start <= r.exercise.workout.started_at.date() <= today]
    period_workouts = [w for w in workouts
                       if period_start <= w.started_at.date() <= today]
    by_exercise = defaultdict(lambda: {"sets": 0, "volume": 0.0})
    for row in period_rows:
        entry = by_exercise[row.exercise.exercise_id]
        entry["sets"] += 1
        entry["volume"] += (row.weight or 0) * (row.reps or 0)
    most_trained = []
    for exercise_id, values in by_exercise.items():
        info = catalogue.get(exercise_id) if catalogue else None
        most_trained.append({
            "exercise_id": exercise_id,
            "name": (info or {}).get("name", exercise_id.replace("_", " ").title()),
            "sets": values["sets"],
            "volume": round(values["volume"], 1),
        })
    most_trained.sort(key=lambda item: (-item["sets"], -item["volume"], item["exercise_id"]))
    period_durations = [training.workout_stats(w)["duration_seconds"] or 0
                        for w in period_workouts]
    average_duration = (round(sum(period_durations) / len(period_durations))
                        if period_durations else None)
    frequency_per_week = round(len(period_workouts) / (days / 7.0), 2) if days else 0.0
    return {
        "period_days": days,
        "most_trained": most_trained[:8],
        "average_duration_seconds": average_duration,
        "frequency_per_week": frequency_per_week,
        "workouts": len(workouts),
        "sets": len(rows),
        "volume": _volume(rows),
        "duration_seconds": total_duration,
        "week_start": week_start.isoformat(),
        "weekly_workouts": len(this_workouts),
        "weekly_goal": goal,
        "weekly_progress": min(1.0, len(this_workouts) / goal) if goal else 0,
        "last_week_workouts": len(last_workouts),
        "this_week_volume": _volume(this_rows),
        "last_week_volume": _volume(last_rows),
        "streak_weeks": streak,
        "latest_weight_kg": _latest_weight(session),
    }


def _latest_weight(session):
    from ..models import Measurement

    row = (session.query(Measurement)
           .filter(Measurement.weight_kg.is_not(None))
           .order_by(Measurement.date.desc(), Measurement.id.desc()).first())
    return row.weight_kg if row else None


def calendar_month(session, year, month, today=None):
    rows = _completed_rows(session)
    workouts = _workouts_finished(session)
    first_weekday, month_days = pycalendar.monthrange(year, month)
    by_date = defaultdict(list)
    volume_by_workout = defaultdict(float)
    for row in rows:
        volume_by_workout[row.exercise.workout_id] += (row.weight or 0) * (row.reps or 0)
    for workout in workouts:
        day = workout.started_at.date()
        if day.year == year and day.month == month:
            by_date[day.isoformat()].append({
                "id": workout.id,
                "name": workout.name,
                "volume": round(volume_by_workout.get(workout.id, 0), 1),
            })
    from . import programs as programs_service
    from ..models import Plan
    planned_by_date = defaultdict(list)
    today_day = _today(today) if today is not None else date.today()
    for program in programs_service.list_programs(session):
        state = programs_service.program_progress(session, program, today=today_day)
        for entry in state["entries"]:
            if entry["plan_id"] is None or not entry["scheduled_date"]:
                continue
            try:
                day = date.fromisoformat(entry["scheduled_date"])
            except ValueError:
                continue
            if day.year == year and day.month == month:
                plan = session.get(Plan, entry["plan_id"])
                planned_by_date[day.isoformat()].append({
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
                    "skipped": entry["skipped"],
                    "is_today": entry["is_today"],
                })
    days = []
    for day_number in range(1, month_days + 1):
        iso = date(year, month, day_number).isoformat()
        entries = by_date.get(iso, [])
        total = sum(item["volume"] for item in entries)
        days.append({"date": iso, "day": day_number, "workouts": entries,
                     "planned": planned_by_date.get(iso, []),
                     "volume": round(total, 1)})
    return {
        "year": year,
        "month": month,
        "first_weekday": first_weekday,  # Monday = 0
        "month_days": month_days,
        "days": days,
    }


def muscle_distribution(session, catalogue, days=None, today=None):
    today = _today(today)
    start = today - timedelta(days=days) if days else None
    rows = _completed_rows(session, start_date=start, end_date=today)
    stats = defaultdict(lambda: {"sets": 0, "volume": 0.0})
    for row in rows:
        entry = catalogue.get(row.exercise.exercise_id) if catalogue else None
        muscles = (entry or {}).get("primaryMuscles") or []
        volume = (row.weight or 0) * (row.reps or 0)
        for muscle in muscles:
            stats[muscle]["sets"] += 1
            stats[muscle]["volume"] += volume
    result = [
        {"muscle": muscle, "sets": values["sets"], "volume": round(values["volume"], 1)}
        for muscle, values in stats.items()
    ]
    result.sort(key=lambda item: (-item["sets"], item["muscle"]))
    return result


def exercise_chart(session, exercise_id, metric="1rm", range_key="all", today=None):
    if metric not in CHART_METRICS:
        raise training.ValidationError("unknown chart metric: %s" % metric)
    if range_key not in RANGES:
        raise training.ValidationError("unknown chart range: %s" % range_key)
    today = _today(today)
    start = today - timedelta(days=RANGES[range_key]) if RANGES[range_key] else None
    rows = [row for row in _completed_rows(session, start_date=start, end_date=today)
            if row.exercise.exercise_id == exercise_id]
    grouped = OrderedDict()
    for row in rows:
        day = row.exercise.workout.started_at.date().isoformat()
        grouped.setdefault(day, []).append(row)

    def metric_value(items):
        if metric == "1rm":
            values = [training_epley(row.weight, row.reps) for row in items
                      if row.weight is not None and row.weight > 0 and row.reps]
            return round(max(values), 1) if values else None
        if metric == "max_weight":
            values = [row.weight for row in items if row.weight is not None]
            return round(max(values), 2) if values else None
        if metric == "volume":
            return round(sum((row.weight or 0) * (row.reps or 0) for row in items), 1)
        if metric == "reps":
            return sum(row.reps or 0 for row in items)
        if metric == "sets":
            return len(items)
        if metric == "duration":
            return sum(row.duration_seconds or 0 for row in items)
        if metric == "distance":
            return round(sum(row.distance_m or 0 for row in items), 1)
        return None

    series = []
    for day, items in grouped.items():
        value = metric_value(items)
        if value is not None:
            series.append({"date": day, "value": value})
    return {"exercise_id": exercise_id, "metric": metric, "range": range_key,
            "points": series}


def training_epley(weight, reps):
    if weight is None or reps is None:
        return 0
    return float(weight) * (1 + float(reps) / 30.0)


def _pr_summary(rows):
    weights = [r.weight for r in rows if r.weight is not None]
    reps = [r.reps for r in rows if r.reps is not None]
    one_rms = [training_epley(r.weight, r.reps) for r in rows
               if r.weight is not None and r.weight > 0 and r.reps]
    durations = [r.duration_seconds for r in rows if r.duration_seconds is not None]
    distances = [r.distance_m for r in rows if r.distance_m is not None]
    set_volumes = [float(r.weight) * int(r.reps) for r in rows
                   if r.weight is not None and r.reps is not None]
    return {
        "heaviest_weight": max(weights) if weights else None,
        "best_reps": max(reps) if reps else None,
        "best_1rm": round(max(one_rms), 1) if one_rms else None,
        "best_set_volume": round(max(set_volumes), 1) if set_volumes else None,
        "best_duration_seconds": max(durations) if durations else None,
        "best_distance_m": max(distances) if distances else None,
    }


def personal_records(session, catalogue=None):
    rows = _completed_rows(session)
    by_exercise = defaultdict(list)
    for row in rows:
        by_exercise[row.exercise.exercise_id].append(row)
    records = []
    for exercise_id in sorted(by_exercise):
        summary = _pr_summary(by_exercise[exercise_id])
        entry = catalogue.get(exercise_id) if catalogue else None
        records.append({
            "exercise_id": exercise_id,
            "name": (entry or {}).get("name", exercise_id.replace("_", " ").title()),
            **summary,
        })
    return records


def workout_prs(session, workout_id):
    workout = training.get_workout(session, workout_id)
    if workout.finished_at is None:
        return []
    results = []
    for exercise in training._sorted_exercises(workout):
        current_rows = [row for row in training._sorted_sets(exercise)
                        if row.completed and row.set_type != "warmup"]
        if not current_rows:
            continue
        prior_rows = training._completed_exercise_rows(
            session, exercise.exercise_id, exclude_workout_id=workout.id)
        current = _pr_summary(current_rows)
        prior = _pr_summary(prior_rows)
        for key in ("heaviest_weight", "best_reps", "best_1rm", "best_set_volume",
                    "best_duration_seconds", "best_distance_m"):
            value = current[key]
            previous = prior[key]
            if value is None:
                continue
            if previous is None or value > previous:
                results.append({
                    "exercise_id": exercise.exercise_id,
                    "type": key,
                    "value": value,
                    "previous": previous,
                })
    return results


def weekly_series(session, weeks=12, today=None, settings=None):
    settings = settings or get_settings(session)
    today = _today(today)
    week_start = _week_start(today, settings.get("week_start", "monday"))
    workouts = _workouts_finished(session)
    rows = _completed_rows(session)
    buckets = OrderedDict()
    for offset in range(weeks - 1, -1, -1):
        start = week_start - timedelta(days=7 * offset)
        buckets[start] = {"week_start": start.isoformat(), "workouts": 0, "volume": 0.0}
    for workout in workouts:
        start = _week_start(workout.started_at.date(),
                            settings.get("week_start", "monday"))
        if start in buckets:
            buckets[start]["workouts"] += 1
    for row in rows:
        start = _week_start(row.exercise.workout.started_at.date(),
                            settings.get("week_start", "monday"))
        if start in buckets:
            buckets[start]["volume"] += (row.weight or 0) * (row.reps or 0)
    return list(buckets.values())
