import unittest
from datetime import datetime

from dao import MySQLDTRDAO
from models import DTRRecord
from services import DTRService


class TestDtrSchedule(unittest.TestCase):
    def setUp(self):
        self.dao = MySQLDTRDAO()

    def test_regular_day_requires_ten_working_hours_excluding_lunch(self):
        logs = [
            datetime(2026, 3, 23, 7, 0),
            datetime(2026, 3, 23, 12, 0),
            datetime(2026, 3, 23, 13, 0),
            datetime(2026, 3, 23, 18, 0),
        ]

        record = self.dao._day_record(23, 2026, 3, logs)

        self.assertEqual("regular", record.record_type)
        self.assertEqual(0, record.late_minutes)
        self.assertEqual(0, record.undertime_minutes)

    def test_time_in_after_eight_counts_as_late_and_undertime(self):
        logs = [
            datetime(2026, 3, 24, 8, 1),
            datetime(2026, 3, 24, 12, 0),
            datetime(2026, 3, 24, 13, 0),
            datetime(2026, 3, 24, 19, 1),
        ]

        record = self.dao._day_record(24, 2026, 3, logs)

        self.assertEqual(1, record.late_minutes)
        self.assertEqual(1, record.undertime_minutes)

    def test_time_in_before_seven_is_floored_to_seven(self):
        logs = [
            datetime(2026, 3, 25, 6, 30),
            datetime(2026, 3, 25, 12, 0),
            datetime(2026, 3, 25, 13, 0),
            datetime(2026, 3, 25, 18, 0),
        ]

        record = self.dao._day_record(25, 2026, 3, logs)

        self.assertEqual("07:00 AM", record.am_arrival)
        self.assertEqual(0, record.undertime_minutes)

    def test_friday_is_rendered_as_offday(self):
        record = self.dao._day_record(27, 2026, 3, [])

        self.assertEqual("offday", record.record_type)
        self.assertEqual("Friday Off", record.note)

    def test_summary_tracks_late_and_total_undertime_separately(self):
        service = DTRService(dao=self.dao)
        records = [
            DTRRecord(day=1, date_str="Mon 01", late_minutes=1, undertime_minutes=1, record_type="regular", am_arrival="08:01 AM"),
            DTRRecord(day=2, date_str="Tue 02", undertime_minutes=30, record_type="regular", am_arrival="07:00 AM"),
            DTRRecord(day=3, date_str="Fri 03", record_type="offday"),
        ]

        summary = service.compute_summary(records)

        self.assertEqual(2, summary["days_worked"])
        self.assertEqual(1, summary["days_late"])
        self.assertEqual(2, summary["days_with_undertime"])
        self.assertEqual(1, summary["total_late_minutes"])
        self.assertEqual(31, summary["total_undertime_minutes"])


if __name__ == "__main__":
    unittest.main()
