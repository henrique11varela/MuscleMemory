"""Persisted user settings (units, theme, rest defaults, goals, plates)."""

from __future__ import annotations

import json
import math

from ..models import Setting

DEFAULT_SETTINGS = {
    "units": "kg",
    "theme": "system",
    "default_rest_seconds": 90,
    "auto_start_rest": False,
    "sound": True,
    "vibration": True,
    "weekly_goal": 4,
    "week_start": "monday",
    "bar_weight": 20.0,
    "plates": [25.0, 20.0, 15.0, 10.0, 5.0, 2.5, 1.25],
    "onboarding_done": False,
}

KG_PER_LB = 0.45359237


class SettingsError(ValueError):
    pass


def _clean_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "on", "yes")
    return bool(value)


def _clean_int(value, name, low, high):
    if isinstance(value, bool):
        raise SettingsError("%s must be an integer" % name)
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise SettingsError("%s must be an integer" % name)
    if number < low or number > high:
        raise SettingsError("%s must be between %s and %s" % (name, low, high))
    return number


def _clean_plates(value):
    if isinstance(value, str):
        value = [part.strip() for part in value.replace("x", ",").split(",")]
    if not isinstance(value, (list, tuple)):
        raise SettingsError("plates must be a list of numbers")
    plates = []
    for item in value:
        if item == "":
            continue
        try:
            number = float(item)
        except (TypeError, ValueError):
            raise SettingsError("plates must be numbers")
        if math.isnan(number) or number <= 0:
            raise SettingsError("plates must be positive numbers")
        plates.append(number)
    return sorted(plates, reverse=True)


def clean_setting(key, value):
    if key not in DEFAULT_SETTINGS:
        raise SettingsError("unknown setting: %s" % key)
    if key == "units":
        units = str(value).strip().lower()
        if units != "kg":
            raise SettingsError("units must be kg (metric only)")
        return "kg"
    if key == "theme":
        theme = str(value).strip().lower()
        if theme not in ("system", "light", "dark"):
            raise SettingsError("theme must be system, light or dark")
        return theme
    if key == "default_rest_seconds":
        return _clean_int(value, key, 0, 3600)
    if key in ("auto_start_rest", "sound", "vibration", "onboarding_done"):
        return _clean_bool(value)
    if key == "weekly_goal":
        return _clean_int(value, key, 1, 14)
    if key == "week_start":
        day = str(value).strip().lower()
        if day not in ("monday", "sunday"):
            raise SettingsError("week_start must be monday or sunday")
        return day
    if key == "bar_weight":
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise SettingsError("bar_weight must be a number")
        if math.isnan(number) or number < 0 or number > 100:
            raise SettingsError("bar_weight must be between 0 and 100")
        return round(number, 3)
    if key == "plates":
        return _clean_plates(value)
    return value


def get_settings(session):
    result = dict(DEFAULT_SETTINGS)
    for row in session.query(Setting).all():
        if row.key in DEFAULT_SETTINGS:
            try:
                result[row.key] = json.loads(row.value)
            except (TypeError, ValueError):
                pass
    # metric-only app: ignore legacy lb setting
    result["units"] = "kg"
    return result


def update_settings(session, **changes):
    for key, value in changes.items():
        if value is None and key not in ("units", "theme"):
            continue
        cleaned = clean_setting(key, value)
        row = session.query(Setting).filter(Setting.key == key).first()
        payload = json.dumps(cleaned)
        if row is None:
            session.add(Setting(key=key, value=payload))
        else:
            row.value = payload
    session.flush()
    return get_settings(session)


def _require_kg(units):
    if units is None:
        return
    if str(units).strip().lower() != "kg":
        raise SettingsError("units must be kg (metric only)")


def to_kg(value, units="kg"):
    _require_kg(units)
    if value is None:
        return None
    return float(value)


def from_kg(value, units="kg"):
    _require_kg(units)
    if value is None:
        return None
    return float(value)


def display_weight(value, units="kg"):
    if value is None:
        return ""
    number = from_kg(value, units)
    rounded = round(number, 2)
    if float(rounded).is_integer():
        return str(int(rounded))
    return str(rounded)


def parse_weight_input(raw, units="kg"):
    if raw is None or str(raw).strip() == "":
        return None
    try:
        number = float(str(raw).strip())
    except ValueError:
        raise SettingsError("weight must be a number")
    if number < 0:
        raise SettingsError("weight cannot be negative")
    return to_kg(number, units)
