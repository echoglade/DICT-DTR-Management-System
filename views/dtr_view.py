from __future__ import annotations

import datetime
import re

from PySide6.QtCore import Qt, QMarginsF, QStringListModel
from PySide6.QtGui import QColor, QBrush, QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PySide6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QCompleter,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from controllers.dtr_controller import DTRController

WEEKEND_BG = QColor("#fff5f5")
WEEKEND_FG = QColor("#991b1b")
HOLIDAY_BG = QColor("#eff6ff")
HOLIDAY_FG = QColor("#1e40af")
OFFDAY_BG = QColor("#f8fafc")
OFFDAY_FG = QColor("#475569")
UNDERTIME_BG = QColor("#fef3c7")
TOTAL_UNDERTIME_DIVISOR_MINUTES = 480


class DTRView(QWidget):
    def __init__(self, controller: DTRController, parent=None):
        super().__init__(parent)
        self._ctrl = controller
        self._period = "full"
        self._emp_id = ""
        self._records = []
        self._emp_id_to_display: dict[str, str] = {}
        self._emp_display_to_id: dict[str, str] = {}
        self._build_ui()
        self._load_employees()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(16)

        ctrl_bar = QHBoxLayout()
        ctrl_bar.setSpacing(10)

        # Match the Employees page search bar styling (theme-provided SearchFrame/SearchInput).
        emp_search_frame = QFrame()
        emp_search_frame.setObjectName("SearchFrame")
        emp_search_frame.setFixedWidth(280)
        emp_search_lay = QHBoxLayout(emp_search_frame)
        emp_search_lay.setContentsMargins(10, 0, 10, 0)
        emp_search_lay.setSpacing(8)

        self._emp_search = QLineEdit()
        self._emp_search.setObjectName("SearchInput")
        self._emp_search.setPlaceholderText("Search employee (Name or ID)...")
        self._emp_search.returnPressed.connect(self._accept_employee_search)
        emp_search_lay.addWidget(self._emp_search)

        self._emp_model = QStringListModel(self)
        self._emp_completer = QCompleter(self._emp_model, self)
        self._emp_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._emp_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._emp_completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._emp_completer.setMaxVisibleItems(12)
        self._emp_completer.activated.connect(self._on_employee_selected)
        self._emp_search.setCompleter(self._emp_completer)

        emp_lbl = QLabel("Employee:")
        emp_lbl.setObjectName("FormLabel")  # theme-aware (dark/light) label color
        ctrl_bar.addWidget(emp_lbl)
        ctrl_bar.addWidget(emp_search_frame)

        self._month_combo = QComboBox()
        self._month_combo.setFixedWidth(170)
        self._month_combo.currentIndexChanged.connect(self._load_records)
        ctrl_bar.addWidget(self._month_combo)

        self._filter_btns: dict[str, QPushButton] = {}
        for key, text in [("1-15", "1-15"), ("16-31", "16-31"), ("full", "Full Month")]:
            btn = QPushButton(text)
            btn.setObjectName("FilterBtnActive" if key == "full" else "FilterBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(34)
            btn.clicked.connect(lambda _, k=key: self._set_period(k))
            ctrl_bar.addWidget(btn)
            self._filter_btns[key] = btn

        ctrl_bar.addStretch()

        btn_pdf = QPushButton("Export PDF")
        btn_pdf.setObjectName("BtnOutline")
        btn_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_pdf.clicked.connect(self._export_pdf)

        btn_print = QPushButton("Print DTR")
        btn_print.setObjectName("BtnPrimary")
        btn_print.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_print.clicked.connect(self._print_dtr)

        ctrl_bar.addWidget(btn_pdf)
        ctrl_bar.addWidget(btn_print)
        root.addLayout(ctrl_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)
        root.addWidget(splitter, stretch=1)

        splitter.addWidget(self._build_table_panel())
        splitter.addWidget(self._build_preview_panel())
        splitter.setSizes([720, 420])

    def _build_table_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("Card")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        hdr = QWidget()
        hdr.setObjectName("CardHeader")
        hdr.setFixedHeight(54)
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(22, 0, 22, 0)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self._table_title = QLabel("Attendance Record")
        self._table_title.setObjectName("CardTitle")
        self._table_sub = QLabel("")
        self._table_sub.setObjectName("CardSub")
        title_col.addWidget(self._table_title)
        title_col.addWidget(self._table_sub)
        hdr_lay.addLayout(title_col)
        hdr_lay.addStretch()

        legend_row = QHBoxLayout()
        legend_row.setSpacing(10)
        for color, text in [("#1d4ed8", "Weekend"), ("#dc2626", "Holiday")]:
            dot = QLabel("*")
            dot.setStyleSheet(f"color:{color}; font-size:12px;")
            lbl = QLabel(text)
            lbl.setStyleSheet(f"color:{color}; font-size:11px;")
            legend_row.addWidget(dot)
            legend_row.addWidget(lbl)
        hdr_lay.addLayout(legend_row)
        layout.addWidget(hdr)

        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            [
                "Day",
                "Arrival AM",
                "Departure AM",
                "Arrival PM",
                "Departure PM",
                "Undertime",
            ]
        )
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in [1, 2, 3, 4, 5]:
            self._table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setShowGrid(True)
        self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self._table, stretch=1)

        footer = QWidget()
        footer.setFixedHeight(42)
        footer_lay = QHBoxLayout(footer)
        footer_lay.setContentsMargins(22, 0, 22, 0)
        self._summary_label = QLabel("")
        self._summary_label.setObjectName("CardSub")
        footer_lay.addWidget(self._summary_label)
        footer_lay.addStretch()
        footer.setStyleSheet("border-top:1px solid #e2e8f0;")
        layout.addWidget(footer)

        return panel

    def _build_preview_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("PreviewPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        hdr = QWidget()
        hdr.setObjectName("PreviewHeader")
        hdr.setFixedHeight(44)
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(18, 0, 18, 0)
        title = QLabel("Printable DTR Preview")
        title.setObjectName("PreviewTitle")
        hdr_lay.addWidget(title)
        hdr_lay.addStretch()
        badge = QLabel("CSF No. 48")
        badge.setObjectName("PreviewBadge")
        hdr_lay.addWidget(badge)
        layout.addWidget(hdr)

        self._preview = QTextEdit()
        self._preview.setObjectName("PrintArea")
        self._preview.setReadOnly(True)
        layout.addWidget(self._preview, stretch=1)
        return panel

    def _load_employees(self):
        # Reload employee selector from DB. Prefer keeping the current selection.
        keep_emp_id = self._emp_id
        items = self._ctrl.get_employee_selector()
        items = items or []

        self._emp_id_to_display = {str(emp_id): str(display) for emp_id, display in items}
        self._emp_display_to_id = {str(display): str(emp_id) for emp_id, display in items}
        self._emp_model.setStringList([str(display) for _, display in items])

        if items:
            # Restore previous selection if possible, otherwise fall back to the first item.
            if keep_emp_id and keep_emp_id in self._emp_id_to_display:
                self._emp_id = keep_emp_id
            else:
                self._emp_id = str(items[0][0])

            self._emp_search.setText(self._emp_id_to_display.get(self._emp_id, ""))
            self._reload_months()
            self._load_records()
        else:
            self._emp_id = ""
            self._emp_search.setText("")
            self._month_combo.clear()
            self._records = []
            self._refresh_table()
            self._refresh_preview()

    def refresh_employee_selector(self):
        """Public hook to refresh the employee combo box when employee data changes elsewhere."""
        self._load_employees()

    def refresh_records(self):
        """Public hook to refresh the current month's records (e.g., after holiday calendar changes)."""
        self._load_records()

    def _reload_months(self):
        months = self._ctrl.get_available_months(self._emp_id, limit=24)
        if not months:
            today = datetime.date.today()
            months = [(today.year, today.month)]

        self._month_combo.blockSignals(True)
        self._month_combo.clear()
        for year, month in months:
            label = datetime.date(year, month, 1).strftime("%B %Y")
            self._month_combo.addItem(label, (year, month))
        self._month_combo.blockSignals(False)

    def _get_selected_year_month(self) -> tuple[int, int]:
        data = self._month_combo.currentData()
        if isinstance(data, tuple) and len(data) == 2:
            return int(data[0]), int(data[1])
        today = datetime.date.today()
        return today.year, today.month

    @staticmethod
    def _compact_time(value: str | None) -> str:
        if not value:
            return ""
        text = str(value).strip()
        return re.sub(r"\s*(AM|PM)\s*$", "", text, flags=re.IGNORECASE)

    @staticmethod
    def _format_signatory_name(name: str) -> str:
        """
        Convert "Last, First Middle" -> "First Middle Last" for the printed signatory line.
        If the input isn't comma-separated, return it unchanged.
        """
        raw = (name or "").strip()
        if "," not in raw:
            return raw

        last, rest = [p.strip() for p in raw.split(",", 1)]
        if not rest:
            return last

        parts = [p for p in re.split(r"\s+", rest) if p]
        if not parts:
            return last

        # Normalize a bare middle initial like "B" -> "B."
        if len(parts[-1]) == 1:
            parts[-1] = parts[-1] + "."

        return " ".join(parts + [last]).strip()

    def _load_records(self):
        if not self._emp_id:
            self._records = []
            self._refresh_table()
            self._refresh_preview()
            return

        year, month = self._get_selected_year_month()
        month_text = datetime.date(year, month, 1).strftime("%B %Y")
        self._records = self._ctrl.get_records(self._emp_id, year, month, self._period)
        self._table_title.setText(f"Attendance Record - {month_text}")
        self._table_sub.setText(self._current_employee_display())

        self._refresh_table()
        self._refresh_preview()

    @staticmethod
    def _display_to_full_name(display: str) -> str:
        text = (display or "").strip()
        if " - " in text:
            return text.split(" - ", 1)[0].strip()
        return text

    def _current_employee_display(self) -> str:
        if self._emp_id and self._emp_id in self._emp_id_to_display:
            return self._emp_id_to_display[self._emp_id]
        return (self._emp_search.text() or "").strip()

    def _refresh_table(self):
        self._table.setRowCount(0)
        for r in self._records:
            row = self._table.rowCount()
            self._table.insertRow(row)
            has_punch_log = any(
                (value or "").strip()
                for value in [r.am_arrival, r.am_departure, r.pm_arrival, r.pm_departure]
            )

            day_text = str(r.day)
            if r.record_type in {"holiday", "offday"} and (r.note or "").strip():
                day_text = f"{r.day} - {r.note.strip()}"

            items = [
                day_text,
                r.am_arrival or "-",
                r.am_departure or "-",
                r.pm_arrival or "-",
                r.pm_departure or "-",
                f"{r.undertime_minutes} min" if (r.undertime_minutes > 0 and has_punch_log) else "-",
            ]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                if r.record_type == "holiday":
                    item.setForeground(QBrush(HOLIDAY_FG))
                    item.setBackground(QBrush(HOLIDAY_BG))
                    if col == 0 and (r.note or "").strip():
                        item.setToolTip(r.note.strip())
                elif r.record_type == "offday":
                    item.setForeground(QBrush(OFFDAY_FG))
                    item.setBackground(QBrush(OFFDAY_BG))
                    if col == 0 and (r.note or "").strip():
                        item.setToolTip(r.note.strip())
                elif r.record_type == "weekend":
                    item.setForeground(QBrush(WEEKEND_FG))
                    item.setBackground(QBrush(WEEKEND_BG))
                elif r.undertime_minutes > 0 and has_punch_log:
                    item.setBackground(QBrush(UNDERTIME_BG))

                self._table.setItem(row, col, item)

        summary = self._ctrl.get_summary(self._records)
        total_minutes = int(summary.get("total_undertime_minutes") or 0)
        total_days = (total_minutes / TOTAL_UNDERTIME_DIVISOR_MINUTES) if total_minutes > 0 else 0.0
        total_row = self._table.rowCount()
        self._table.insertRow(total_row)
        self._table.setSpan(total_row, 0, 1, 5)
        total_label = QTableWidgetItem("TOTAL UNDERTIME")
        total_label.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        total_label.setBackground(QBrush(QColor("#e2e8f0")))
        total_label.setForeground(QBrush(QColor("#0f172a")))
        total_label.setFlags(total_label.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        self._table.setItem(total_row, 0, total_label)

        total_value = QTableWidgetItem(f"{total_days:.2f}")
        total_value.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        total_value.setBackground(QBrush(QColor("#e2e8f0")))
        total_value.setForeground(QBrush(QColor("#0f172a")))
        total_value.setFlags(total_value.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        self._table.setItem(total_row, 5, total_value)

        self._summary_label.setText(
            f"Days Worked: {summary['days_worked']}   |   "
            f"Days Late: {summary['days_late']}   |   "
            f"Days with Undertime: {summary['days_with_undertime']}   |   "
            f"Total Undertime: {total_minutes} min"
        )

    def _refresh_preview(self):
        emp = self._ctrl.get_employee(self._emp_id)
        fallback = self._display_to_full_name(self._current_employee_display())
        emp_name = (emp.full_name if emp and emp.full_name else fallback).strip()
        emp_printed = self._format_signatory_name(emp_name).upper()
        supervisor_printed = (emp.supervisor.strip().upper() if emp and emp.supervisor else "____________________")
        year, month = self._get_selected_year_month()
        month_yr = datetime.date(year, month, 1).strftime("%B %Y")

        rows_html = ""
        for r in self._records:
            style = ""
            if r.record_type == "weekend":
                style = "color:#1445B8; background:#A3BCF5;"
            elif r.record_type == "holiday":
                style = "color:#EB1F1F; background:#F58E8E;"
            elif r.record_type == "offday":
                style = "color:#475569; background:#f8fafc;"
            has_punch_log = any(
                (value or "").strip()
                for value in [r.am_arrival, r.am_departure, r.pm_arrival, r.pm_departure]
            )
            undertime = str(r.undertime_minutes) if (r.undertime_minutes and has_punch_log) else ""
            rows_html += (
                f"<tr style='{style}'>"
                f"<td>{r.day}</td>"
                f"<td>{self._compact_time(r.am_arrival)}</td><td>{self._compact_time(r.am_departure)}</td>"
                f"<td>{self._compact_time(r.pm_arrival)}</td><td>{self._compact_time(r.pm_departure)}</td>"
                f"<td>{undertime}</td>"
                "</tr>"
            )

        summary = self._ctrl.get_summary(self._records)
        total_minutes = int(summary.get("total_undertime_minutes") or 0)
        total_days = (total_minutes / TOTAL_UNDERTIME_DIVISOR_MINUTES) if total_minutes > 0 else 0.0
        rows_html += (
            "<tr style='font-weight:700;background:#f1f5f9;'>"
            "<td colspan='5' style='text-align:right;'>TOTAL UNDERTIME</td>"
            f"<td>{total_days:.2f}</td>"
            "</tr>"
        )

        html = f"""
        <html>
        <head>
          <style>
            body {{
              margin: 0;
              padding: 0;
            }}
            .preview-wrap {{
              width: 96%;
              margin: 0 auto;
            }}
            .dtr-grid thead tr.subhead th {{
              font-weight: 700;
              font-size: 7pt;
            }}
          </style>
        </head>
        <body style="font-family:'Courier New'; font-size:9pt; margin:0;">
        <div class="preview-wrap">
        <table width="100%" border="0" cellspacing="0" cellpadding="1">
          <tr><td align="center" colspan="7">
            <b style="font-size:8pt;">CIVIL SERVICE FORM No. 48</b><br/>
            <b style="font-size:11pt;">DAILY TIME RECORD</b>
          </td></tr>
          <tr><td colspan="7" height="8"></td></tr>
          <tr>
            <td colspan="4"><b>NAME:</b> {emp_name}</td>
            <td colspan="3"><b>For the month of:</b> {month_yr}</td>
          </tr>
          <tr>
            <td colspan="4"><b>Official Hours of arrival:</b> - </td>
            <td colspan="3"><b>Regular Days:</b> - </td>
          </tr>
          <tr>
            <td colspan="4"><b>and departure:</b> - </td>
            <td colspan="3"><b>Saturday:</b> - </td>
          </tr>
          <tr><td colspan="7" height="8"></td></tr>
        </table>
        <table class="dtr-grid" width="100%" border="1" cellspacing="0" cellpadding="3"
               style="border-collapse:collapse; font-size:8pt; margin-top:2px;">
          <colgroup>
            <col style="width:10%;">
            <col style="width:18%;">
            <col style="width:18%;">
            <col style="width:18%;">
            <col style="width:18%;">
            <col style="width:18%;">
          </colgroup>
          <thead style="background:#f7f8fa;">
            <tr>
              <th rowspan="2">Day</th>
              <th colspan="2">AM</th>
              <th colspan="2">PM</th>
              <th>TARDY/UNDERTIME</th>
            </tr>
            <tr class="subhead">
              <th>Arrival</b></th>
              <th>Departure</b></th>
              <th>Arrival</b></th>
              <th>Departure</b></th>
              <th>Minutes</b></th>
            </tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
        <br/>
        <p style="font-size:8pt; text-align:left; text-indent:20px; margin:10px auto 0 auto; max-width:90%;">
          I certify on my honor that the above is a true and correct report of the
          hours of work performed, record of which was made daily at the time of arrival at and departure from office.
        </p>
        <br/>
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="margin-top:4px;">
          <tr>
            <td align="center" style="font-size:10pt; font-weight:700;">{emp_printed}</td>
          </tr>
          <tr>
            <td align="center" style="font-size:7pt;">Verified as to the prescribed office hours.</td>
          </tr>
          <tr><td height="36"></td></tr>
          <tr>
            <td align="center" style="font-size:10pt; font-weight:700; padding-top:24px;">{supervisor_printed}</td>
          </tr> 
          <tr> 
            <td align="center" style="font-size:7pt;">Supervisor</td>
          </tr>
        </table>
        </div>
        </body></html>
        """

        self._preview.setHtml(html)

    def _build_dtr_html(self, two_copies: bool) -> str:
        emp = self._ctrl.get_employee(self._emp_id)
        fallback = self._display_to_full_name(self._current_employee_display())
        emp_name = (emp.full_name if emp and emp.full_name else fallback).strip()
        emp_printed = self._format_signatory_name(emp_name).upper()
        supervisor_printed = (emp.supervisor.strip().upper() if emp and emp.supervisor else "____________________")
        year, month = self._get_selected_year_month()
        month_yr = datetime.date(year, month, 1).strftime("%B %Y")

        rows_html = ""
        for r in self._records:
            style = ""
            if r.record_type == "holiday":
                style = "color:#EB1F1F;background:#F58E8E;"
            elif r.record_type == "weekend":
                style = "color:#1445B8;background:#A3BCF5;"
            elif r.record_type == "offday":
                style = "color:#475569;background:#f8fafc;"
            has_punch_log = any(
                (value or "").strip()
                for value in [r.am_arrival, r.am_departure, r.pm_arrival, r.pm_departure]
            )
            undertime = str(r.undertime_minutes) if (r.undertime_minutes and has_punch_log) else ""
            rows_html += (
                f"<tr style='{style}'>"
                f"<td>{r.day}</td>"
                f"<td>{self._compact_time(r.am_arrival)}</td><td>{self._compact_time(r.am_departure)}</td>"
                f"<td>{self._compact_time(r.pm_arrival)}</td><td>{self._compact_time(r.pm_departure)}</td>"
                f"<td>{undertime}</td>"
                "</tr>"
            )

        summary = self._ctrl.get_summary(self._records)
        total_minutes = int(summary.get("total_undertime_minutes") or 0)
        total_days = (total_minutes / TOTAL_UNDERTIME_DIVISOR_MINUTES) if total_minutes > 0 else 0.0
        rows_html += (
            "<tr style='font-weight:700;background:#f1f5f9;'>"
            "<td colspan='5' style='text-align:right;'>TOTAL UNDERTIME</td>"
            f"<td>{total_days:.2f}</td>"
            "</tr>"
        )

        one_copy = f"""
        <table width="100%" border="0" cellspacing="0" cellpadding="1">
          <tr><td align="center" colspan="10">
            <b style="font-size:8pt;">CIVIL SERVICE FORM No. 48</b><br/>
            <b style="font-size:11pt;">DAILY TIME RECORD</b>
          </td></tr>
          <tr><td colspan="10" height="2"></td></tr>
          <tr>
            <td colspan="5"><b>NAME:</b> {emp_name}</td>
            <td colspan="5"><b>For the month of:</b> {month_yr}</td>
          </tr>
          <tr>
            <td colspan="5"><b>Official Hours of arrival:</b> - </td>
            <td colspan="5"><b>Regular Days:</b> - </td>
          </tr>
          <tr>
            <td colspan="5"><b>and departure:</b> - </td>
            <td colspan="5"><b>Saturday:</b> - </td>
          </tr>
          <tr><td colspan="10" height="2"></td></tr>
        </table>
        <table class="dtr-grid" width="100%" border="1" cellspacing="0" cellpadding="3"
               style="border-collapse:collapse; font-size:8pt;">
          <thead style="background:#f7f8fa;">
            <tr>
              <th rowspan="2">Day</th>
              <th colspan="2">AM</th>
              <th colspan="2">PM</th>
              <th>TARDY/<br>UNDERTIME</th>
            </tr>
            <tr class="subhead">
              <th>Arrival</b></th>
              <th>Departure</b></th>
              <th>Arrival</b></th>
              <th>Departure</b></th>
              <th>Minutes</b></th>
            </tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
        <br/>
        <p style="font-size:8pt; text-align:left; text-indent:50px; margin:10px auto 0 auto; max-width:90%;">
            I certify on my honor that the above is a true and correct report of the
          hours of work performed, record of which was made daily at the time of arrival at and departure from office.
        </p>
        <br/>
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="margin-top:4px;">
          <tr>
            <td align="center" style="font-size:10pt; font-weight:700;">{emp_printed}</td>
          </tr>
          <tr>
            <td align="center" style="font-size:7pt;">Verified as to the prescribed office hours.</td>
          </tr>
          <tr><td height="12"></td></tr>
          <tr>
            <td align="center" style="font-size:10pt; font-weight:700; padding-top:24px;">{supervisor_printed}</td>
          </tr>
          <tr>
            <td align="center" style="font-size:7pt;">Supervisor</td>
          </tr>
        </table>
        """

        if two_copies:
            body_html = (
                "<div class='page'>"
                "<table class='sheet' cellspacing='0' cellpadding='0'>"
                "<colgroup>"
                "<col class='copy-col'/>"
                "<col class='gap-col'/>"
                "<col class='copy-col'/>"
                "</colgroup>"
                "<tr>"
                f"<td width='48%' valign='top' style='padding:0 6px 0 0;'>{one_copy}</td>"
                "<td width='4%' valign='top' style='padding:15px'><div class='divider-line'></div></td>"
                f"<td width='48%' valign='top' style='padding:0 0 0 6px;'>{one_copy}</td>"
                "</tr>"
                "</table>"
                "</div>"
            )
        else:
            body_html = f"<div class='page'><div class='single-copy'>{one_copy}</div></div>"

        return f"""
        <html>
        <head>
          <style>
            @page {{
              /* Ensure consistent margins across PDF export and print preview */
              margin: 1mm 1mm 1mm 1mm;
            }}
            body {{
              font-family: "Courier New";
              font-size: 8pt;
              margin: 0;
              padding: 0;
              color: #111;
            }}
            * {{
              box-sizing: border-box;
            }}
            .page {{
              width: 100%;
              display: flex;
              justify-content: flex-start;
              align-items: flex-start;
              padding-left: 4mm;
              padding-right: 4mm;
            }}
            /* Keep both copies on one page, centered */
            .sheet {{
              width: 100%;
              max-width: 190mm;
              border-collapse: collapse;
              table-layout: fixed;
              margin: 0;
            }}
            .sheet col.gap-col {{
              /* Use a physical unit so PDF/print is stable; ~10px at 96dpi */
              width: 2.6mm;
            }}
            .sheet td.copy {{
              vertical-align: top;
              padding: 0; /* padding here skews left/right margins */
            }}
            .sheet td.gap {{
              padding: 0;
              vertical-align: top;
            }}
            .divider-line {{
              width: 1px;
              height: 100%;
              background: transparent;
              margin: 0 auto;
            }}
            .single-copy {{
              width: 100%;
              max-width: 190mm;
              margin: 0 auto;
            }}
            .dtr-grid th,
            .dtr-grid td {{
              white-space: nowrap;
              word-break: normal;
              overflow-wrap: normal;
              text-align: center;
              padding: 2px 4px;
            }}
            .dtr-grid thead tr.subhead th {{
              font-weight: 400;
              font-size: 7pt;
            }}
          </style>
        </head>
        <body>
          {body_html}
        </body>
        </html>
        """

    def _on_employee_selected(self, text: str) -> None:
        selected = (text or "").strip()
        if not selected:
            return

        emp_id = self._emp_display_to_id.get(selected)
        if not emp_id:
            # If the user pasted/typed an Employee ID, accept it.
            if selected in self._emp_id_to_display:
                emp_id = selected
                selected = self._emp_id_to_display[selected]
            elif " - " in selected:
                maybe_id = selected.split(" - ")[-1].strip()
                if maybe_id in self._emp_id_to_display:
                    emp_id = maybe_id
                    selected = self._emp_id_to_display[maybe_id]

        if not emp_id:
            return

        self._emp_id = str(emp_id)
        # Normalize the input text to the canonical display string.
        self._emp_search.setText(self._emp_id_to_display.get(self._emp_id, selected))
        self._reload_months()
        self._load_records()

    def _accept_employee_search(self) -> None:
        typed = (self._emp_search.text() or "").strip()
        if not typed:
            return

        # Exact display match.
        if typed in self._emp_display_to_id:
            self._on_employee_selected(typed)
            return

        # Exact Employee ID match.
        if typed in self._emp_id_to_display:
            self._on_employee_selected(self._emp_id_to_display[typed])
            return

        # If it's a unique "contains" match, accept it.
        low = typed.lower()
        matches = [d for d in self._emp_display_to_id.keys() if low in d.lower()]
        if len(matches) == 1:
            self._on_employee_selected(matches[0])

    def _set_period(self, period: str):
        self._period = period
        for key, btn in self._filter_btns.items():
            btn.setObjectName("FilterBtnActive" if key == period else "FilterBtn")
            btn.setStyle(btn.style())
        self._load_records()

    def _export_pdf(self):
        if not self._records:
            QMessageBox.warning(self, "Export PDF", "No attendance records to export.")
            return

        default_name = f"DTR_{self._emp_id}_{self._month_combo.currentText().replace(' ', '_')}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export DTR as PDF",
            default_name,
            "PDF Files (*.pdf)",
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        writer = QPdfWriter(file_path)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        writer.setPageOrientation(QPageLayout.Orientation.Portrait)
        writer.setResolution(300)
        writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
        doc = QTextDocument()
        doc.setHtml(self._build_dtr_html(two_copies=True))
        doc.print_(writer)

        QMessageBox.information(self, "Export PDF", f"DTR exported successfully:\n{file_path}")

    def _print_dtr(self):
        if not self._records:
            QMessageBox.warning(self, "Print DTR", "No attendance records to print.")
            return

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        # Use the printer's normal page layout; CSS @page provides consistent margins.
        printer.setFullPage(False)
        preview = QPrintPreviewDialog(printer, self)
        preview.setWindowTitle("Print Preview - DTR")
        preview.paintRequested.connect(self._render_print_preview)
        preview.exec()

    def _render_print_preview(self, printer: QPrinter):
        doc = QTextDocument()
        doc.setHtml(self._build_dtr_html(two_copies=True))
        doc.print_(printer)
