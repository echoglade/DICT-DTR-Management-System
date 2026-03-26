"""
controllers/employees_controller.py
Employees CONTROLLER
"""

from services import EmployeeService
from models import Employee
from typing import List, Tuple


class EmployeesController:
    def __init__(self):
        self._service = EmployeeService()

    def get_all(self) -> List[Employee]:
        return self._service.get_all_employees()

    def count(self, query: str = "", dept: str = "", status: str = "") -> int:
        return int(self._service.count_employees(query=query, dept=dept, status=status) or 0)

    def get_page(
        self,
        query: str = "",
        dept: str = "",
        status: str = "",
        limit: int = 25,
        offset: int = 0,
    ) -> List[Employee]:
        return self._service.get_employees_page(query=query, dept=dept, status=status, limit=limit, offset=offset)

    def register(self, employee: Employee) -> Tuple[bool, str]:
        return self._service.register_employee(employee)

    def update(self, employee: Employee, original_biometrics_id: str = None) -> Tuple[bool, str]:
        return self._service.update_employee(employee, original_biometrics_id)

    def deactivate(self, identifier: str) -> Tuple[bool, str]:
        return self._service.deactivate_employee(identifier)
