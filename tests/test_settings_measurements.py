"""Settings and body measurements services."""

from datetime import date

import pytest

from app.services import measurements, settings as settings_service
from app.services.settings import SettingsError
from app.services.training import NotFoundError, ValidationError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


def test_settings_defaults_and_update(session):
    defaults = settings_service.get_settings(session)
    assert defaults["units"] == "kg"
    assert defaults["theme"] == "system"
    assert defaults["default_rest_seconds"] == 90
    assert defaults["auto_start_rest"] is False
    assert defaults["weekly_goal"] == 4
    assert defaults["week_start"] == "monday"
    assert defaults["bar_weight"] == 20.0
    assert 25.0 in defaults["plates"]

    updated = settings_service.update_settings(
        session, theme="dark", default_rest_seconds=120,
        auto_start_rest=True, weekly_goal=5, sound=False)
    session.commit()
    saved = settings_service.get_settings(session)
    assert saved["units"] == "kg"
    assert saved["theme"] == "dark"
    assert saved["default_rest_seconds"] == 120
    assert saved["auto_start_rest"] is True
    assert saved["weekly_goal"] == 5
    assert saved["sound"] is False


def test_settings_validation(session):
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, units="lb")
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, units="stone")
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, theme="neon")
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, weekly_goal=0)
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, default_rest_seconds=-4)
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, week_start="friday")
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, plates=["a"])
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, reminder_enabled=True)
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, reminder_time="18:00")
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, unknown="x")


def test_weight_unit_conversion_helpers():
    assert settings_service.to_kg(100, "kg") == 100
    assert settings_service.to_kg(45.36) == 45.36
    assert settings_service.from_kg(45.36, "kg") == 45.36
    assert settings_service.display_weight(40.0, "kg") == "40"
    assert settings_service.display_weight(12.5, "kg") == "12.5"
    assert settings_service.parse_weight_input("", "kg") is None
    assert settings_service.parse_weight_input("100", "kg") == 100
    with pytest.raises(SettingsError):
        settings_service.parse_weight_input("-5", "kg")
    with pytest.raises(SettingsError):
        settings_service.to_kg(100, "lb")


def test_measurement_crud_and_series(session):
    row = measurements.create_measurement(
        session, "2026-12-01", weight_kg=80.5, body_fat_pct=18, chest=100,
        waist=82, note="morning")
    session.commit()
    assert row.date == date(2026, 12, 1)
    assert row.weight_kg == 80.5

    second = measurements.create_measurement(
        session, "2026-12-08", weight_kg=79.8, waist=81.5)
    session.commit()
    updated = measurements.update_measurement(session, second.id, waist=81,
                                              note="cut")
    session.commit()
    assert updated.waist == 81 and updated.note == "cut"

    rows = measurements.list_measurements(session)
    assert [r.date for r in rows] == [date(2026, 12, 8), date(2026, 12, 1)]
    series = measurements.series(session, "weight_kg")
    assert series == [{"date": "2026-12-01", "value": 80.5},
                      {"date": "2026-12-08", "value": 79.8}]
    assert measurements.latest(session).weight_kg == 79.8

    measurements.delete_measurement(session, second.id)
    session.commit()
    assert len(measurements.list_measurements(session)) == 1
    with pytest.raises(NotFoundError):
        measurements.get_measurement(session, 999)


def test_measurement_validation_and_client_id(session):
    with pytest.raises(ValidationError):
        measurements.create_measurement(session, "not-a-date", weight_kg=80)
    with pytest.raises(ValidationError):
        measurements.create_measurement(session, "2026-12-01", weight_kg=-1)
    with pytest.raises(ValidationError):
        measurements.create_measurement(session, "2026-12-01", body_fat_pct=120)
    first = measurements.create_measurement(session, "2026-12-01", weight_kg=80,
                                            client_id="abc-1")
    session.commit()
    again = measurements.create_measurement(session, "2026-12-01", weight_kg=99,
                                            client_id="abc-1")
    assert again.id == first.id
    assert again.weight_kg == 80
    with pytest.raises(ValidationError):
        measurements.series(session, "nope")
