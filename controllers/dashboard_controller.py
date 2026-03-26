"""
controllers/dashboard_controller.py
Dashboard CONTROLLER — mediates between DashboardView and DashboardService.
"""

from services import DashboardService
from models import DashboardStats


class DashboardController:
    def __init__(self):
        self._service = DashboardService()

    def get_stats(self) -> DashboardStats:
        return self._service.get_stats()

    def get_monthly_attendance(self, year: int, month: int) -> list:
        return self._service.get_monthly_attendance(year, month)

    def get_monthly_metrics(self, year: int, month: int) -> dict:
        return self._service.get_monthly_metrics(year, month)

    def get_weekly_attendance(self) -> dict:
        return self._service.get_weekly_attendance()
