"""
controllers/settings_controller.py
Settings CONTROLLER
"""

from datetime import date

from services import BiometricsService, HolidayService
from models import BiometricsConfig
from typing import Tuple


class SettingsController:
    def __init__(self):
        self._service = BiometricsService()
        self._holiday_service = HolidayService()

    def load_config(self) -> BiometricsConfig:
        return self._service.load_config()

    def save_config(self, config: BiometricsConfig) -> Tuple[bool, str]:
        return self._service.save_config(config)

    def test_connection(self, ip: str, port: int, timeout: int = 5) -> Tuple[bool, str]:
        return self._service.test_connection(ip, port, timeout=timeout)

    # ── Holidays ─────────────────────────────────────────────
    def list_holidays_for_month(self, year: int, month: int) -> dict[date, str]:
        return self._holiday_service.list_month(year, month)

    def upsert_holiday(self, holiday_date: date, note: str) -> None:
        self._holiday_service.upsert_holiday(holiday_date, note)

    def delete_holiday(self, holiday_date: date) -> None:
        self._holiday_service.delete_holiday(holiday_date)
