from __future__ import annotations

import calendar
import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from controllers.settings_controller import SettingsController
from utils.widgets import card_shadow, label


class CalendarWidget(QWidget):

    holiday_toggled = Signal(int, int, int, bool)  # y, m, d, is_holiday
    month_changed = Signal(int, int)  # y, m

    def __init__(self, parent=None):
        super().__init__(parent)
        self._holidays: set[tuple[int, int, int]] = set()  # (year, month, day)
        self._today = datetime.date.today()
        self._view_date = datetime.date(self._today.year, self._today.month, 1)

        self._build_ui()
        self._render()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        hdr = QHBoxLayout()
        self._month_title = QLabel("")
        self._month_title.setObjectName("CalTitle")
        prev_btn = QPushButton("‹")
        prev_btn.setObjectName("CalNavBtn")
        prev_btn.setFixedSize(28, 28)
        prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        prev_btn.clicked.connect(self._prev_month)
        next_btn = QPushButton("›")
        next_btn.setObjectName("CalNavBtn")
        next_btn.setFixedSize(28, 28)
        next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        next_btn.clicked.connect(self._next_month)

        hdr.addWidget(self._month_title)
        hdr.addStretch()
        hdr.addWidget(prev_btn)
        hdr.addWidget(next_btn)
        layout.addLayout(hdr)

        dow_row = QGridLayout()
        dow_row.setSpacing(3)
        for col, name in enumerate(["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]):
            lbl = QLabel(name)
            lbl.setObjectName("CalDayName")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dow_row.addWidget(lbl, 0, col)
        layout.addLayout(dow_row)

        self._grid = QGridLayout()
        self._grid.setSpacing(3)
        layout.addLayout(self._grid)

        legend = QHBoxLayout()
        legend.setSpacing(14)
        for style, text in [("weekend", "Weekend"), ("holiday", "Holiday"), ("today", "Today")]:
            dot = QLabel("■")
            color = {"weekend": "#dc2626", "holiday": "#1d4ed8", "today": "#1d4ed8"}.get(style, "#94a3b8")
            dot.setStyleSheet(f"color:{color}; font-size:11px;")
            lbl = QLabel(text)
            lbl.setStyleSheet(f"color:{color}; font-size:11px;")
            legend.addWidget(dot)
            legend.addWidget(lbl)
        legend.addStretch()
        layout.addLayout(legend)

    def _render(self):
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        y, m = self._view_date.year, self._view_date.month
        months = [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ]
        self._month_title.setText(f"{months[m - 1]} {y}")

        first_dow = datetime.date(y, m, 1).weekday()  # Mon=0 … Sun=6
        first_col = (first_dow + 1) % 7  # Sun=0 … Sat=6
        days_in_month = calendar.monthrange(y, m)[1]

        row, col = 0, first_col
        for d in range(1, days_in_month + 1):
            date_val = datetime.date(y, m, d)
            is_weekend = date_val.weekday() >= 5
            is_holiday = (y, m, d) in self._holidays
            is_today = date_val == self._today

            btn = QPushButton(str(d))
            btn.setFixedSize(34, 34)
            btn.setCursor(Qt.CursorShape.PointingHandCursor if not is_weekend else Qt.CursorShape.ArrowCursor)

            if is_weekend:
                btn.setObjectName("CalDayWeekend")
            elif is_holiday:
                btn.setObjectName("CalDayHoliday")
            else:
                btn.setObjectName("CalDay")

            if is_today:
                btn.setStyleSheet(btn.styleSheet() + "border:1.5px solid #1d4ed8; font-weight:700;")

            if not is_weekend:
                btn.clicked.connect(lambda _, dy=d: self._toggle_holiday(dy))

            self._grid.addWidget(btn, row, col)
            col += 1
            if col > 6:
                col = 0
                row += 1

    def _toggle_holiday(self, day: int):
        y, m = self._view_date.year, self._view_date.month
        key = (y, m, day)
        if key in self._holidays:
            self._holidays.discard(key)
            self.holiday_toggled.emit(y, m, day, False)
        else:
            self._holidays.add(key)
            self.holiday_toggled.emit(y, m, day, True)
        self._render()

    def _prev_month(self):
        y, m = self._view_date.year, self._view_date.month
        m -= 1
        if m < 1:
            m, y = 12, y - 1
        self._view_date = datetime.date(y, m, 1)
        self._render()
        self.month_changed.emit(y, m)

    def _next_month(self):
        y, m = self._view_date.year, self._view_date.month
        m += 1
        if m > 12:
            m, y = 1, y + 1
        self._view_date = datetime.date(y, m, 1)
        self._render()
        self.month_changed.emit(y, m)

    def view_year_month(self) -> tuple[int, int]:
        return self._view_date.year, self._view_date.month

    def get_holidays(self) -> set[tuple[int, int, int]]:
        return set(self._holidays)

    def set_holidays(self, holidays: set[tuple[int, int, int]]) -> None:
        self._holidays = set(holidays or set())
        self._render()


class SettingsView(QWidget):
    holidays_saved = Signal()

    def __init__(self, controller: SettingsController, parent=None):
        super().__init__(parent)
        self._ctrl = controller
        self._holiday_notes: dict[tuple[int, int, int], str] = {}
        self._build_ui()
        self._load_holidays_for_current_month()

    def _build_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(28)
        scroll.setWidget(content)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        layout.addLayout(self._build_calendar_section())
        layout.addStretch()

    def _build_calendar_section(self) -> QVBoxLayout:
        section = QVBoxLayout()
        section.setSpacing(14)

        hdr = QHBoxLayout()
        num = QLabel("1")
        num.setObjectName("SectionNum")
        num.setFixedSize(24, 24)
        num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Calendar Configuration")
        title.setObjectName("SectionTitle")
        hdr.addWidget(num)
        hdr.addWidget(title)
        hdr.addStretch()
        section.addLayout(hdr)

        card = QWidget()
        card.setObjectName("SettingsCard")
        card.setGraphicsEffect(card_shadow())
        card_lay = QHBoxLayout(card)
        card_lay.setContentsMargins(22, 22, 22, 22)
        card_lay.setSpacing(24)

        self._calendar = CalendarWidget()
        self._calendar.holiday_toggled.connect(self._on_holiday_toggled)
        self._calendar.month_changed.connect(lambda y, m: self._load_holidays_for_month(y, m))
        card_lay.addWidget(self._calendar, stretch=2)

        right = QVBoxLayout()
        right.setSpacing(12)
        right.addWidget(label("Holiday Management", "SettingsCardTitle"))
        right.addWidget(label("Click any weekday on the calendar to toggle it as a holiday.", "SettingsCardSub"))

        self._holiday_info = QLabel(
            "Weekends are highlighted in red automatically.\n"
            "Holidays are shown in blue in DTR tables and print layout."
        )
        self._holiday_info.setObjectName("CardSub")
        self._holiday_info.setWordWrap(True)
        right.addWidget(self._holiday_info)

        self._holiday_list = QLabel("")
        self._holiday_list.setObjectName("CardSub")
        self._holiday_list.setWordWrap(True)
        right.addWidget(self._holiday_list)
        right.addStretch()

        card_lay.addLayout(right, stretch=1)
        section.addWidget(card)
        return section

    def _load_holidays_for_current_month(self):
        y, m = self._calendar.view_year_month()
        self._load_holidays_for_month(y, m)

    def _load_holidays_for_month(self, year: int, month: int):
        holidays = self._ctrl.list_holidays_for_month(year, month) or {}
        self._holiday_notes = {(d.year, d.month, d.day): (note or "") for d, note in holidays.items()}
        self._calendar.set_holidays(set(self._holiday_notes.keys()))
        self._render_holiday_list(year, month)

    def _render_holiday_list(self, year: int, month: int):
        if not self._holiday_notes:
            self._holiday_list.setText("No holidays saved for this month.")
            return
        lines = []
        for (y, m, d), note in sorted(self._holiday_notes.items()):
            if y != year or m != month:
                continue
            label = f"{y:04d}-{m:02d}-{d:02d}"
            lines.append(f"• {label}  {note}".rstrip())
        self._holiday_list.setText("\n".join(lines))

    def _on_holiday_toggled(self, y: int, m: int, d: int, is_holiday: bool):
        key = (int(y), int(m), int(d))
        holiday_date = datetime.date(int(y), int(m), int(d))
        if is_holiday:
            # Prompt for a note when adding a holiday.
            note = (self._holiday_notes.get(key) or "").strip()
            if not note:
                note, ok = QInputDialog.getText(
                    self,
                    "Holiday Note",
                    "Enter holiday note (this will show on the DTR row):",
                )
                note = (note or "").strip() if ok else ""
            if not note:
                # Revert toggle if note isn't provided.
                current = self._calendar.get_holidays()
                if key in current:
                    current.discard(key)
                    self._calendar.set_holidays(current)
                QMessageBox.warning(self, "Holiday Note", "Holiday note is required.")
                return
            self._ctrl.upsert_holiday(holiday_date, note)
            self._holiday_notes[key] = note
        else:
            self._ctrl.delete_holiday(holiday_date)
            self._holiday_notes.pop(key, None)
        self._render_holiday_list(int(y), int(m))
        self.holidays_saved.emit()
