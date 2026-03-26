from __future__ import annotations

from datetime import date
from typing import List, Optional

from dao import (
    EmployeeDAO,
    DTRDAO,
    HolidayDAO,
    BiometricsConfigDAO,
    DashboardDAO,
    MySQLEmployeeDAO,
    MySQLDTRDAO,
    MySQLHolidayDAO,
    FileHolidayDAO,
    MySQLDashboardDAO,
    InMemoryDTRDAO,
    InMemoryBiometricsConfigDAO,
    FileBiometricsConfigDAO,
    InMemoryDashboardDAO,
)
from models import Employee, DTRRecord, BiometricsConfig, DashboardStats


class EmployeeService:
    def __init__(self, dao: EmployeeDAO = None):
        self._dao = dao or MySQLEmployeeDAO()

    def get_all_employees(self) -> List[Employee]:
        return self._dao.get_all()

    def count_employees(self, query: str = "", dept: str = "", status: str = "") -> int:
        return int(self._dao.count(query=query, department=dept, status=status) or 0)

    def get_employees_page(
        self,
        query: str = "",
        dept: str = "",
        status: str = "",
        limit: int = 25,
        offset: int = 0,
    ) -> List[Employee]:
        return self._dao.get_page(query=query, department=dept, status=status, limit=limit, offset=offset)

    def get_employee(self, emp_id: str) -> Optional[Employee]:
        return self._dao.get_by_id(emp_id)

    def register_employee(self, employee: Employee) -> tuple[bool, str]:
        if not employee.emp_id or not employee.full_name:
            return False, "Employee ID and Full Name are required."
        existing = self._dao.get_by_id(employee.emp_id)
        if existing:
            return False, f"Employee ID '{employee.emp_id}' already exists."
        self._dao.save(employee)
        return True, "Employee registered successfully."

    def update_employee(self, employee: Employee, original_biometrics_id: Optional[str] = None) -> tuple[bool, str]:
        if not employee.emp_id and not employee.biometrics_id and not original_biometrics_id:
            return False, "Employee identifier is required."
        ok = self._dao.update_employee(employee, original_biometrics_id)
        if not ok:
            return False, "Failed to update employee."
        return True, "Employee updated successfully."

    def deactivate_employee(self, identifier: str) -> tuple[bool, str]:
        emp = self._dao.get_by_id(identifier)
        if not emp:
            return False, "Employee not found."
        new_status = "Inactive" if str(emp.status).strip().lower() == "active" else "Active"
        target_id = emp.biometrics_id or identifier
        ok = self._dao.update_status(target_id, new_status)
        if not ok:
            return False, "Failed to update employee status."
        label = emp.full_name or emp.emp_id or target_id
        return True, f"{label} status changed to {new_status}."

    def get_selector_items(self) -> List[tuple[str, str]]:
        employees = self._dao.get_all()
        return [(e.emp_id, f"{e.full_name} - {e.emp_id}") for e in employees]


class DTRService:
    def __init__(self, dao: DTRDAO = None, holiday_service=None):
        self._dao = dao or MySQLDTRDAO()
        # Holidays are an overlay: records come from attendance logs, but holiday metadata
        # comes from a separate calendar store (local file by default).
        self._holiday_service = holiday_service or HolidayService()

    @staticmethod
    def _has_punch_log(record: DTRRecord) -> bool:
        return any(
            (value or "").strip()
            for value in [record.am_arrival, record.am_departure, record.pm_arrival, record.pm_departure]
        )

    def get_monthly_records(
        self, emp_id: str, year: int, month: int, period: str = "full"
    ) -> List[DTRRecord]:
        records = self._dao.get_monthly_records(emp_id, year, month)

        # Overlay holiday info for the month.
        try:
            holidays = self._holiday_service.list_month(year, month) or {}
        except Exception:
            holidays = {}
        if holidays:
            by_day = {int(d.day): (note or "").strip() for d, note in holidays.items()}
            for r in records:
                note = by_day.get(int(r.day))
                if note is None:
                    continue
                r.record_type = "holiday"
                r.note = note

        if period == "1-15":
            return [r for r in records if r.day <= 15]
        if period == "16-31":
            return [r for r in records if r.day >= 16]
        return records

    def compute_summary(self, records: List[DTRRecord]) -> dict:
        worked = sum(1 for r in records if r.record_type == "regular" and self._has_punch_log(r))
        late = sum(1 for r in records if r.record_type == "regular" and self._has_punch_log(r) and r.late_minutes > 0)
        undertime_days = sum(
            1 for r in records if r.record_type == "regular" and self._has_punch_log(r) and r.undertime_minutes > 0
        )
        total_late_min = sum(
            r.late_minutes for r in records if r.record_type == "regular" and self._has_punch_log(r)
        )
        total_undertime_min = sum(
            r.undertime_minutes for r in records if r.record_type == "regular" and self._has_punch_log(r)
        )
        return {
            "days_worked": worked,
            "days_late": late,
            "days_with_undertime": undertime_days,
            "total_late_minutes": total_late_min,
            "total_undertime_minutes": total_undertime_min,
        }

    def get_available_months(self, emp_id: str, limit: int = 24) -> List[tuple[int, int]]:
        months = self._dao.get_available_months(emp_id, limit=limit)
        if months:
            return months
        today = date.today()
        return [(today.year, today.month)]


class BiometricsService:
    def __init__(self, dao: BiometricsConfigDAO = None):
        self._dao = dao or FileBiometricsConfigDAO()

    def load_config(self) -> BiometricsConfig:
        return self._dao.load()

    def save_config(self, config: BiometricsConfig) -> tuple[bool, str]:
        if not config.ip_address:
            return False, "IP Address is required."
        if not isinstance(config.port, int) or config.port <= 0:
            return False, "Port must be a valid number greater than 0."
        self._dao.save(config)
        return True, "Configuration saved."

    def test_connection(self, ip: str, port: int, timeout: int = 5) -> tuple[bool, str]:
        if not ip:
            return False, "IP Address is required."
        if not isinstance(port, int) or port <= 0:
            return False, "Enter a valid port number."

        try:
            # pyzk installs as package name `pyzk`, but imports as `zk`.
            from zk import ZK  # type: ignore
        except Exception:
            return (
                False,
                "pyzk is not installed. Install it with: pip install pyzk",
            )

        def _attempt(force_udp: bool) -> tuple[bool, str]:
            proto = "UDP" if force_udp else "TCP"
            zk = ZK(
                ip,
                port=port,
                timeout=int(timeout),
                password=0,
                force_udp=force_udp,
                ommit_ping=False,
            )
            conn = zk.connect()
            try:
                # Fetch a tiny piece of info to confirm the session is usable.
                serial = None
                try:
                    serial = conn.get_serialnumber()
                except Exception:
                    serial = None

                if serial:
                    return True, f"Connected successfully to {ip}:{port} via {proto} (SN: {serial})"
                return True, f"Connected successfully to {ip}:{port} via {proto}"
            finally:
                try:
                    conn.disconnect()
                except Exception:
                    pass

        try:
            return _attempt(force_udp=False)
        except Exception as e_tcp:
            tcp_msg = str(e_tcp).strip() or e_tcp.__class__.__name__
            # Many ZKTeco devices commonly speak on UDP/4370. If TCP times out/fails, retry UDP.
            try:
                return _attempt(force_udp=True)
            except Exception as e_udp:
                udp_msg = str(e_udp).strip() or e_udp.__class__.__name__
                if tcp_msg == udp_msg:
                    return False, f"Failed to connect to {ip}:{port} - {tcp_msg}"
                return (
                    False,
                    f"Failed to connect to {ip}:{port}.\n"
                    f"TCP error: {tcp_msg}\n"
                    f"UDP error: {udp_msg}",
                )


class DashboardService:
    def __init__(self, dao: DashboardDAO = None):
        self._dao = dao or MySQLDashboardDAO()

    def get_stats(self) -> DashboardStats:
        return self._dao.get_stats()

    def get_monthly_attendance(self, year: int, month: int) -> List:
        return self._dao.get_monthly_attendance(year, month)

    def get_monthly_metrics(self, year: int, month: int) -> dict:
        return self._dao.get_monthly_metrics(year, month)

    def get_weekly_attendance(self) -> dict:
        return self._dao.get_weekly_attendance()


class HolidayService:
    def __init__(self, dao: HolidayDAO = None):
        # Local JSON by default (no database dependency for calendar configuration).
        self._dao = dao or FileHolidayDAO()

    def list_month(self, year: int, month: int) -> dict[date, str]:
        return self._dao.list_month(year, month)

    def upsert_holiday(self, holiday_date: date, note: str) -> None:
        self._dao.upsert(holiday_date, note)

    def delete_holiday(self, holiday_date: date) -> None:
        self._dao.delete(holiday_date)
