"""
controllers/dtr_controller.py
DTR CONTROLLER
"""

from services import DTRService, EmployeeService
from models import DTRRecord
from typing import List


class DTRController:
    def __init__(self):
        self._dtr_service  = DTRService()
        self._emp_service  = EmployeeService()

    def get_employee_selector(self):
        return self._emp_service.get_selector_items()

    def get_records(self, emp_id: str, year: int, month: int, period: str = "full") -> List[DTRRecord]:
        return self._dtr_service.get_monthly_records(emp_id, year, month, period)

    def get_summary(self, records: List[DTRRecord]) -> dict:
        return self._dtr_service.compute_summary(records)

    def get_available_months(self, emp_id: str, limit: int = 24) -> list[tuple[int, int]]:
        return self._dtr_service.get_available_months(emp_id, limit=limit)

    def get_employee(self, emp_id: str):
        return self._emp_service.get_employee(emp_id)
