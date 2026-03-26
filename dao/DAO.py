from __future__ import annotations

from abc import ABC, abstractmethod
import calendar
import json
import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, List, Optional

from mysql.connector import Error

from database.DB_connection import get_connection
from models import Employee, DTRRecord, BiometricsConfig, DashboardStats

_POLICY_SCHEDULED_WORKDAYS = frozenset({0, 1, 2, 3})
_POLICY_FRIDAY_OFFDAY = 4
_POLICY_EARLIEST_CHECK_IN = time(7, 0)
_POLICY_LATE_CUTOFF = time(8, 0)
_POLICY_DAILY_REQUIRED_MINUTES = 10 * 60
_POLICY_OFFDAY_NOTES = {
    _POLICY_FRIDAY_OFFDAY: "Friday Off",
}


def _is_scheduled_workday(target_date: date) -> bool:
    return target_date.weekday() in _POLICY_SCHEDULED_WORKDAYS


def _late_cutoff_for_date(target_date: date) -> Optional[time]:
    return _POLICY_LATE_CUTOFF if _is_scheduled_workday(target_date) else None


def _record_type_for_date(target_date: date) -> str:
    weekday = target_date.weekday()
    if weekday >= 5:
        return "weekend"
    if weekday == _POLICY_FRIDAY_OFFDAY:
        return "offday"
    return "regular"


class EmployeeDAO(ABC):
    @abstractmethod
    def get_all(self) -> List[Employee]:
        ...

    @abstractmethod
    def get_by_id(self, identifier: str) -> Optional[Employee]:
        ...

    @abstractmethod
    def save(self, employee: Employee) -> None:
        ...

    @abstractmethod
    def update_employee(self, employee: Employee, original_biometrics_id: Optional[str] = None) -> bool:
        ...

    @abstractmethod
    def update_status(self, identifier: str, status: str) -> bool:
        ...

    # Pagination helpers (non-abstract so existing DAO implementations keep working).
    # MySQLEmployeeDAO overrides these with fast LIMIT/OFFSET queries.
    def count(self, query: str = "", department: str = "", status: str = "") -> int:
        q = (query or "").strip().lower()
        dept = (department or "").strip()
        st = (status or "").strip()

        items = self.get_all() or []
        def _match(e: Employee) -> bool:
            if q:
                hay = f"{e.full_name} {e.emp_id} {e.biometrics_id or ''}".lower()
                if q not in hay:
                    return False
            if dept and dept != "All Departments" and (e.department or "") != dept:
                return False
            if st and st != "All Status" and (e.status or "") != st:
                return False
            return True

        return sum(1 for e in items if _match(e))

    def get_page(
        self,
        query: str = "",
        department: str = "",
        status: str = "",
        limit: int = 25,
        offset: int = 0,
    ) -> List[Employee]:
        q = (query or "").strip().lower()
        dept = (department or "").strip()
        st = (status or "").strip()
        limit = max(1, int(limit))
        offset = max(0, int(offset))

        items = self.get_all() or []
        filtered: list[Employee] = []
        for e in items:
            if q:
                hay = f"{e.full_name} {e.emp_id} {e.biometrics_id or ''}".lower()
                if q not in hay:
                    continue
            if dept and dept != "All Departments" and (e.department or "") != dept:
                continue
            if st and st != "All Status" and (e.status or "") != st:
                continue
            filtered.append(e)

        return filtered[offset : offset + limit]


class DTRDAO(ABC):
    @abstractmethod
    def get_monthly_records(self, emp_id: str, year: int, month: int) -> List[DTRRecord]:
        ...

    @abstractmethod
    def get_available_months(self, emp_id: str, limit: int = 24) -> List[tuple[int, int]]:
        ...


class HolidayDAO(ABC):
    @abstractmethod
    def list_month(self, year: int, month: int) -> dict[date, str]:
        ...

    @abstractmethod
    def upsert(self, holiday_date: date, note: str) -> None:
        ...

    @abstractmethod
    def delete(self, holiday_date: date) -> None:
        ...


class BiometricsConfigDAO(ABC):
    @abstractmethod
    def load(self) -> BiometricsConfig:
        ...

    @abstractmethod
    def save(self, config: BiometricsConfig) -> None:
        ...


class DashboardDAO(ABC):
    @abstractmethod
    def get_stats(self) -> DashboardStats:
        ...

    @abstractmethod
    def get_monthly_attendance(self, year: int, month: int) -> List[int]:
        ...

    @abstractmethod
    def get_monthly_metrics(self, year: int, month: int) -> dict:
        """
        Daily month series:
          - labels: list[str] (day numbers)
          - present: list[int]
          - late: list[int]
          - absent: list[int]
        """
        ...

    @abstractmethod
    def get_weekly_attendance(self) -> dict:
        ...


class MySQLDashboardDAO(DashboardDAO):
    _USERS_TABLE = "zk_users"
    _BIOMETRICS_CANDIDATES = ("biometrics_id", "badgenumber", "pin")
    _STATUS_CANDIDATES = ("status", "is_active", "active", "isactive", "enabled", "enable")
    _ATTENDANCE_TABLE_CANDIDATES = ("attendance_logs", "attendance_log", "punch_logs", "punch_log")
    _ATTENDANCE_TIME_CANDIDATES = ("attendance_time", "punch_time", "timestamp", "date_time")
    _ATTENDANCE_BIO_CANDIDATES = ("biometrics_id", "badgenumber", "pin")

    def _normalize(self, value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    def _get_columns_map(self, cursor, table_name: str) -> dict[str, str]:
        cursor.execute(f"SHOW COLUMNS FROM `{table_name}`")
        return {str(r[0]).lower(): str(r[0]) for r in cursor.fetchall()}

    def _resolve_column(self, columns_map: dict[str, str], candidates: tuple[str, ...]) -> Optional[str]:
        for candidate in candidates:
            if candidate in columns_map:
                return columns_map[candidate]
        return None

    def _resolve_existing_table(self, cursor, candidates: tuple[str, ...]) -> Optional[str]:
        for table in candidates:
            cursor.execute("SHOW TABLES LIKE %s", (table,))
            if cursor.fetchone():
                return table
        return None

    def _late_cutoff(self, target_date: date) -> Optional[time]:
        return _late_cutoff_for_date(target_date)

    def _extract_datetime(self, value: Any) -> Optional[datetime]:
        if isinstance(value, datetime):
            return value
        if isinstance(value, date):
            return datetime.combine(value, time.min)
        return None

    def _load_active_biometrics(self, connection) -> tuple[list[str], int]:
        cursor = None
        try:
            cursor = connection.cursor()
            columns_map = self._get_columns_map(cursor, self._USERS_TABLE)
            bio_col = self._resolve_column(columns_map, self._BIOMETRICS_CANDIDATES)
            status_col = self._resolve_column(columns_map, self._STATUS_CANDIDATES)
            if not bio_col:
                return [], 0

            query = f"SELECT `{bio_col}` AS bio_id"
            if status_col:
                query += f", `{status_col}` AS user_status"
            query += f" FROM `{self._USERS_TABLE}`"

            dict_cursor = connection.cursor(dictionary=True)
            try:
                dict_cursor.execute(query)
                rows = dict_cursor.fetchall() or []
            finally:
                dict_cursor.close()

            active_ids: list[str] = []
            for row in rows:
                bio_id = self._normalize(row.get("bio_id"))
                if not bio_id:
                    continue

                if not status_col:
                    active_ids.append(bio_id)
                    continue

                raw_status = row.get("user_status")
                is_active = True
                if isinstance(raw_status, (int, bool)):
                    is_active = bool(raw_status)
                elif raw_status is not None:
                    status_text = self._normalize(raw_status).lower()
                    if status_text in {"inactive", "disabled", "0", "false", "no"}:
                        is_active = False

                if is_active:
                    active_ids.append(bio_id)

            return active_ids, len(active_ids)
        except Error:
            return [], 0
        finally:
            if cursor is not None:
                cursor.close()

    def _load_daily_first_logs(
        self,
        connection,
        attendance_table: str,
        time_col: str,
        bio_col: str,
        target_date: date,
    ) -> dict[str, datetime]:
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                f"""
                SELECT `{bio_col}` AS bio_id, MIN(`{time_col}`) AS first_log
                FROM `{attendance_table}`
                WHERE DATE(`{time_col}`) = %s
                GROUP BY `{bio_col}`
                """,
                (target_date,),
            )
            rows = cursor.fetchall() or []
            out: dict[str, datetime] = {}
            for row in rows:
                bio_id = self._normalize(row.get("bio_id"))
                first_log = self._extract_datetime(row.get("first_log"))
                if bio_id and first_log:
                    out[bio_id] = first_log
            return out
        except Error:
            return {}
        finally:
            if cursor is not None:
                cursor.close()

    def _resolve_attendance_meta(self, connection) -> tuple[Optional[str], Optional[str], Optional[str]]:
        meta_cursor = None
        try:
            meta_cursor = connection.cursor()
            attendance_table = self._resolve_existing_table(meta_cursor, self._ATTENDANCE_TABLE_CANDIDATES)
            if not attendance_table:
                return None, None, None
            columns_map = self._get_columns_map(meta_cursor, attendance_table)
            time_col = self._resolve_column(columns_map, self._ATTENDANCE_TIME_CANDIDATES)
            bio_col = self._resolve_column(columns_map, self._ATTENDANCE_BIO_CANDIDATES)
            return attendance_table, time_col, bio_col
        except Error:
            return None, None, None
        finally:
            if meta_cursor is not None:
                meta_cursor.close()

    def get_stats(self) -> DashboardStats:
        connection = None
        try:
            connection = get_connection()
            active_ids, total_employees = self._load_active_biometrics(connection)
            if total_employees == 0:
                return DashboardStats()

            attendance_table, time_col, bio_col = self._resolve_attendance_meta(connection)
            if not attendance_table or not time_col or not bio_col:
                return DashboardStats(total_employees=total_employees, absent_today=total_employees)

            today = date.today()
            first_logs = self._load_daily_first_logs(connection, attendance_table, time_col, bio_col, today)
            present_today = 0
            late_today = 0
            late_minutes_total = 0
            cutoff = self._late_cutoff(today)
            is_workday = _is_scheduled_workday(today)

            for bio_id in active_ids:
                first_log = first_logs.get(bio_id)
                if not first_log:
                    continue
                present_today += 1
                if cutoff:
                    actual_time = first_log.time()
                    actual_minutes = actual_time.hour * 60 + actual_time.minute
                    cutoff_minutes = cutoff.hour * 60 + cutoff.minute
                    minutes_late = max(0, actual_minutes - cutoff_minutes)
                    if minutes_late > 0:
                        late_today += 1
                        late_minutes_total += minutes_late

            absent_today = max(0, total_employees - present_today) if is_workday else 0
            attendance_rate = (present_today / total_employees * 100.0) if (total_employees and is_workday) else 0.0
            avg_late_minutes = (late_minutes_total / late_today) if late_today else 0.0
            return DashboardStats(
                total_employees=total_employees,
                present_today=present_today,
                late_today=late_today,
                absent_today=absent_today,
                attendance_rate=round(attendance_rate, 1),
                avg_late_minutes=round(avg_late_minutes, 1),
            )
        except Error:
            return DashboardStats()
        finally:
            if connection is not None and connection.is_connected():
                connection.close()

    def get_monthly_attendance(self, year: int, month: int) -> List[int]:
        connection = None
        try:
            connection = get_connection()
            attendance_table, time_col, bio_col = self._resolve_attendance_meta(connection)
            if not attendance_table or not time_col or not bio_col:
                return []

            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    f"""
                    SELECT DAY(`{time_col}`) AS day_num, COUNT(DISTINCT `{bio_col}`) AS present_count
                    FROM `{attendance_table}`
                    WHERE YEAR(`{time_col}`) = %s
                      AND MONTH(`{time_col}`) = %s
                    GROUP BY DAY(`{time_col}`)
                    ORDER BY day_num ASC
                    """,
                    (year, month),
                )
                rows = cursor.fetchall() or []
            finally:
                cursor.close()

            days_in_month = calendar.monthrange(year, month)[1]
            totals = [0] * days_in_month
            for row in rows:
                day_num = int(row.get("day_num") or 0)
                if 1 <= day_num <= days_in_month:
                    totals[day_num - 1] = int(row.get("present_count") or 0)
            return totals
        except Error:
            return []
        finally:
            if connection is not None and connection.is_connected():
                connection.close()

    def get_monthly_metrics(self, year: int, month: int) -> dict:
        """
        Monthly series used by the dashboard multi-line chart.
        """
        days_in_month = calendar.monthrange(int(year), int(month))[1]
        labels = [str(i) for i in range(1, days_in_month + 1)]
        # Use None for future dates in the current month so the chart won't
        # "pre-fill" absent counts for days that haven't happened yet.
        present: list[Optional[int]] = [None] * days_in_month
        late: list[Optional[int]] = [None] * days_in_month
        absent: list[Optional[int]] = [None] * days_in_month

        connection = None
        try:
            connection = get_connection()
            active_ids, total_employees = self._load_active_biometrics(connection)

            attendance_table, time_col, bio_col = self._resolve_attendance_meta(connection)
            if not attendance_table or not time_col or not bio_col:
                # Still return a correctly-sized series, but don't pre-fill future days.
                today = date.today()
                limit_day = 0
                if int(year) < today.year or (int(year) == today.year and int(month) < today.month):
                    limit_day = days_in_month
                elif int(year) == today.year and int(month) == today.month:
                    limit_day = min(days_in_month, today.day)
                for d in range(1, limit_day + 1):
                    target_date = date(int(year), int(month), d)
                    present[d - 1] = 0
                    late[d - 1] = 0
                    absent[d - 1] = int(total_employees) if (total_employees and _is_scheduled_workday(target_date)) else 0
                return {"labels": labels, "present": present, "late": late, "absent": absent}

            month_start = date(int(year), int(month), 1)
            month_end = date(int(year), int(month), days_in_month)

            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    f"""
                    SELECT DATE(`{time_col}`) AS day_date,
                           `{bio_col}` AS bio_id,
                           MIN(`{time_col}`) AS first_log
                    FROM `{attendance_table}`
                    WHERE DATE(`{time_col}`) >= %s
                      AND DATE(`{time_col}`) <= %s
                    GROUP BY DATE(`{time_col}`), `{bio_col}`
                    """,
                    (month_start, month_end),
                )
                rows = cursor.fetchall() or []
            finally:
                cursor.close()

            # If there is no roster table, fall back to a universe derived from attendance logs.
            active_lookup: Optional[set[str]] = set(active_ids) if active_ids else None
            if not total_employees:
                cursor2 = connection.cursor()
                try:
                    cursor2.execute(
                        f"""
                        SELECT COUNT(DISTINCT `{bio_col}`) AS cnt
                        FROM `{attendance_table}`
                        WHERE DATE(`{time_col}`) >= %s
                          AND DATE(`{time_col}`) <= %s
                        """,
                        (month_start, month_end),
                    )
                    total_employees = int(cursor2.fetchone()[0] or 0)
                finally:
                    cursor2.close()

            grouped: dict[date, list[tuple[str, datetime]]] = {}
            for row in rows:
                day_date = row.get("day_date")
                if isinstance(day_date, datetime):
                    day_date = day_date.date()
                if not isinstance(day_date, date):
                    continue
                bio_id = self._normalize(row.get("bio_id"))
                first_log = self._extract_datetime(row.get("first_log"))
                if not bio_id or not first_log:
                    continue
                if active_lookup is not None and bio_id not in active_lookup:
                    continue
                grouped.setdefault(day_date, []).append((bio_id, first_log))

            today = date.today()
            if int(year) < today.year or (int(year) == today.year and int(month) < today.month):
                limit_day = days_in_month
            elif int(year) == today.year and int(month) == today.month:
                limit_day = min(days_in_month, today.day)
            else:
                # Future month: don't plot anything yet.
                limit_day = 0

            for d in range(1, limit_day + 1):
                target_date = date(int(year), int(month), d)
                day_logs = grouped.get(target_date, [])
                day_present_ids = {bio_id for bio_id, _ in day_logs}
                present[d - 1] = len(day_present_ids)
                late[d - 1] = 0
                if not _is_scheduled_workday(target_date):
                    absent[d - 1] = 0
                    continue

                absent[d - 1] = max(0, int(total_employees) - present[d - 1]) if total_employees else 0

                cutoff = self._late_cutoff(target_date)
                if cutoff and day_logs:
                    cutoff_minutes = cutoff.hour * 60 + cutoff.minute
                    for _, first_log in day_logs:
                        first_time = first_log.time()
                        first_minutes = first_time.hour * 60 + first_time.minute
                        if first_minutes > cutoff_minutes:
                            late[d - 1] += 1

            return {"labels": labels, "present": present, "late": late, "absent": absent}
        except Error:
            return {"labels": labels, "present": present, "late": late, "absent": absent}
        finally:
            if connection is not None and connection.is_connected():
                connection.close()

    def get_weekly_attendance(self) -> dict:
        labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        present = [0] * 7
        absent = [0] * 7
        late = [0] * 7

        connection = None
        try:
            connection = get_connection()
            active_ids, total_employees = self._load_active_biometrics(connection)
            if total_employees == 0:
                return {"labels": labels, "present": present, "absent": absent, "late": late}

            attendance_table, time_col, bio_col = self._resolve_attendance_meta(connection)
            if not attendance_table or not time_col or not bio_col:
                for idx in range(7):
                    target_date = date.today() - timedelta(days=date.today().weekday()) + timedelta(days=idx)
                    absent[idx] = total_employees if _is_scheduled_workday(target_date) else 0
                return {"labels": labels, "present": present, "absent": absent, "late": late}

            today = date.today()
            week_start = today - timedelta(days=today.weekday())

            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    f"""
                    SELECT DATE(`{time_col}`) AS day_date, `{bio_col}` AS bio_id, MIN(`{time_col}`) AS first_log
                    FROM `{attendance_table}`
                    WHERE DATE(`{time_col}`) >= %s
                      AND DATE(`{time_col}`) <= %s
                    GROUP BY DATE(`{time_col}`), `{bio_col}`
                    """,
                    (week_start, week_start + timedelta(days=6)),
                )
                rows = cursor.fetchall() or []
            finally:
                cursor.close()

            active_lookup = set(active_ids)
            grouped: dict[date, list[tuple[str, datetime]]] = {}
            for row in rows:
                day_date = row.get("day_date")
                if isinstance(day_date, datetime):
                    day_date = day_date.date()
                if not isinstance(day_date, date):
                    continue
                bio_id = self._normalize(row.get("bio_id"))
                first_log = self._extract_datetime(row.get("first_log"))
                if not bio_id or not first_log or bio_id not in active_lookup:
                    continue
                grouped.setdefault(day_date, []).append((bio_id, first_log))

            for idx in range(7):
                target_date = week_start + timedelta(days=idx)
                # Do not record "absent in advance" for future dates in the current week.
                if target_date > today:
                    present[idx] = 0
                    absent[idx] = 0
                    late[idx] = 0
                    continue
                day_logs = grouped.get(target_date, [])
                day_present_ids = {bio_id for bio_id, _ in day_logs}
                present[idx] = len(day_present_ids)
                if not _is_scheduled_workday(target_date):
                    absent[idx] = 0
                    late[idx] = 0
                    continue

                absent[idx] = max(0, total_employees - present[idx])

                cutoff = self._late_cutoff(target_date)
                if cutoff and day_logs:
                    cutoff_minutes = cutoff.hour * 60 + cutoff.minute
                    for _, first_log in day_logs:
                        first_time = first_log.time()
                        first_minutes = first_time.hour * 60 + first_time.minute
                        if first_minutes > cutoff_minutes:
                            late[idx] += 1

            return {"labels": labels, "present": present, "absent": absent, "late": late}
        except Error:
            return {"labels": labels, "present": present, "absent": absent, "late": late}
        finally:
            if connection is not None and connection.is_connected():
                connection.close()


class MySQLEmployeeDAO(EmployeeDAO):
    """Employee DAO backed by MySQL `zk_users` table."""

    _BIOMETRICS_CANDIDATES = ("biometrics_id", "badgenumber", "pin")
    _EMPLOYEE_ID_CANDIDATES = ("employee_id", "emp_id", "userid", "user_id", "id", "uid")
    _STATUS_CANDIDATES = ("status", "is_active", "active", "isactive", "enabled", "enable")
    _FULL_NAME_CANDIDATES = ("full_name", "fullname", "name", "user_name")
    _DEPARTMENT_CANDIDATES = ("department", "dept", "department_name")
    # NOTE: some existing schemas use a misspelled column `superviso_name`.
    _SUPERVISOR_CANDIDATES = ("supervisor_name", "superviso_name", "supervisor", "manager", "head")
    _STATUS_NUMERIC_NAMES = {"is_active", "active", "isactive", "enabled", "enable"}

    def __init__(self):
        # Cache resolved column names/types so paging calls stay fast.
        self._cols_cache: dict[str, Any] | None = None

    def _resolve_cols(self, connection) -> dict[str, Any]:
        if self._cols_cache is not None:
            return self._cols_cache

        cur = connection.cursor()
        try:
            cur.execute("SHOW COLUMNS FROM zk_users")
            rows = cur.fetchall() or []
        finally:
            cur.close()

        # SHOW COLUMNS: Field, Type, Null, Key, Default, Extra
        cols: dict[str, tuple[str, str]] = {
            str(r[0]).lower(): (str(r[0]), str(r[1]).lower()) for r in rows
        }

        def _pick(candidates: tuple[str, ...]) -> tuple[str | None, str]:
            for cand in candidates:
                if cand in cols:
                    return cols[cand][0], cols[cand][1]
            return None, ""

        bio_col, _ = _pick(self._BIOMETRICS_CANDIDATES)
        emp_col, _ = _pick(self._EMPLOYEE_ID_CANDIDATES)
        full_name_col, _ = _pick(self._FULL_NAME_CANDIDATES)
        dept_col, _ = _pick(self._DEPARTMENT_CANDIDATES)
        super_col, _ = _pick(self._SUPERVISOR_CANDIDATES)
        status_col, status_type = _pick(self._STATUS_CANDIDATES)

        status_is_numeric = bool(status_col and status_col.lower() in self._STATUS_NUMERIC_NAMES)
        if status_col and not status_is_numeric:
            # Some schemas store status as tinyint/bool even if the column name isn't one of the known flags.
            if any(tok in status_type for tok in ("tinyint", "int", "bit", "bool")):
                status_is_numeric = True

        self._cols_cache = {
            "bio_col": bio_col,
            "emp_col": emp_col,
            "full_name_col": full_name_col,
            "dept_col": dept_col,
            "super_col": super_col,
            "status_col": status_col,
            "status_is_numeric": status_is_numeric,
        }
        return self._cols_cache

    def _normalize(self, value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    def _pick(self, row: dict, *keys: str, default: Any = "") -> Any:
        for key in keys:
            if key in row and row[key] is not None:
                return row[key]
        return default

    def _get_columns_map(self, cursor) -> dict[str, str]:
        cursor.execute("SHOW COLUMNS FROM zk_users")
        return {str(r[0]).lower(): str(r[0]) for r in cursor.fetchall()}

    def _resolve_column(self, columns_map: dict[str, str], candidates: tuple[str, ...]) -> Optional[str]:
        for candidate in candidates:
            if candidate in columns_map:
                return columns_map[candidate]
        return None

    def _row_to_employee(self, row: dict) -> Employee:
        emp_id = self._normalize(self._pick(row, "employee_id", "emp_id", "userid", "user_id", "id", "uid"))
        full_name = self._normalize(self._pick(row, "full_name", "fullname", "name", "user_name"))
        department = self._normalize(self._pick(row, "department", "dept", "department_name"))
        supervisor = self._normalize(self._pick(row, "supervisor_name", "supervisor", "manager", "head"))
        position = self._normalize(self._pick(row, "position", "job_title", "title"))
        employment_type = self._normalize(self._pick(row, "employment_type", "emp_type", "type", default="Regular")) or "Regular"
        biometrics_id = self._normalize(self._pick(row, "biometrics_id", "badgenumber", "pin"))

        date_hired_val = self._pick(row, "date_hired", "hire_date", "date_enrolled", default=None)
        if isinstance(date_hired_val, datetime):
            parsed_hired: Optional[date] = date_hired_val.date()
        elif isinstance(date_hired_val, date):
            parsed_hired = date_hired_val
        else:
            parsed_hired = None

        status_val = self._pick(row, "status", default="")
        if isinstance(status_val, (int, bool)):
            status = "Active" if bool(status_val) else "Inactive"
        else:
            status_txt = self._normalize(status_val)
            status = status_txt if status_txt else "Active"

        return Employee(
            emp_id=emp_id,
            full_name=full_name,
            department=department,
            supervisor=supervisor,
            position=position,
            employment_type=employment_type,
            date_hired=parsed_hired,
            biometrics_id=biometrics_id or None,
            status=status,
        )

    def get_all(self) -> List[Employee]:
        connection = None
        cursor = None
        try:
            connection = get_connection()
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM zk_users")
            rows = cursor.fetchall() or []
            return [self._row_to_employee(row) for row in rows]
        except Error:
            return []
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def count(self, query: str = "", department: str = "", status: str = "") -> int:
        connection = None
        cursor = None
        try:
            connection = get_connection()
            cols = self._resolve_cols(connection)
            bio_col = cols.get("bio_col")
            emp_col = cols.get("emp_col")
            full_name_col = cols.get("full_name_col")
            dept_col = cols.get("dept_col")
            status_col = cols.get("status_col")
            status_is_numeric = bool(cols.get("status_is_numeric"))

            where: list[str] = []
            params: list[Any] = []

            q = (query or "").strip()
            if q:
                like = f"%{q}%"
                or_terms: list[str] = []
                if full_name_col:
                    or_terms.append(f"`{full_name_col}` LIKE %s")
                    params.append(like)
                if emp_col:
                    or_terms.append(f"`{emp_col}` LIKE %s")
                    params.append(like)
                if bio_col:
                    or_terms.append(f"`{bio_col}` LIKE %s")
                    params.append(like)
                if or_terms:
                    where.append("(" + " OR ".join(or_terms) + ")")

            dept = (department or "").strip()
            if dept and dept != "All Departments" and dept_col:
                where.append(f"`{dept_col}` = %s")
                params.append(dept)

            st = (status or "").strip()
            if st and st != "All Status" and status_col:
                where.append(f"`{status_col}` = %s")
                if status_is_numeric:
                    params.append(1 if st.lower() == "active" else 0)
                else:
                    params.append(st)

            sql = "SELECT COUNT(*) FROM zk_users"
            if where:
                sql += " WHERE " + " AND ".join(where)

            cursor = connection.cursor()
            cursor.execute(sql, tuple(params))
            row = cursor.fetchone()
            return int(row[0] if row else 0)
        except Error:
            return 0
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def get_page(
        self,
        query: str = "",
        department: str = "",
        status: str = "",
        limit: int = 25,
        offset: int = 0,
    ) -> List[Employee]:
        connection = None
        cursor = None
        try:
            connection = get_connection()
            cols = self._resolve_cols(connection)
            bio_col = cols.get("bio_col")
            emp_col = cols.get("emp_col")
            full_name_col = cols.get("full_name_col")
            dept_col = cols.get("dept_col")
            super_col = cols.get("super_col")
            status_col = cols.get("status_col")
            status_is_numeric = bool(cols.get("status_is_numeric"))

            select_parts: list[str] = []
            select_parts.append(f"`{emp_col}` AS employee_id" if emp_col else "'' AS employee_id")
            select_parts.append(f"`{full_name_col}` AS full_name" if full_name_col else "'' AS full_name")
            select_parts.append(f"`{dept_col}` AS department" if dept_col else "'' AS department")
            select_parts.append(f"`{super_col}` AS supervisor_name" if super_col else "'' AS supervisor_name")
            select_parts.append(f"`{status_col}` AS status" if status_col else "'' AS status")
            select_parts.append(f"`{bio_col}` AS biometrics_id" if bio_col else "'' AS biometrics_id")

            where: list[str] = []
            params: list[Any] = []

            q = (query or "").strip()
            if q:
                like = f"%{q}%"
                or_terms: list[str] = []
                if full_name_col:
                    or_terms.append(f"`{full_name_col}` LIKE %s")
                    params.append(like)
                if emp_col:
                    or_terms.append(f"`{emp_col}` LIKE %s")
                    params.append(like)
                if bio_col:
                    or_terms.append(f"`{bio_col}` LIKE %s")
                    params.append(like)
                if or_terms:
                    where.append("(" + " OR ".join(or_terms) + ")")

            dept = (department or "").strip()
            if dept and dept != "All Departments" and dept_col:
                where.append(f"`{dept_col}` = %s")
                params.append(dept)

            st = (status or "").strip()
            if st and st != "All Status" and status_col:
                where.append(f"`{status_col}` = %s")
                if status_is_numeric:
                    params.append(1 if st.lower() == "active" else 0)
                else:
                    params.append(st)

            # Ordering: prefer indexed PK/ID columns for speed.
            order_col = bio_col or emp_col or full_name_col
            if not order_col:
                return []

            limit = max(1, int(limit))
            offset = max(0, int(offset))

            sql = f"SELECT {', '.join(select_parts)} FROM zk_users"
            if where:
                sql += " WHERE " + " AND ".join(where)
            sql += f" ORDER BY `{order_col}` ASC LIMIT %s OFFSET %s"
            params.extend([limit, offset])

            cursor = connection.cursor(dictionary=True)
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall() or []
            return [self._row_to_employee(row) for row in rows]
        except Error:
            return []
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def get_by_id(self, identifier: str) -> Optional[Employee]:
        connection = None
        cursor = None
        meta_cursor = None
        try:
            connection = get_connection()
            meta_cursor = connection.cursor()
            columns_map = self._get_columns_map(meta_cursor)

            bio_col = self._resolve_column(columns_map, self._BIOMETRICS_CANDIDATES)
            emp_col = self._resolve_column(columns_map, self._EMPLOYEE_ID_CANDIDATES)
            if not bio_col and not emp_col:
                return None

            cursor = connection.cursor(dictionary=True)
            if bio_col and emp_col:
                cursor.execute(
                    f"SELECT * FROM zk_users WHERE `{bio_col}` = %s OR `{emp_col}` = %s LIMIT 1",
                    (identifier, identifier),
                )
            elif bio_col:
                cursor.execute(f"SELECT * FROM zk_users WHERE `{bio_col}` = %s LIMIT 1", (identifier,))
            else:
                cursor.execute(f"SELECT * FROM zk_users WHERE `{emp_col}` = %s LIMIT 1", (identifier,))

            row = cursor.fetchone()
            return self._row_to_employee(row) if row else None
        except Error:
            return None
        finally:
            if cursor is not None:
                cursor.close()
            if meta_cursor is not None:
                meta_cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def save(self, employee: Employee) -> None:
        return

    def update_employee(self, employee: Employee, original_biometrics_id: Optional[str] = None) -> bool:
        connection = None
        cursor = None
        meta_cursor = None
        try:
            connection = get_connection()
            meta_cursor = connection.cursor()
            columns_map = self._get_columns_map(meta_cursor)

            bio_col = self._resolve_column(columns_map, self._BIOMETRICS_CANDIDATES)
            emp_col = self._resolve_column(columns_map, self._EMPLOYEE_ID_CANDIDATES)
            full_name_col = self._resolve_column(columns_map, self._FULL_NAME_CANDIDATES)
            department_col = self._resolve_column(columns_map, self._DEPARTMENT_CANDIDATES)
            supervisor_col = self._resolve_column(columns_map, self._SUPERVISOR_CANDIDATES)

            if not bio_col and not emp_col:
                return False

            assignments = []
            params: list[Any] = []

            if emp_col:
                assignments.append(f"`{emp_col}` = %s")
                params.append(employee.emp_id)
            if full_name_col:
                assignments.append(f"`{full_name_col}` = %s")
                params.append(employee.full_name)
            if department_col:
                assignments.append(f"`{department_col}` = %s")
                params.append(employee.department)
            if supervisor_col:
                assignments.append(f"`{supervisor_col}` = %s")
                params.append(employee.supervisor)
            if bio_col:
                assignments.append(f"`{bio_col}` = %s")
                params.append(employee.biometrics_id or "")

            if not assignments:
                return False

            where_col = bio_col if bio_col else emp_col
            where_val = original_biometrics_id or employee.biometrics_id if bio_col else employee.emp_id
            if not where_val:
                where_val = employee.emp_id

            params.append(where_val)
            sql = f"UPDATE zk_users SET {', '.join(assignments)} WHERE `{where_col}` = %s"

            cursor = connection.cursor()
            cursor.execute(sql, tuple(params))
            connection.commit()
            return True
        except Error:
            return False
        finally:
            if cursor is not None:
                cursor.close()
            if meta_cursor is not None:
                meta_cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def update_status(self, identifier: str, status: str) -> bool:
        connection = None
        cursor = None
        meta_cursor = None
        try:
            connection = get_connection()
            meta_cursor = connection.cursor()
            columns_map = self._get_columns_map(meta_cursor)

            bio_col = self._resolve_column(columns_map, self._BIOMETRICS_CANDIDATES)
            emp_col = self._resolve_column(columns_map, self._EMPLOYEE_ID_CANDIDATES)
            status_col = self._resolve_column(columns_map, self._STATUS_CANDIDATES)
            if not status_col or (not bio_col and not emp_col):
                return False

            where_col = bio_col if bio_col else emp_col
            raw_status_value: Any = status
            if status_col.lower() in {"is_active", "active", "isactive", "enabled", "enable"}:
                raw_status_value = 1 if status.lower() == "active" else 0

            cursor = connection.cursor()
            cursor.execute(
                f"UPDATE zk_users SET `{status_col}` = %s WHERE `{where_col}` = %s",
                (raw_status_value, identifier),
            )
            connection.commit()
            return True
        except Error:
            return False
        finally:
            if cursor is not None:
                cursor.close()
            if meta_cursor is not None:
                meta_cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()


class MySQLDTRDAO(DTRDAO):
    """DTR DAO backed by MySQL `attendance_logs` + `zk_users` tables."""

    _BIOMETRICS_CANDIDATES = ("biometrics_id", "badgenumber", "pin")
    _EMPLOYEE_ID_CANDIDATES = ("employee_id", "emp_id", "userid", "user_id", "id", "uid")
    _ATTENDANCE_TABLE_CANDIDATES = ("attendance_logs", "attendance_log", "punch_logs", "punch_log")
    _TIME_CANDIDATES = ("attendance_time", "punch_time", "timestamp", "date_time")
    _USER_BIO_CANDIDATES = ("biometrics_id", "badgenumber", "pin")

    _AM_START = time(0, 0)
    _AM_END = time(11, 59, 59)
    _PM_START = time(13, 0)
    _NOON_EXIT = time(12, 0)
    _PM_DEFAULT_ARRIVAL = time(13, 0)
    _EARLIEST_CHECK_IN = _POLICY_EARLIEST_CHECK_IN
    _LATE_CUTOFF = _POLICY_LATE_CUTOFF
    _DAILY_REQUIRED_MINUTES = _POLICY_DAILY_REQUIRED_MINUTES
    # Prefer the legacy table name because it's what existing installs already have.
    _HOLIDAYS_TABLE_CANDIDATES = ("calendar_holidays")

    def _fetch_holidays_by_day(self, connection, year: int, month: int) -> dict[int, str]:
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            holidays_table = None
            for candidate in self._HOLIDAYS_TABLE_CANDIDATES:
                cursor.execute("SHOW TABLES LIKE %s", (candidate,))
                if cursor.fetchone():
                    holidays_table = candidate
                    break
            if not holidays_table:
                return {}
            cursor.execute(
                f"""
                SELECT holiday_date, note
                FROM `{holidays_table}`
                WHERE YEAR(holiday_date) = %s AND MONTH(holiday_date) = %s
                """,
                (int(year), int(month)),
            )
            rows = cursor.fetchall() or []
            out: dict[int, str] = {}
            for r in rows:
                d = r.get("holiday_date")
                if isinstance(d, date):
                    out[int(d.day)] = str(r.get("note") or "").strip()
            return out
        except Error:
            return {}
        finally:
            if cursor is not None:
                cursor.close()

    def _normalize(self, value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    def _get_columns_map(self, cursor, table_name: str) -> dict[str, str]:
        cursor.execute(f"SHOW COLUMNS FROM `{table_name}`")
        return {str(r[0]).lower(): str(r[0]) for r in cursor.fetchall()}

    def _resolve_column(self, columns_map: dict[str, str], candidates: tuple[str, ...]) -> Optional[str]:
        for candidate in candidates:
            if candidate in columns_map:
                return columns_map[candidate]
        return None

    def _resolve_existing_table(self, cursor, candidates: tuple[str, ...]) -> Optional[str]:
        for table in candidates:
            cursor.execute("SHOW TABLES LIKE %s", (table,))
            if cursor.fetchone():
                return table
        return None

    def _resolve_biometrics_id(self, connection, emp_id: str) -> str:
        cursor = None
        try:
            cursor = connection.cursor()
            user_columns = self._get_columns_map(cursor, "zk_users")
            bio_col = self._resolve_column(user_columns, self._BIOMETRICS_CANDIDATES)
            emp_col = self._resolve_column(user_columns, self._EMPLOYEE_ID_CANDIDATES)
            if not bio_col:
                return ""

            dict_cursor = connection.cursor(dictionary=True)
            try:
                if bio_col and emp_col:
                    dict_cursor.execute(
                        f"SELECT `{bio_col}` FROM `zk_users` WHERE `{emp_col}` = %s OR `{bio_col}` = %s LIMIT 1",
                        (emp_id, emp_id),
                    )
                else:
                    dict_cursor.execute(f"SELECT `{bio_col}` FROM `zk_users` WHERE `{bio_col}` = %s LIMIT 1", (emp_id,))
                row = dict_cursor.fetchone()
                if not row:
                    return ""
                return self._normalize(row.get(bio_col))
            finally:
                dict_cursor.close()
        except Error:
            return ""
        finally:
            if cursor is not None:
                cursor.close()

    def _to_12h(self, dt_val: Optional[datetime]) -> str:
        if not dt_val:
            return ""
        return dt_val.strftime("%I:%M %p")

    def _time_to_12h(self, t_val: Optional[time]) -> str:
        if not t_val:
            return ""
        return datetime.combine(date.today(), t_val).strftime("%I:%M %p")

    def _minutes_late(self, actual_dt: Optional[datetime], expected_t: time) -> int:
        if not actual_dt:
            return 0
        actual_t = actual_dt.time()
        actual_min = actual_t.hour * 60 + actual_t.minute
        expected_min = expected_t.hour * 60 + expected_t.minute
        return max(0, actual_min - expected_min)

    def _minutes_between(self, start_dt: Optional[datetime], end_dt: Optional[datetime]) -> int:
        if not start_dt or not end_dt:
            return 0
        if end_dt <= start_dt:
            return 0
        return int((end_dt - start_dt).total_seconds() // 60)

    def _late_cutoff_for_day(self, day_date: date) -> Optional[time]:
        return _late_cutoff_for_date(day_date)

    def _normalize_check_in_floor(self, dt_val: Optional[datetime]) -> Optional[datetime]:
        if not dt_val:
            return None
        floor_dt = datetime.combine(dt_val.date(), self._EARLIEST_CHECK_IN)
        return floor_dt if dt_val < floor_dt else dt_val

    def _worked_minutes(
        self,
        am_arrival: Optional[datetime],
        am_departure: Optional[datetime],
        pm_arrival: Optional[datetime],
        pm_departure: Optional[datetime],
    ) -> int:
        worked_am = self._minutes_between(am_arrival, am_departure)
        worked_pm = self._minutes_between(pm_arrival, pm_departure)
        return worked_am + worked_pm

    def _minutes_undertime(self, actual_dt: Optional[datetime], expected_t: time) -> int:
        if not actual_dt:
            return 0
        actual_t = actual_dt.time()
        actual_min = actual_t.hour * 60 + actual_t.minute
        expected_min = expected_t.hour * 60 + expected_t.minute
        return max(0, expected_min - actual_min)

    def _day_record(
        self, day: int, year: int, month: int, day_logs: list[datetime]
    ) -> DTRRecord:
        day_date = date(year, month, day)
        date_label = day_date.strftime("%a %d")
        record_type = _record_type_for_date(day_date)
        if record_type != "regular":
            return DTRRecord(
                day=day,
                date_str=date_label,
                record_type=record_type,
                note=_POLICY_OFFDAY_NOTES.get(day_date.weekday(), ""),
            )

        am_logs = [dt for dt in day_logs if self._AM_START <= dt.time() <= self._AM_END]
        pm_logs = [dt for dt in day_logs if dt.time() >= self._PM_START]

        am_arrival = am_logs[0] if am_logs else None
        am_departure = am_logs[-1] if len(am_logs) > 1 else None
        pm_arrival = pm_logs[0] if pm_logs else None
        pm_departure = pm_logs[-1] if len(pm_logs) > 1 else None

        # Two-punch fallback rule:
        # morning punch means noon departure is 12:00 PM;
        # single afternoon punch means 1:00 PM arrival and that punch is PM departure.
        if am_arrival and not am_departure:
            am_departure = datetime.combine(am_arrival.date(), self._NOON_EXIT)
        if len(pm_logs) == 1:
            pm_departure = pm_logs[0]
            pm_arrival = datetime.combine(pm_logs[0].date(), self._PM_DEFAULT_ARRIVAL)

        am_arrival = self._normalize_check_in_floor(am_arrival)
        if pm_arrival:
            pm_floor = datetime.combine(pm_arrival.date(), self._PM_START)
            if pm_arrival < pm_floor:
                pm_arrival = pm_floor

        late_cutoff = self._late_cutoff_for_day(day_date)
        late_minutes = self._minutes_late(am_arrival, late_cutoff) if late_cutoff else 0

        worked_minutes = self._worked_minutes(am_arrival, am_departure, pm_arrival, pm_departure)
        remaining_minutes = max(0, self._DAILY_REQUIRED_MINUTES - worked_minutes)
        has_punch_log = any([am_arrival, am_departure, pm_arrival, pm_departure])
        undertime_minutes = (late_minutes + remaining_minutes) if has_punch_log else 0

        return DTRRecord(
            day=day,
            date_str=date_label,
            am_arrival=self._to_12h(am_arrival),
            am_departure=self._to_12h(am_departure),
            pm_arrival=self._to_12h(pm_arrival),
            pm_departure=self._to_12h(pm_departure),
            late_minutes=late_minutes,
            undertime_minutes=undertime_minutes,
            record_type="regular",
        )

    def get_monthly_records(self, emp_id: str, year: int, month: int) -> List[DTRRecord]:
        connection = None
        meta_cursor = None
        data_cursor = None
        try:
            connection = get_connection()
            biometrics_id = self._resolve_biometrics_id(connection, emp_id)
            logs_by_day: dict[int, list[datetime]] = {}

            # Attendance logs are optional: if this employee has no biometrics mapping yet,
            # or the attendance table isn't present, we still generate the full month so
            # holidays/weekends can be shown in the DTR table and print/export layout.
            if biometrics_id:
                meta_cursor = connection.cursor()
                attendance_table = self._resolve_existing_table(meta_cursor, self._ATTENDANCE_TABLE_CANDIDATES)
                if attendance_table:
                    attendance_columns = self._get_columns_map(meta_cursor, attendance_table)
                    time_col = self._resolve_column(attendance_columns, self._TIME_CANDIDATES)
                    bio_col = self._resolve_column(attendance_columns, self._USER_BIO_CANDIDATES)
                    if time_col and bio_col:
                        data_cursor = connection.cursor(dictionary=True)
                        data_cursor.execute(
                            f"""
                            SELECT `{time_col}` AS attendance_time
                            FROM `{attendance_table}`
                            WHERE `{bio_col}` = %s
                              AND YEAR(`{time_col}`) = %s
                              AND MONTH(`{time_col}`) = %s
                            ORDER BY `{time_col}` ASC
                            """,
                            (biometrics_id, year, month),
                        )
                        rows = data_cursor.fetchall() or []
                        for row in rows:
                            stamp = row.get("attendance_time")
                            if isinstance(stamp, datetime):
                                logs_by_day.setdefault(stamp.day, []).append(stamp)

            holiday_notes_by_day = self._fetch_holidays_by_day(connection, year, month)

            days_in_month = calendar.monthrange(year, month)[1]
            records: list[DTRRecord] = []
            for day in range(1, days_in_month + 1):
                day_logs = logs_by_day.get(day, [])
                rec = self._day_record(day, year, month, day_logs)
                if day in holiday_notes_by_day:
                    rec.record_type = "holiday"
                    rec.note = holiday_notes_by_day.get(day, "")
                records.append(rec)
            return records
        except Error:
            return []
        finally:
            if data_cursor is not None:
                data_cursor.close()
            if meta_cursor is not None:
                meta_cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def get_available_months(self, emp_id: str, limit: int = 24) -> List[tuple[int, int]]:
        connection = None
        meta_cursor = None
        data_cursor = None
        try:
            connection = get_connection()
            biometrics_id = self._resolve_biometrics_id(connection, emp_id)
            if not biometrics_id:
                return []

            meta_cursor = connection.cursor()
            attendance_table = self._resolve_existing_table(meta_cursor, self._ATTENDANCE_TABLE_CANDIDATES)
            if not attendance_table:
                return []
            attendance_columns = self._get_columns_map(meta_cursor, attendance_table)
            time_col = self._resolve_column(attendance_columns, self._TIME_CANDIDATES)
            bio_col = self._resolve_column(attendance_columns, self._USER_BIO_CANDIDATES)
            if not time_col or not bio_col:
                return []

            data_cursor = connection.cursor()
            data_cursor.execute(
                f"""
                SELECT YEAR(`{time_col}`) AS y, MONTH(`{time_col}`) AS m
                FROM `{attendance_table}`
                WHERE `{bio_col}` = %s
                GROUP BY YEAR(`{time_col}`), MONTH(`{time_col}`)
                ORDER BY y DESC, m DESC
                LIMIT %s
                """,
                (biometrics_id, int(limit)),
            )
            rows = data_cursor.fetchall() or []
            return [(int(y), int(m)) for y, m in rows]
        except Error:
            return []
        finally:
            if data_cursor is not None:
                data_cursor.close()
            if meta_cursor is not None:
                meta_cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()


class InMemoryEmployeeDAO(EmployeeDAO):
    def __init__(self):
        self._employees: List[Employee] = []

    def get_all(self) -> List[Employee]:
        return list(self._employees)

    def get_by_id(self, identifier: str) -> Optional[Employee]:
        for e in self._employees:
            if e.biometrics_id == identifier or e.emp_id == identifier:
                return e
        return None

    def save(self, employee: Employee) -> None:
        self._employees.append(employee)

    def update_employee(self, employee: Employee, original_biometrics_id: Optional[str] = None) -> bool:
        key = original_biometrics_id or employee.biometrics_id or employee.emp_id
        for idx, existing in enumerate(self._employees):
            if existing.biometrics_id == key or existing.emp_id == key:
                self._employees[idx] = employee
                return True
        return False

    def update_status(self, identifier: str, status: str) -> bool:
        for e in self._employees:
            if e.biometrics_id == identifier or e.emp_id == identifier:
                e.status = status
                return True
        return False


class InMemoryDTRDAO(DTRDAO):
    def get_monthly_records(self, emp_id: str, year: int, month: int) -> List[DTRRecord]:
        return []

    def get_available_months(self, emp_id: str, limit: int = 24) -> List[tuple[int, int]]:
        return []


class InMemoryBiometricsConfigDAO(BiometricsConfigDAO):
    def __init__(self):
        self._config = BiometricsConfig()

    def load(self) -> BiometricsConfig:
        return self._config

    def save(self, config: BiometricsConfig) -> None:
        self._config = config


class FileBiometricsConfigDAO(BiometricsConfigDAO):
    """
    Persist biometrics config to a local JSON file under the user's profile.

    Windows default:
      %APPDATA%\\dtr_system\\biometrics_config.json

    Fallback:
      ~\\.dtr_system\\biometrics_config.json
    """

    def __init__(self, path: Optional[str] = None):
        if path:
            self._path = Path(path)
            return

        appdata = os.getenv("APPDATA")
        base = Path(appdata) if appdata else (Path.home() / ".dtr_system")
        self._path = base / "dtr_system" / "biometrics_config.json" if appdata else (base / "biometrics_config.json")

    def load(self) -> BiometricsConfig:
        try:
            if not self._path.exists():
                return BiometricsConfig()
            raw = self._path.read_text(encoding="utf-8")
            data = json.loads(raw) if raw.strip() else {}
            return BiometricsConfig(
                ip_address=str(data.get("ip_address") or ""),
                port=int(data.get("port") or 0),
                device_name=str(data.get("device_name") or ""),
                timeout_seconds=int(data.get("timeout_seconds") or 5),
            )
        except Exception:
            # Corrupt/partial config should never crash the app.
            return BiometricsConfig()

    def save(self, config: BiometricsConfig) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "ip_address": config.ip_address,
            "port": int(config.port),
            "device_name": config.device_name,
            "timeout_seconds": int(config.timeout_seconds),
        }
        self._path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


class InMemoryDashboardDAO(DashboardDAO):
    def get_stats(self) -> DashboardStats:
        return DashboardStats()

    def get_monthly_attendance(self, year: int, month: int) -> List[int]:
        return []

    def get_monthly_metrics(self, year: int, month: int) -> dict:
        try:
            days_in_month = calendar.monthrange(int(year), int(month))[1]
        except Exception:
            days_in_month = 31
        labels = [str(i) for i in range(1, days_in_month + 1)]
        return {"labels": labels, "present": [0] * days_in_month, "late": [0] * days_in_month, "absent": [0] * days_in_month}

    def get_weekly_attendance(self) -> dict:
        return {"labels": [], "present": [], "absent": [], "late": []}


class MySQLHolidayDAO(HolidayDAO):
    # Canonical table for this project (kept as legacy name to match existing DBs).
    _TABLE = "calendar_holiday"
    _ALT_TABLE = "calendar_holidays"

    def _ensure_schema(self, connection) -> None:
        cursor = None
        try:
            cursor = connection.cursor()
            # Create legacy table shape (many DBs already have this exact structure).
            cursor.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{self._TABLE}` (
                    id INT NOT NULL AUTO_INCREMENT,
                    holiday_date DATE NOT NULL,
                    note VARCHAR(255) NOT NULL DEFAULT '',
                    PRIMARY KEY (id)
                )
                """
            )
            # Ensure `note` exists (in case of older/partial schema).
            cursor.execute(f"SHOW COLUMNS FROM `{self._TABLE}` LIKE 'note'")
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE `{self._TABLE}` ADD COLUMN note VARCHAR(255) NOT NULL DEFAULT ''")

            # Ensure `holiday_date` has a UNIQUE key so upsert works without duplicates.
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = %s
                  AND INDEX_NAME = 'uq_holiday_date'
                """,
                (self._TABLE,),
            )
            if int(cursor.fetchone()[0] or 0) == 0:
                cursor.execute(f"ALTER TABLE `{self._TABLE}` ADD UNIQUE KEY uq_holiday_date (holiday_date)")

            # If the alternate table exists (newer name), migrate rows into the legacy table.
            cursor.execute("SHOW TABLES LIKE %s", (self._ALT_TABLE,))
            if cursor.fetchone():
                cursor.execute(
                    f"""
                    INSERT INTO `{self._TABLE}` (holiday_date, note)
                    SELECT holiday_date, COALESCE(note, '')
                    FROM `{self._ALT_TABLE}`
                    ON DUPLICATE KEY UPDATE note = VALUES(note)
                    """
                )

            connection.commit()
        except Error as e:
            print(f"[HOLIDAY] Failed ensuring schema `{self._TABLE}`: {e}")
        finally:
            if cursor is not None:
                cursor.close()

    def list_month(self, year: int, month: int) -> dict[date, str]:
        connection = None
        cursor = None
        try:
            connection = get_connection()
            self._ensure_schema(connection)
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                f"""
                SELECT holiday_date, note
                FROM `{self._TABLE}`
                WHERE YEAR(holiday_date) = %s AND MONTH(holiday_date) = %s
                ORDER BY holiday_date ASC
                """,
                (int(year), int(month)),
            )
            rows = cursor.fetchall() or []
            out: dict[date, str] = {}
            for r in rows:
                d = r.get("holiday_date")
                if isinstance(d, date):
                    out[d] = str(r.get("note") or "").strip()
            return out
        except Error as e:
            print(f"[HOLIDAY] Failed listing month {year:04d}-{month:02d}: {e}")
            return {}
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def upsert(self, holiday_date: date, note: str) -> None:
        connection = None
        cursor = None
        try:
            connection = get_connection()
            self._ensure_schema(connection)
            cursor = connection.cursor()
            cursor.execute(
                f"""
                INSERT INTO `{self._TABLE}` (holiday_date, note)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE note = VALUES(note)
                """,
                (holiday_date, (note or "").strip()),
            )
            connection.commit()
        except Error as e:
            print(f"[HOLIDAY] Failed upsert {holiday_date}: {e}")
            return
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

    def delete(self, holiday_date: date) -> None:
        connection = None
        cursor = None
        try:
            connection = get_connection()
            self._ensure_schema(connection)
            cursor = connection.cursor()
            cursor.execute(f"DELETE FROM `{self._TABLE}` WHERE holiday_date = %s", (holiday_date,))
            connection.commit()
        except Error as e:
            print(f"[HOLIDAY] Failed delete {holiday_date}: {e}")
            return
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()


class FileHolidayDAO(HolidayDAO):
    """
    Persist holiday calendar locally to a JSON file (no database required).

    Windows default:
      %APPDATA%\\dtr_system\\holidays.json
    """

    def __init__(self, path: Optional[str] = None):
        if path:
            self._path = Path(path)
            return
        appdata = os.getenv("APPDATA")
        base = Path(appdata) if appdata else (Path.home() / ".dtr_system")
        self._path = (base / "dtr_system" / "holidays.json") if appdata else (base / "holidays.json")

    def _load_all(self) -> dict[str, str]:
        try:
            if not self._path.exists():
                return {}
            raw = self._path.read_text(encoding="utf-8")
            data = json.loads(raw) if raw.strip() else {}
            if isinstance(data, dict):
                return {str(k): str(v or "") for k, v in data.items()}
            return {}
        except Exception:
            return {}

    def _save_all(self, payload: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    def list_month(self, year: int, month: int) -> dict[date, str]:
        data = self._load_all()
        out: dict[date, str] = {}
        for k, note in data.items():
            try:
                d = datetime.strptime(k, "%Y-%m-%d").date()
            except Exception:
                continue
            if d.year == int(year) and d.month == int(month):
                out[d] = str(note or "").strip()
        return out

    def upsert(self, holiday_date: date, note: str) -> None:
        data = self._load_all()
        data[holiday_date.strftime("%Y-%m-%d")] = (note or "").strip()
        self._save_all(data)

    def delete(self, holiday_date: date) -> None:
        data = self._load_all()
        data.pop(holiday_date.strftime("%Y-%m-%d"), None)
        self._save_all(data)
