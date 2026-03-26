from __future__ import annotations
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QStackedWidget, QFrame, QSizePolicy,
)
from PySide6.QtCore import Qt, QTimer, QDateTime, QSize, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont, QColor

from resources.styles.theme import get_stylesheet
from views.dashboard_view import DashboardView
from views.dtr_view import DTRView
from views.employees_view import EmployeesView
from views.settings_view import SettingsView
from controllers.dashboard_controller import DashboardController
from controllers.dtr_controller import DTRController
from controllers.employees_controller import EmployeesController
from controllers.settings_controller import SettingsController
from utils.widgets import label, h_line
from services.zk_push_thread import ZKPushSyncThread


class ToggleSwitch(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._on = False
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._track = QFrame(self)
        self._track.setGeometry(0, 0, 44, 24)
        self._track.setObjectName("ToggleTrack")
        self._track.setStyleSheet("background:#cbd5e1; border-radius:12px;")

        self._thumb = QFrame(self)
        self._thumb.setGeometry(3, 3, 18, 18)
        self._thumb.setObjectName("ToggleThumb")
        self._thumb.setStyleSheet("background:white; border-radius:9px;")

        self._anim = QPropertyAnimation(self._thumb, b"geometry")
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        self._callbacks: list = []

    def mousePressEvent(self, _):
        self._on = not self._on
        self._anim.stop()
        from PySide6.QtCore import QRect
        if self._on:
            self._anim.setEndValue(QRect(23, 3, 18, 18))
            self._track.setStyleSheet("background:#1d4ed8; border-radius:12px;")
        else:
            self._anim.setEndValue(QRect(3, 3, 18, 18))
            self._track.setStyleSheet("background:#cbd5e1; border-radius:12px;")
        self._anim.start()
        for cb in self._callbacks:
            cb(self._on)

    def on_toggled(self, callback):
        self._callbacks.append(callback)

    def is_on(self) -> bool:
        return self._on


class MainWindow(QMainWindow):

    # Page metadata: key → (display title, subtitle)
    _PAGES = {
        "dashboard": ("Dashboard",  "Overview of attendance & records"),
        "dtr":       ("Daily Time Record", "View and print employee DTR"),
        "employees": ("Employees",   "Manage employee roster"),
        "settings":  ("Settings",    "System configuration"),
    }

    def __init__(self):
        super().__init__()
        self._dark = False
        self.setWindowTitle("DTR Management System")
        self.setMinimumSize(1280, 780)
        self.resize(1440, 860)

        self._build_ui()
        self._start_clock()
        self._apply_theme()
        self._start_zk_push_sync()

    def closeEvent(self, event):
        # Gracefully stop the background iClock push listener.
        try:
            if hasattr(self, "_zk_push_thread") and self._zk_push_thread:
                self._zk_push_thread.stop()
                self._zk_push_thread.quit()
                self._zk_push_thread.wait(2000)
        finally:
            super().closeEvent(event)

    def _start_zk_push_sync(self):
        # Listens for ZKTeco "push" events (/iclock/cdata) and stores into MySQL.
        # Device must be configured to point to this PC's IP and this port.
        self._zk_push_thread = ZKPushSyncThread(host="0.0.0.0", port=8080, parent=self)
        self._zk_push_thread.started_listening.connect(lambda s: print(f"[ZK PUSH] Listening: {s}"))
        self._zk_push_thread.log.connect(lambda m: print(m))
        # Auto-refresh dashboard cards/charts when new biometrics data is pushed.
        try:
            if hasattr(self, "_dashboard_view") and self._dashboard_view:
                self._zk_push_thread.stats.connect(self._dashboard_view.on_push_stats)
        except Exception:
            pass
        self._zk_push_thread.failed.connect(lambda e: print(f"[ZK PUSH] Failed to start: {e}"))
        self._zk_push_thread.start()

    # ── UI Construction ────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.setCentralWidget(root)

        # Sidebar
        self._sidebar = self._build_sidebar()
        root_layout.addWidget(self._sidebar)

        # Main area (topbar + stacked content)
        main_col = QWidget()
        main_layout = QVBoxLayout(main_col)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        root_layout.addWidget(main_col, stretch=1)

        self._topbar = self._build_topbar()
        main_layout.addWidget(self._topbar)

        self._stack = QStackedWidget()
        main_layout.addWidget(self._stack, stretch=1)

        self._build_pages()

    # ── Sidebar ───────────────────────────────────────────────────────────────

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(240)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Logo section
        logo_widget = QWidget()
        logo_widget.setObjectName("Sidebar")
        logo_layout = QVBoxLayout(logo_widget)
        logo_layout.setContentsMargins(20, 24, 20, 20)
        logo_layout.setSpacing(4)

        logo_name = label("DTR Management System", "SidebarLogoName")
        logo_sub  = label("DICT Region-VI", "SidebarLogoSub")
        logo_layout.addWidget(logo_name)
        logo_layout.addWidget(logo_sub)

        layout.addWidget(logo_widget)
        layout.addWidget(h_line())

        # Nav
        nav_widget = QWidget()
        nav_widget.setObjectName("Sidebar")
        nav_layout = QVBoxLayout(nav_widget)
        nav_layout.setContentsMargins(12, 16, 12, 16)
        nav_layout.setSpacing(2)

        nav_label = label("MAIN MENU", "NavLabel")
        nav_layout.addWidget(nav_label)

        self._nav_buttons: dict[str, QPushButton] = {}
        nav_items = [
            ("dashboard", "📊  Dashboard"),
            ("dtr",       "📅  DTR"),
            ("employees", "👥  Employees"),
        ]
        for key, text in nav_items:
            btn = QPushButton(text)
            btn.setObjectName("NavBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(40)
            btn.clicked.connect(lambda _, k=key: self._navigate(k))
            nav_layout.addWidget(btn)
            self._nav_buttons[key] = btn

        # Divider + system section
        div = QFrame()
        div.setFixedHeight(1)
        div.setObjectName("SidebarDivider")
        div.setStyleSheet("background:#1e293b;")
        nav_layout.addSpacing(8)
        nav_layout.addWidget(div)
        nav_layout.addSpacing(8)

        sys_label = label("SYSTEM", "NavLabel")
        nav_layout.addWidget(sys_label)

        settings_btn = QPushButton("⚙️  Settings")
        settings_btn.setObjectName("NavBtn")
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setFixedHeight(40)
        settings_btn.clicked.connect(lambda: self._navigate("settings"))
        nav_layout.addWidget(settings_btn)
        self._nav_buttons["settings"] = settings_btn

        nav_layout.addStretch()
        layout.addWidget(nav_widget, stretch=1)

        # Version label pinned to the bottom of the sidebar.
        ver_widget = QWidget()
        ver_widget.setObjectName("Sidebar")
        ver_layout = QHBoxLayout(ver_widget)
        ver_layout.setContentsMargins(12, 10, 12, 14)
        ver_layout.setSpacing(0)
        ver_label = label("V 2.0.0", "SidebarVersion")
        ver_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        ver_layout.addWidget(ver_label)
        layout.addWidget(ver_widget)

        return sidebar

    # ── Topbar ────────────────────────────────────────────────────────────────

    def _build_topbar(self) -> QWidget:
        topbar = QWidget()
        topbar.setObjectName("Topbar")
        topbar.setFixedHeight(64)

        layout = QHBoxLayout(topbar)
        layout.setContentsMargins(28, 0, 28, 0)

        # Page title
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self._page_title = label("Dashboard", "PageTitle")
        self._page_sub   = label("Overview of attendance & records", "PageSub")
        title_col.addWidget(self._page_title)
        title_col.addWidget(self._page_sub)
        layout.addLayout(title_col)
        layout.addStretch()

        # Clock widget
        clock_widget = QWidget()
        clock_widget.setObjectName("ClockWidget")
        clock_layout = QHBoxLayout(clock_widget)
        clock_layout.setContentsMargins(14, 6, 14, 6)
        clock_layout.setSpacing(10)

        self._clock_time = label("00:00:00", "ClockTime")
        self._clock_date = label("", "ClockDate")
        clock_layout.addWidget(self._clock_time)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFixedHeight(20)
        sep.setStyleSheet("color:#e2e8f0;")
        clock_layout.addWidget(sep)
        clock_layout.addWidget(self._clock_date)
        layout.addWidget(clock_widget)
        layout.addSpacing(20)

        # Dark mode toggle
        self._theme_label = label("Light", "ThemeLabel")
        self._toggle = ToggleSwitch()
        self._toggle.on_toggled(self._on_theme_toggle)

        layout.addWidget(self._theme_label)
        layout.addWidget(self._toggle)

        return topbar

    # ── Pages (MVC wiring) ────────────────────────────────────────────────────

    def _build_pages(self):
        # Dashboard
        self._dashboard_ctrl = DashboardController()
        self._dashboard_view = DashboardView(self._dashboard_ctrl)
        self._stack.addWidget(self._dashboard_view)

        # DTR
        self._dtr_ctrl = DTRController()
        self._dtr_view = DTRView(self._dtr_ctrl)
        self._stack.addWidget(self._dtr_view)

        # Employees
        self._emp_ctrl = EmployeesController()
        self._emp_view = EmployeesView(self._emp_ctrl)
        self._stack.addWidget(self._emp_view)

        # Settings
        self._set_ctrl = SettingsController()
        self._set_view = SettingsView(self._set_ctrl)
        self._stack.addWidget(self._set_view)
        try:
            self._set_view.holidays_saved.connect(self._dtr_view.refresh_records)
        except Exception:
            pass

        self._page_index = {
            "dashboard": 0,
            "dtr":       1,
            "employees": 2,
            "settings":  3,
        }

        # Activate dashboard by default
        self._navigate("dashboard")

    # ── Navigation ────────────────────────────────────────────────────────────

    def _navigate(self, page: str):
        # Keep selector data fresh when navigating between pages.
        if page == "dtr" and hasattr(self, "_dtr_view"):
            try:
                self._dtr_view.refresh_employee_selector()
                self._dtr_view.refresh_records()
            except Exception:
                pass

        # Update stack
        self._stack.setCurrentIndex(self._page_index[page])

        # Update topbar labels
        title, sub = self._PAGES[page]
        self._page_title.setText(title)
        self._page_sub.setText(sub)

        # Update nav button styles
        for key, btn in self._nav_buttons.items():
            if key == page:
                btn.setObjectName("NavBtnActive")
            else:
                btn.setObjectName("NavBtn")
            btn.setStyle(btn.style())   # force style refresh

    # ── Clock ─────────────────────────────────────────────────────────────────

    def _start_clock(self):
        self._tick()
        timer = QTimer(self)
        timer.timeout.connect(self._tick)
        timer.start(1000)

    def _tick(self):
        now = QDateTime.currentDateTime()
        self._clock_time.setText(now.toString("hh:mm:ss"))
        self._clock_date.setText(now.toString("MMM dd, yyyy"))

    # ── Theme ─────────────────────────────────────────────────────────────────

    def _on_theme_toggle(self, on: bool):
        self._dark = on
        self._theme_label.setText("Dark" if on else "Light")
        self._apply_theme()

    def _apply_theme(self):
        self.setStyleSheet(get_stylesheet(self._dark))
        # Re-push dark flag to toggle track color
        if self._dark:
            self._toggle._track.setStyleSheet("background:#1d4ed8; border-radius:12px;")
        else:
            self._toggle._track.setStyleSheet("background:#cbd5e1; border-radius:12px;")
