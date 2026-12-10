from datetime import datetime, timedelta
from unittest import TestCase
from zoneinfo import ZoneInfo
from custom_components.huawei_ont.schedule import (
    normalize_periods,
    periods_for,
    record_restart,
    restart_due,
)

BELGRADE = ZoneInfo("Europe/Belgrade")


class RestartTests(TestCase):
    def test_saved_days_times_and_enabled_state(self):
        old = {
            "days": ["sun", "mon"],
            "restart_time": "07:00:00",
            "restart_enabled": False,
        }
        periods = periods_for(old)
        self.assertEqual(periods, [{"days": ["mon", "sun"], "time": "07:00"}])
        self.assertFalse(
            restart_due(old, {}, datetime(2026, 12, 14, 7, tzinfo=BELGRADE))
        )
        self.assertEqual(periods_for({"periods": []}), [])
        self.assertEqual(periods_for({"days": [], "restart_enabled": False}), [])

    def test_multiple_times_days_and_duplicates(self):
        active = {
            "restart_enabled": True,
            "periods": normalize_periods(
                [
                    {"days": ["mon", "wed"], "time": "04:10:00"},
                    {"days": ["mon"], "time": "20:35"},
                    {"days": ["mon"], "time": "04:10"},
                ]
            ),
        }
        monday = datetime(2026, 12, 14, 4, 10, tzinfo=BELGRADE)
        self.assertTrue(restart_due(active, {}, monday))
        data = record_restart({}, monday)
        self.assertFalse(restart_due(active, data, monday))
        self.assertFalse(restart_due(active, data, monday + timedelta(minutes=1)))
        self.assertTrue(restart_due(active, data, monday.replace(hour=20, minute=35)))
        self.assertFalse(restart_due(active, data, monday + timedelta(days=1)))
        self.assertTrue(restart_due(active, data, monday + timedelta(days=2)))

    def test_fall_back_does_not_replay_either_slot(self):
        first = datetime(2026, 10, 25, 2, 12, tzinfo=BELGRADE)
        second = first.replace(minute=42)
        active = {
            "restart_enabled": True,
            "periods": [{"days": ["sun"], "time": t} for t in ["02:12", "02:42"]],
        }
        data = {}
        for local in (first, second):
            self.assertTrue(restart_due(active, data, local))
            data = record_restart(data, local)
        for local in (first, second):
            self.assertFalse(restart_due(active, data, local.replace(fold=1)))
        self.assertTrue(restart_due(active, data, first + timedelta(days=7)))

    def test_validation(self):
        for bad in [
            None,
            {},
            [None],
            [{"days": [], "time": "06:00"}],
            [{"days": ["fri"], "time": "06:00:12"}],
            [{"days": ["tue"], "time": "24:00"}],
            [{"days": ["bogus"], "time": "07:00"}],
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                normalize_periods(bad)
