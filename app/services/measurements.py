"""Body weight and measurements log."""

from __future__ import annotations

from datetime import date, datetime

from ..models import Measurement
from .training import NotFoundError, TrainingError, ValidationError

MEASUREMENT_FIELDS = (
    "weight_kg", "body_fat_pct", "neck", "shoulders", "chest", "waist", "hips",
    "biceps_l", "biceps_r", "forearms_l", "forearms_r", "thighs_l", "thighs_r",
    "calves_l", "calves_r",
)

UNSET = object()

MEASUREMENT_LABELS = {
    "weight_kg": "Body weight",
    "body_fat_pct": "Body fat %",
    "neck": "Neck",
    "shoulders": "Shoulders",
    "chest": "Chest",
    "waist": "Waist",
    "hips": "Hips",
    "biceps_l": "Biceps L",
    "biceps_r": "Biceps R",
    "forearms_l": "Forearms L",
    "forearms_r": "Forearms R",
    "thighs_l": "Thighs L",
    "thighs_r": "Thighs R",
    "calves_l": "Calves L",
    "calves_r": "Calves R",
}


def metric_label(metric):
    return MEASUREMENT_LABELS.get(metric, metric.replace("_", " ").title())


def metric_unit(metric):
    if metric == "weight_kg":
        return "kg"
    if metric == "body_fat_pct":
        return "%"
    return "cm"


def _clean_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None or str(value).strip() == "":
        raise ValidationError("date is required (YYYY-MM-DD)")
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("date must be YYYY-MM-DD")


def _clean_number(value, name, low=0.0, high=None):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("%s must be a number" % name)
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError("%s must be a number" % name)
    if number != number or number < low or (high is not None and number > high):
        raise ValidationError("%s is out of range" % name)
    return number


def list_measurements(session, limit=None):
    query = session.query(Measurement).order_by(Measurement.date.desc(),
                                               Measurement.id.desc())
    if limit:
        query = query.limit(limit)
    return query.all()


def get_measurement(session, measurement_id):
    row = session.get(Measurement, measurement_id)
    if row is None:
        raise NotFoundError("measurement not found")
    return row


def create_measurement(session, date_value, client_id=None, **fields):
    client = str(client_id).strip() if client_id else None
    if client:
        existing = session.query(Measurement).filter(
            Measurement.client_id == client).first()
        if existing is not None:
            return existing
    row = Measurement(date=_clean_date(date_value), client_id=client,
                      note=str(fields.pop("note", "") or ""))
    for name in MEASUREMENT_FIELDS:
        value = fields.get(name, None)
        if value is None or value == "":
            setattr(row, name, None)
            continue
        if name == "body_fat_pct":
            setattr(row, name, _clean_number(value, name, 0.0, 100.0))
        elif name == "weight_kg":
            setattr(row, name, _clean_number(value, name, 0.0, 1000.0))
        else:
            setattr(row, name, _clean_number(value, name, 0.0, 1000.0))
    session.add(row)
    session.flush()
    return row


def update_measurement(session, measurement_id, date=UNSET, note=UNSET, **fields):
    row = get_measurement(session, measurement_id)
    if date is not UNSET:
        row.date = _clean_date(date)
    if note is not UNSET:
        row.note = str(note or "")
    for name in MEASUREMENT_FIELDS:
        if name not in fields:
            continue
        value = fields[name]
        if value is None or value == "":
            setattr(row, name, None)
        elif name == "body_fat_pct":
            setattr(row, name, _clean_number(value, name, 0.0, 100.0))
        else:
            setattr(row, name, _clean_number(value, name, 0.0, 1000.0))
    session.flush()
    return row


def delete_measurement(session, measurement_id):
    row = get_measurement(session, measurement_id)
    session.delete(row)
    session.flush()


def measurement_to_dict(row):
    payload = {"id": row.id, "date": row.date.isoformat(), "note": row.note}
    for name in MEASUREMENT_FIELDS:
        payload[name] = getattr(row, name)
    return payload


def series(session, metric="weight_kg"):
    if metric not in MEASUREMENT_FIELDS:
        raise ValidationError("unknown measurement metric: %s" % metric)
    rows = [row for row in list_measurements(session)
            if getattr(row, metric) is not None]
    rows.sort(key=lambda row: (row.date, row.id))
    return [{"date": row.date.isoformat(), "value": getattr(row, metric)}
            for row in rows]


def latest(session):
    rows = list_measurements(session, limit=1)
    return rows[0] if rows else None
