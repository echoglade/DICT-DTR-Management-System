from dataclasses import dataclass
from typing import Optional
from datetime import date


@dataclass
class Employee:
    emp_id: str
    full_name: str
    department: str
    supervisor: str
    position: str = ""
    employment_type: str = "Regular"
    date_hired: Optional[date] = None
    biometrics_id: Optional[str] = None
    status: str = "Active"  # Active | Inactive


@dataclass
class DTRRecord:
    day: int
    date_str: str  # e.g. "Wed 01"
    am_arrival: str = ""  # 12-hr format, e.g. "07:42 AM"
    am_departure: str = ""
    pm_arrival: str = ""
    pm_departure: str = ""
    late_minutes: int = 0
    undertime_minutes: int = 0
    record_type: str = "regular"  # regular | weekend | holiday | offday
    note: str = ""  # holiday note (if any)


@dataclass
class BiometricsConfig:
    ip_address: str = ""
    port: int = 0
    device_name: str = ""
    timeout_seconds: int = 5


@dataclass
class DashboardStats:
    total_employees: int = 0
    present_today: int = 0
    late_today: int = 0
    absent_today: int = 0
    attendance_rate: float = 0.0
    avg_late_minutes: float = 0.0
