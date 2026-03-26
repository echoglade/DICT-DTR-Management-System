from __future__ import annotations

from pathlib import Path
import threading
import math
import traceback

from PySide6.QtCore import Qt, QSize, QTimer, QObject, Signal, Slot
from PySide6.QtGui import QColor, QBrush, QFont, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QVBoxLayout,
    QWidget,
)

from controllers.employees_controller import EmployeesController
from models import Employee
from utils.widgets import card_shadow


class _PageEmitter(QObject):
    # req_id, total, total_pages, page, offset, rows
    ready = Signal(int, int, int, int, int, object)


class EmployeeEditDialog(QDialog):
    """Modal form for editing an employee."""

    def __init__(self, employee: Employee, parent=None):
        super().__init__(parent)
        self._employee = employee
        self.setWindowTitle("Edit Employee")
        self.setMinimumWidth(520)
        self.setModal(True)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        title = QLabel("Edit Employee")
        title.setObjectName("ModalTitle")
        sub = QLabel("Update the employee details below")
        sub.setObjectName("CardSub")
        layout.addWidget(title)
        layout.addWidget(sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#e2e8f0;")
        layout.addWidget(sep)

        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        self._emp_id_edit = QLineEdit()
        self._emp_id_edit.setPlaceholderText("e.g. EMP-049")
        self._bio_id_edit = QLineEdit()
        self._bio_id_edit.setPlaceholderText("Device user ID")
        self._fullname_edit = QLineEdit()
        self._fullname_edit.setPlaceholderText("Last, First Middle")

        self._dept_combo = QComboBox()
        self._dept_combo.addItems([
            "DTC", "Human Resources", "Planning", "Budget", "Accounting", "GECS", "Cashier", "Records", "Cyber Security",
            "Free Wi-Fi", "eGov", "Supply", "Regional Director", "GovNet", "Building and Maintenance", "Motorpool", "TOD"
        ])

        self._super_input = QLineEdit()
        self._super_input.setPlaceholderText("Supervisor name")

        form_layout.addRow("Employee ID *", self._emp_id_edit)
        form_layout.addRow("Full Name (Last, First Middle) *", self._fullname_edit)
        form_layout.addRow("Biometrics ID", self._bio_id_edit)
        form_layout.addRow("Department *", self._dept_combo)
        form_layout.addRow("Supervisor *", self._super_input)
        layout.addLayout(form_layout)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("color:#e2e8f0;")
        layout.addWidget(sep2)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("BtnOutline")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save Changes")
        save_btn.setObjectName("BtnPrimary")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

        self._set_values()

    def _set_values(self):
        self._emp_id_edit.setText(self._employee.emp_id)
        self._bio_id_edit.setText(self._employee.biometrics_id or "")
        self._bio_id_edit.setReadOnly(True)
        self._fullname_edit.setText(self._employee.full_name)

        if self._employee.department and self._dept_combo.findText(self._employee.department, Qt.MatchFlag.MatchExactly) < 0:
            self._dept_combo.addItem(self._employee.department)
        dept_idx = self._dept_combo.findText(self._employee.department, Qt.MatchFlag.MatchExactly)
        if dept_idx >= 0:
            self._dept_combo.setCurrentIndex(dept_idx)

        self._super_input.setText(self._employee.supervisor or "")

    def get_employee(self) -> Employee:
        return Employee(
            emp_id=self._emp_id_edit.text().strip(),
            full_name=self._fullname_edit.text().strip(),
            department=self._dept_combo.currentText(),
            supervisor=self._super_input.text().strip(),
            biometrics_id=self._bio_id_edit.text().strip() or None,
            status=self._employee.status,
        )


class EmployeesView(QWidget):
    def __init__(self, controller: EmployeesController, parent=None):
        super().__init__(parent)
        self._ctrl = controller
        self._page_size = 25
        self._page = 1
        self._total = 0
        self._total_pages = 1
        self._loading_req_id = 0
        self._last_filter_key: tuple[str, str, str] | None = None

        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(250)
        self._filter_timer.timeout.connect(lambda: self._load_page(1, recount=True))

        self._page_emitter = _PageEmitter(self)
        # Ensure UI updates always happen on the GUI thread (queued delivery).
        self._page_emitter.ready.connect(self._apply_page_results, Qt.ConnectionType.QueuedConnection)

        self._build_ui()
        self._load_page(1, recount=True)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(5000)
        self._refresh_timer.timeout.connect(self._auto_refresh_table)
        self._refresh_timer.start()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(16)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        search_frame = QFrame()
        search_frame.setObjectName("SearchFrame")
        search_frame.setFixedWidth(280)
        search_lay = QHBoxLayout(search_frame)
        search_lay.setContentsMargins(10, 0, 10, 0)
        search_lay.setSpacing(8)

        search_icon = QLabel("Search")
        search_icon.setObjectName("SearchIcon")
        self._search = QLineEdit()
        self._search.setObjectName("SearchInput")
        self._search.setPlaceholderText("Search employees...")
        self._search.textChanged.connect(self._filter_table)
        search_lay.addWidget(search_icon)
        search_lay.addWidget(self._search)
        toolbar.addWidget(search_frame)

        self._dept_filter = QComboBox()
        self._dept_filter.addItems(["All Departments", "DTC", "Human Resources", "Planning", "Budget", "Accounting", "GECS", "Cashier", "Records", "Cyber Security",
            "Free Wi-Fi", "eGov", "Supply", "Regional Director", "GovNet", "Building and Maintenance", "Motorpool", "TOD"])
        self._dept_filter.currentTextChanged.connect(self._filter_table)
        toolbar.addWidget(self._dept_filter)

        self._status_filter = QComboBox()
        self._status_filter.addItems(["All Status", "Active", "Inactive"])
        self._status_filter.currentTextChanged.connect(self._filter_table)
        toolbar.addWidget(self._status_filter)

        toolbar.addStretch()

        root.addLayout(toolbar)

        card = QWidget()
        card.setObjectName("Card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(0, 0, 0, 0)
        card_lay.setSpacing(0)
        card.setGraphicsEffect(card_shadow())

        self._table = QTableWidget()
        self._table.setColumnCount(7)
        self._table.setHorizontalHeaderLabels([
            "Employee ID",
            "Biometrics ID",
            "Full Name",
            "Department",
            "Supervisor",
            "Status",
            "Actions",
        ])
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        for col in [0, 1, 3, 5]:
            self._table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(6, 110)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._table.setShowGrid(True)
        self._table.verticalHeader().setDefaultSectionSize(52)
        card_lay.addWidget(self._table)

        assets_dir = Path(__file__).resolve().parents[1] / "resources" / "assets"
        self._edit_icon = QIcon(str(assets_dir / "edit.png"))
        self._deact_icon = QIcon(str(assets_dir / "deactivate.png"))

        pag_bar = QWidget()
        pag_bar.setFixedHeight(48)
        pag_bar.setStyleSheet("border-top:1px solid #e2e8f0;")
        pag_lay = QHBoxLayout(pag_bar)
        pag_lay.setContentsMargins(22, 0, 22, 0)
        self._page_info = QLabel("Showing 1-0 of 0 employees")
        self._page_info.setObjectName("CardSub")
        pag_lay.addWidget(self._page_info)
        pag_lay.addStretch()

        self._btn_prev = QPushButton("<")
        self._btn_prev.setObjectName("PageBtn")
        self._btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_prev.setFixedSize(30, 30)
        self._btn_prev.clicked.connect(lambda: self._load_page(self._page - 1, recount=False))

        self._page_label = QLabel("Page 1 of 1")
        self._page_label.setObjectName("CardSub")

        self._btn_next = QPushButton(">")
        self._btn_next.setObjectName("PageBtn")
        self._btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_next.setFixedSize(30, 30)
        self._btn_next.clicked.connect(lambda: self._load_page(self._page + 1, recount=False))

        pag_lay.addWidget(self._btn_prev)
        pag_lay.addWidget(self._page_label)
        pag_lay.addWidget(self._btn_next)

        card_lay.addWidget(pag_bar)
        root.addWidget(card, stretch=1)

    def _style_message_box(self, msg_box: QMessageBox):
        msg_box.setStyleSheet(
            "QMessageBox { background: #ffffff; }"
            "QLabel { color: #111827; font-size: 13px; }"
            "QPushButton {"
            "min-width: 90px;"
            "padding: 6px 12px;"
            "color: #111827;"
            "background: #f3f4f6;"
            "border: 1px solid #9ca3af;"
            "border-radius: 6px;"
            "}"
            "QPushButton:hover { background: #e5e7eb; }"
        )

    def _auto_refresh_table(self):
        # Keep the current page fresh without reloading all rows.
        self._load_page(self._page, recount=False)

    def _populate_table(self, employees, offset: int, total: int):
        self._table.setRowCount(0)
        for emp in employees:
            row = self._table.rowCount()
            self._table.insertRow(row)

            id_item = QTableWidgetItem(emp.emp_id)
            id_item.setForeground(QBrush(QColor("#1d4ed8")))
            id_item.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
            self._table.setItem(row, 0, id_item)
            self._table.setItem(row, 1, QTableWidgetItem(emp.biometrics_id or "-"))
            self._table.setItem(row, 2, QTableWidgetItem(emp.full_name))

            dept_lbl = QLabel(f"  {emp.department}  ")
            dept_lbl.setObjectName("TagBlue")
            dept_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dept_lbl.setFixedHeight(22)
            dept_container = QWidget()
            dcl = QHBoxLayout(dept_container)
            dcl.setContentsMargins(8, 0, 8, 0)
            dcl.addStretch()
            dcl.addWidget(dept_lbl)
            dcl.addStretch()
            self._table.setCellWidget(row, 3, dept_container)

            self._table.setItem(row, 4, QTableWidgetItem(emp.supervisor))

            status_lbl = QLabel(emp.status)
            status_lbl.setObjectName("BadgeSuccess" if emp.status == "Active" else "BadgeDanger")
            status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            status_container = QWidget()
            scl = QHBoxLayout(status_container)
            scl.setContentsMargins(8, 0, 8, 0)
            scl.addStretch()
            scl.addWidget(status_lbl)
            scl.addStretch()
            self._table.setCellWidget(row, 5, status_container)

            actions_widget = QWidget()
            act_lay = QHBoxLayout(actions_widget)
            act_lay.setContentsMargins(4, 4, 4, 4)
            act_lay.setSpacing(10)

            edit_btn = QPushButton()
            edit_btn.setObjectName("ActionIconBtn")
            edit_btn.setFixedSize(30, 30)
            edit_btn.setIcon(self._edit_icon)
            edit_btn.setIconSize(QSize(18, 18))
            edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            edit_btn.setToolTip("Edit Employee")
            edit_btn.clicked.connect(lambda _, e=emp: self._edit_employee(e))

            deact_btn = QPushButton()
            deact_btn.setObjectName("ActionIconBtn")
            deact_btn.setFixedSize(30, 30)
            deact_btn.setIcon(self._deact_icon)
            deact_btn.setIconSize(QSize(18, 18))
            deact_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            deact_btn.setToolTip("Deactivate Employee")
            deact_btn.clicked.connect(lambda _, e=emp: self._deactivate_employee(e))

            act_lay.addStretch()
            act_lay.addWidget(edit_btn)
            act_lay.addWidget(deact_btn)
            act_lay.addStretch()
            self._table.setCellWidget(row, 6, actions_widget)

        end = offset + len(employees)
        start = offset + 1 if total > 0 and len(employees) > 0 else 0
        self._page_info.setText(f"Showing {start}-{end} of {int(total)} employees")

    def _filter_table(self):
        # Debounced DB-side filtering to keep response time low.
        self._filter_timer.start()

    def _current_filters(self) -> tuple[str, str, str]:
        q = (self._search.text() or "").strip()
        dept = (self._dept_filter.currentText() or "").strip()
        status = (self._status_filter.currentText() or "").strip()
        return q, dept, status

    def _load_page(self, page: int, recount: bool) -> None:
        # Clamp page after we know total pages. If recount, refresh total first.
        query, dept, status = self._current_filters()
        filter_key = (query.lower(), dept, status)

        if recount or filter_key != self._last_filter_key:
            recount = True
            self._last_filter_key = filter_key
            page = 1

        page = max(1, int(page))

        # Request coalescing: ignore stale results from older threads.
        self._loading_req_id += 1
        req_id = self._loading_req_id

        def worker():
            try:
                total = self._total
                if recount:
                    total = int(self._ctrl.count(query=query, dept=dept, status=status) or 0)
                total_pages = max(1, int(math.ceil(total / float(self._page_size))) if total else 1)
                page_clamped = min(page, total_pages)
                offset = (page_clamped - 1) * self._page_size
                rows = self._ctrl.get_page(
                    query=query,
                    dept=dept,
                    status=status,
                    limit=self._page_size,
                    offset=offset,
                ) or []
            except Exception as e:
                # Never fail silently; a blank table with no console hint is a debugging dead-end.
                print(f"[EmployeesView] Failed to load employees page: {e!r}")
                traceback.print_exc()
                total = 0
                total_pages = 1
                page_clamped = 1
                offset = 0
                rows = []

            # Emit back to the UI thread; Qt will queue this safely across threads.
            self._page_emitter.ready.emit(req_id, int(total), int(total_pages), int(page_clamped), int(offset), rows)

        threading.Thread(target=worker, daemon=True).start()

    @Slot(int, int, int, int, int, object)
    def _apply_page_results(self, req_id: int, total: int, total_pages: int, page: int, offset: int, rows) -> None:
        if req_id != self._loading_req_id:
            return
        self._total = int(total)
        self._total_pages = int(total_pages)
        self._page = int(page)
        self._populate_table(rows or [], offset=offset, total=self._total)
        self._update_pagination_ui()

    def _update_pagination_ui(self) -> None:
        self._page_label.setText(f"Page {self._page} of {self._total_pages}")
        self._btn_prev.setEnabled(self._page > 1)
        self._btn_next.setEnabled(self._page < self._total_pages)

    def _edit_employee(self, emp: Employee):
        dlg = EmployeeEditDialog(emp, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            updated = dlg.get_employee()
            ok, msg = self._ctrl.update(updated, emp.biometrics_id)
            if ok:
                info = QMessageBox(self)
                info.setIcon(QMessageBox.Icon.Information)
                info.setWindowTitle("Success")
                info.setText(msg)
                info.setStandardButtons(QMessageBox.StandardButton.Ok)
                self._style_message_box(info)
                ok_btn = info.button(QMessageBox.StandardButton.Ok)
                if ok_btn:
                    ok_btn.setText("OK")
                info.exec()
                self._load_page(self._page, recount=True)
            else:
                warn = QMessageBox(self)
                warn.setIcon(QMessageBox.Icon.Warning)
                warn.setWindowTitle("Error")
                warn.setText(msg)
                warn.setStandardButtons(QMessageBox.StandardButton.Ok)
                self._style_message_box(warn)
                ok_btn = warn.button(QMessageBox.StandardButton.Ok)
                if ok_btn:
                    ok_btn.setText("OK")
                warn.exec()

    def _deactivate_employee(self, emp: Employee):
        next_status = "Inactive" if str(emp.status).strip().lower() == "active" else "Active"
        confirm = QMessageBox(self)
        confirm.setIcon(QMessageBox.Icon.Question)
        confirm.setWindowTitle("Update Employee Status")
        confirm.setText(f"Set {emp.full_name} to {next_status}?")
        confirm.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        confirm.setDefaultButton(QMessageBox.StandardButton.No)
        self._style_message_box(confirm)
        yes_btn = confirm.button(QMessageBox.StandardButton.Yes)
        no_btn = confirm.button(QMessageBox.StandardButton.No)
        if yes_btn:
            yes_btn.setText("Yes")
        if no_btn:
            no_btn.setText("No")
        reply = confirm.exec()
        if reply == QMessageBox.StandardButton.Yes:
            identifier = emp.biometrics_id or emp.emp_id
            ok, msg = self._ctrl.deactivate(identifier)
            if ok:
                info = QMessageBox(self)
                info.setIcon(QMessageBox.Icon.Information)
                info.setWindowTitle("Success")
                info.setText(msg)
                info.setStandardButtons(QMessageBox.StandardButton.Ok)
                self._style_message_box(info)
                ok_btn = info.button(QMessageBox.StandardButton.Ok)
                if ok_btn:
                    ok_btn.setText("OK")
                info.exec()
                self._load_page(self._page, recount=True)
            else:
                warn = QMessageBox(self)
                warn.setIcon(QMessageBox.Icon.Warning)
                warn.setWindowTitle("Error")
                warn.setText(msg)
                warn.setStandardButtons(QMessageBox.StandardButton.Ok)
                self._style_message_box(warn)
                ok_btn = warn.button(QMessageBox.StandardButton.Ok)
                if ok_btn:
                    ok_btn.setText("OK")
                warn.exec()

