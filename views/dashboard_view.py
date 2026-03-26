from __future__ import annotations

import calendar
import datetime

from PySide6.QtCharts import (
    QAreaSeries,
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QSplineSeries,
    QValueAxis,
)
from PySide6.QtCore import QPointF, Qt, QTimer, Slot
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from controllers.dashboard_controller import DashboardController
from utils.widgets import card_shadow, label


# ── Design tokens ──────────────────────────────────────────────────────────────

# Line colours
_C_PRESENT = QColor("#16a34a")   # green-600   — primary metric
_C_LATE    = QColor("#d97706")   # amber-600
_C_ABSENT  = QColor("#dc2626")   # red-600

# Area fill top / bottom  (alpha 0–255)
_C_PRESENT_FILL_TOP    = QColor(34,  197,  94,  80)   # green-500 α=80
_C_PRESENT_FILL_BOTTOM = QColor(34,  197,  94,   0)   # green-500 α=0

# Grid / axis
_C_GRID    = QColor(148, 163, 184, 40)   # slate-200
_C_MINOR   = QColor(148, 163, 184, 80)   # slate-100
_C_AXIS    = QColor("#94a3b8")   # slate-400

_FONT_AXIS = QFont("Segoe UI", 8)
_FONT_LEG  = QFont("Segoe UI", 9)

class StatCard(QWidget):
    def __init__(
        self,
        icon:        str,
        number:      str,
        stat_label:  str,
        trend:       str,
        trend_color: str,
        icon_bg:     str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StatCard")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(16)

        icon_lbl = QLabel(icon)
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet(
            f"background-color:{icon_bg}; border-radius:12px;"
            f"font-size:13px; font-weight:700; letter-spacing:0.5px;"
        )
        outer.addWidget(icon_lbl)

        info = QVBoxLayout()
        info.setSpacing(4)

        num_lbl   = QLabel(number);     num_lbl.setObjectName("StatNum")
        name_lbl  = QLabel(stat_label); name_lbl.setObjectName("StatLabel")
        trend_lbl = QLabel(trend);      trend_lbl.setObjectName("StatTrend")
        trend_lbl.setStyleSheet(
            f"color:{trend_color}; font-size:11px; font-weight:600;"
        )

        info.addWidget(num_lbl)
        info.addWidget(name_lbl)
        info.addWidget(trend_lbl)
        outer.addLayout(info)
        outer.addStretch()
        self.setGraphicsEffect(card_shadow())


class ChartCard(QWidget):
    def __init__(self, title: str, subtitle: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header.setObjectName("CardHeader")
        header.setFixedHeight(56)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(22, 0, 22, 0)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_col.addWidget(label(title,    "CardTitle"))
        title_col.addWidget(label(subtitle, "CardSub"))
        h_lay.addLayout(title_col)
        h_lay.addStretch()

        self._controls_layout = h_lay   # caller inserts controls here
        layout.addWidget(header)

        body = QWidget()
        self._body_layout = QVBoxLayout(body)
        self._body_layout.setContentsMargins(22, 16, 22, 20)
        layout.addWidget(body, stretch=1)

        self.setGraphicsEffect(card_shadow())


class DashboardView(QWidget):

    def __init__(self, controller: DashboardController, parent=None) -> None:
        super().__init__(parent)
        self._ctrl            = controller
        self._selected_year   = datetime.date.today().year
        self._selected_month  = datetime.date.today().month
        self._total_employees = 0
        self._month_combo: QComboBox | None = None
        self._refresh_debounce: QTimer | None = None
        self._build_ui()
        self._load_data()
        self._setup_auto_refresh()

    def _setup_auto_refresh(self) -> None:
        # Debounce refresh requests because the push listener may emit bursts.
        self._refresh_debounce = QTimer(self)
        self._refresh_debounce.setSingleShot(True)
        self._refresh_debounce.setInterval(750)
        self._refresh_debounce.timeout.connect(self._load_data)

    def request_refresh(self) -> None:
        if self._refresh_debounce is None:
            return
        # Restart the single-shot timer to coalesce many push events into one refresh.
        self._refresh_debounce.start()

    @Slot(object)
    def on_push_stats(self, _push_stats) -> None:
        # Called from ZKPushSyncThread.stats (queued across threads).
        self.request_refresh()

    # ── UI construction ────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        self._layout = QVBoxLayout(content)
        self._layout.setContentsMargins(28, 28, 28, 28)
        self._layout.setSpacing(20)
        scroll.setWidget(content)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # Stat cards row
        self._stat_grid = QGridLayout()
        self._stat_grid.setSpacing(16)
        self._layout.addLayout(self._stat_grid)

        # Charts row
        charts_row = QHBoxLayout()
        charts_row.setSpacing(16)

        self._line_card = self._build_line_chart_card()
        self._bar_card  = self._build_bar_chart_card()

        for card in (self._line_card, self._bar_card):
            card.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Expanding,
            )

        charts_row.addWidget(self._line_card, stretch=3)
        charts_row.addWidget(self._bar_card,  stretch=2)
        self._layout.addLayout(charts_row, stretch=1)

    # ── Line chart card ────────────────────────────────────────────────────────

    def _build_line_chart_card(self) -> ChartCard:
        card = ChartCard(
            "Monthly Attendance Analytics",
            "Total present employees per day",
        )

        # Month selector — populated with last 24 months
        self._month_combo = QComboBox()
        self._month_combo.setFixedWidth(150)
        for text in self._recent_month_labels(24):
            self._month_combo.addItem(text)
        self._month_combo.setCurrentIndex(0)
        self._month_combo.currentTextChanged.connect(self._on_month_changed)
        card._controls_layout.addWidget(self._month_combo)

        # QChart — animation + styling configured once at construction
        self._line_chart = QChart()
        self._line_chart.setBackgroundBrush(QBrush(QColor("transparent")))
        self._line_chart.setDropShadowEnabled(False)
        self._line_chart.setMargins(
            __import__("PySide6.QtCore", fromlist=["QMargins"]).QMargins(4, 4, 4, 4)
        )
        self._line_chart.setAnimationOptions(
            QChart.AnimationOption.SeriesAnimations
        )
        self._line_chart.setAnimationDuration(800)   # ms — smooth draw-in
        self._line_chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        self._line_chart.legend().setFont(_FONT_LEG)

        view = QChartView(self._line_chart)
        view.setRenderHint(QPainter.RenderHint.Antialiasing)
        view.setMinimumHeight(280)
        view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        view.setStyleSheet("background:transparent; border:none;")
        card._body_layout.addWidget(view)
        return card

    # ── Bar chart card ─────────────────────────────────────────────────────────

    def _build_bar_chart_card(self) -> ChartCard:
        card = ChartCard(
            "Weekly Attendance Analytics",
            "Present, absent, and late totals this week",
        )

        self._bar_chart = QChart()
        self._bar_chart.setBackgroundBrush(QBrush(QColor("transparent")))
        self._bar_chart.setDropShadowEnabled(False)
        self._bar_chart.setMargins(
            __import__("PySide6.QtCore", fromlist=["QMargins"]).QMargins(4, 4, 4, 4)
        )
        self._bar_chart.setAnimationOptions(
            QChart.AnimationOption.AllAnimations
        )
        self._bar_chart.setAnimationDuration(600)
        self._bar_chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        self._bar_chart.legend().setFont(_FONT_LEG)

        view = QChartView(self._bar_chart)
        view.setRenderHint(QPainter.RenderHint.Antialiasing)
        view.setMinimumHeight(280)
        view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        view.setStyleSheet("background:transparent; border:none;")
        card._body_layout.addWidget(view)
        return card

    # ── Data loading ───────────────────────────────────────────────────────────

    def _load_data(self) -> None:
        stats = self._ctrl.get_stats()
        self._total_employees = max(0, int(stats.total_employees))
        self._populate_stat_cards(stats)
        self._populate_line_chart(self._selected_year, self._selected_month)
        self._populate_bar_chart()

    # ── Stat cards ─────────────────────────────────────────────────────────────

    def _populate_stat_cards(self, stats) -> None:
        while self._stat_grid.count():
            item = self._stat_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cards_data = [
            (
                "EMP",  str(stats.total_employees), "Total Employees",
                "Registered employees",
                "#1555E0", "#066BEF",
            ),
            (
                "IN",   str(stats.present_today),   "Present Today",
                f"{stats.attendance_rate:.1f}% attendance rate",
                "#0BD54B", "#14B863",
            ),
            (
                "LATE", str(stats.late_today),      "Late Today",
                f"Avg. {int(stats.avg_late_minutes)} mins late",
                "#ECC70E", "#F0C105",
            ),
            (
                "ABS",  str(stats.absent_today),    "Absent Today",
                f"{max(0.0, 100 - stats.attendance_rate):.1f}% absence rate",
                "#EB1E1E", "#F83A3A",
            ),
        ]

        for col, (icon, num, lbl_text, trend, t_color, bg) in enumerate(cards_data):
            self._stat_grid.addWidget(
                StatCard(icon, num, lbl_text, trend, t_color, bg),
                0, col,
            )

    # ── Step 1 — segment builder ───────────────────────────────────────────────

    @staticmethod
    def _spline_segments(
        values:    list,           # list[int | None], index 0 = day 1
        name:      str,
        color:     QColor,
        pen_width: float = 2.5,
        show_pts:  bool  = False,
        pt_size:   float = 5.0,
    ) -> list[QSplineSeries]:
        segments: list[QSplineSeries] = []
        current:  QSplineSeries | None = None

        def _close():
            nonlocal current
            if current is not None and current.count() > 0:
                segments.append(current)
            current = None

        def _new_segment() -> QSplineSeries:
            s = QSplineSeries()
            # First segment gets the legend name; continuations are blank
            s.setName(name if not segments else "")

            pen = QPen(color)
            pen.setWidthF(pen_width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            s.setPen(pen)
            s.setColor(color)

            if show_pts:
                s.setPointsVisible(True)
                try:
                    s.setMarkerSize(pt_size)
                except AttributeError:
                    pass

            return s

        for idx, raw in enumerate(values):
            day = float(idx + 1)

            if raw is None:
                _close()
            else:
                v = float(max(0, int(raw)))
                if current is None:
                    current = _new_segment()
                current.append(QPointF(day, v))

        _close()
        return segments

    # ── Step 2 — gradient area builder ────────────────────────────────────────

    @staticmethod
    def _area_series_for(
        spline_seg: QSplineSeries,
        color_top:  QColor,
        color_bot:  QColor,
        y_max:      float,
    ) -> QAreaSeries:
        area = QAreaSeries(spline_seg)

        # Vertical linear gradient: top of chart → bottom of chart
        grad = QLinearGradient(0, 0, 0, 1)
        grad.setCoordinateMode(QLinearGradient.CoordinateMode.ObjectBoundingMode)
        grad.setColorAt(0.0, color_top)
        grad.setColorAt(1.0, color_bot)

        area.setBrush(QBrush(grad))
        area.setPen(QPen(Qt.PenStyle.NoPen))   # border drawn by the spline itself
        area.setName("")                        # hidden from legend

        return area

    # ── Step 3 — populate ─────────────────────────────────────────────────────

    def _populate_line_chart(self, year: int, month: int) -> None:
        # ── Clear ─────────────────────────────────────────────────────────────
        self._line_chart.removeAllSeries()
        for ax in self._line_chart.axes():
            self._line_chart.removeAxis(ax)

        days_in_month = calendar.monthrange(year, month)[1]

        # ── Fetch & normalise monthly series (Present/Late/Absent) ────────────
        #
        # NOTE: We must not "pre-fill" absent counts for future dates in the
        # current month (that makes the chart look like everyone is absent in
        # advance). Future days should be None so the spline stops at today.
        try:
            metrics: dict = self._ctrl.get_monthly_metrics(year, month)
        except Exception:
            metrics = {}

        def _norm(values: list | None) -> list[int | None]:
            out: list[int | None] = []
            values = values or []
            for i in range(days_in_month):
                if i >= len(values):
                    out.append(None)
                    continue
                v = values[i]
                if v is None:
                    out.append(None)
                    continue
                try:
                    out.append(int(v))
                except Exception:
                    out.append(0)
            return out

        present_vals = _norm(metrics.get("present"))
        late_vals = _norm(metrics.get("late"))
        absent_vals = _norm(metrics.get("absent"))

        # Fallback (older controller/DAO): present only.
        if not metrics or metrics.get("present") is None:
            try:
                raw: list = self._ctrl.get_monthly_attendance(year, month)
            except Exception:
                raw = []
            present_vals = _norm(list(raw))
            late_vals = [0 if v is not None else None for v in present_vals]
            total = max(self._total_employees, 1)
            absent_vals = [max(0, total - v) if v is not None else None for v in present_vals]

        # Mask future dates for the current month so absent isn't recorded ahead of time.
        today = datetime.date.today()
        if int(year) == today.year and int(month) == today.month:
            for i in range(today.day, days_in_month):
                present_vals[i] = None
                late_vals[i] = None
                absent_vals[i] = None

        # ── Y-axis ceiling ────────────────────────────────────────────────────
        all_vals = [v for v in present_vals if v is not None]
        # Y-axis: represent employee counts with a fixed allowance of +2.
        # Example: total employees = 7 -> y max = 9.
        real_max = int(max(all_vals, default=0))
        base_max = max(real_max, int(self._total_employees or 0))
        y_ceil = float(max(5, base_max + 2))

        # X-axis: only show past and present days for the current month.
        if int(year) == today.year and int(month) == today.month:
            x_max = max(1, int(today.day))
        elif (int(year), int(month)) > (today.year, today.month):
            x_max = 1
        else:
            x_max = int(days_in_month)

        # ── Build spline segments ─────────────────────────────────────────────
        #
        #  Present: thicker pen (2.5), no point markers (area fill shows shape)
        #  Late:    thinner pen (2.0), markers on to highlight low values
        #  Absent:  thinner pen (2.0), markers on

        segs_present = self._spline_segments(
            present_vals, "Present", _C_PRESENT,
            pen_width=2.5, show_pts=False,
        )

        # ── Add series in stacking order ──────────────────────────────────────
        #
        #  1. For each Present segment: add the area fill first (behind),
        #     then the spline on top (in front).
        #  2. Late and Absent splines go on top of everything.
        #
        all_splines: list[QSplineSeries] = []

        for seg in segs_present:
            area = self._area_series_for(
                seg,
                _C_PRESENT_FILL_TOP,
                _C_PRESENT_FILL_BOTTOM,
                y_ceil,
            )
            self._line_chart.addSeries(area)   # area behind
            self._line_chart.addSeries(seg)    # spline in front
            all_splines.append(seg)

        # ── Axes ──────────────────────────────────────────────────────────────

        ax_x = QValueAxis()
        ax_x.setRange(1, x_max)
        ax_x.setLabelFormat("%d")
        ax_x.setTickCount(min(11, x_max // 3 + 1))
        ax_x.setMinorTickCount(2)
        ax_x.setLabelsFont(_FONT_AXIS)
        ax_x.setLabelsColor(_C_AXIS)
        ax_x.setGridLineColor(_C_GRID)
        ax_x.setMinorGridLineColor(_C_MINOR)
        ax_x.setLinePen(QPen(_C_GRID))
        ax_x.setTitleText("")

        ax_y = QValueAxis()
        ax_y.setRange(0, y_ceil)            # floor is always 0
        ax_y.setLabelFormat("%d")
        ax_y.setTickCount(6)
        ax_y.setMinorTickCount(1)
        ax_y.setLabelsFont(_FONT_AXIS)
        ax_y.setLabelsColor(_C_AXIS)
        ax_y.setGridLineColor(_C_GRID)
        ax_y.setMinorGridLineColor(_C_MINOR)
        ax_y.setLinePen(QPen(_C_GRID))
        ax_y.setTitleText("")

        self._line_chart.addAxis(ax_x, Qt.AlignmentFlag.AlignBottom)
        self._line_chart.addAxis(ax_y, Qt.AlignmentFlag.AlignLeft)

        # Attach every spline to both axes
        # (QAreaSeries inherits axes from its upper-boundary spline)
        for s in all_splines:
            s.attachAxis(ax_x)
            s.attachAxis(ax_y)

        # Also attach the area series explicitly so Qt doesn't warn
        for s in self._line_chart.series():
            if isinstance(s, QAreaSeries):
                if ax_x not in s.attachedAxes():
                    s.attachAxis(ax_x)
                if ax_y not in s.attachedAxes():
                    s.attachAxis(ax_y)

        # ── Legend — show only named series (hide area + continuation segs) ───
        self._line_chart.legend().setVisible(True)
        self._line_chart.legend().setFont(_FONT_LEG)
        self._line_chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)

        for marker in self._line_chart.legend().markers():
            visible = bool(marker.series().name())
            marker.setVisible(visible)

    def _populate_bar_chart(self) -> None:
        self._bar_chart.removeAllSeries()
        for ax in self._bar_chart.axes():
            self._bar_chart.removeAxis(ax)

        weekly       = self._ctrl.get_weekly_attendance()
        labels       = weekly.get("labels",  [])
        present_vals = weekly.get("present", [])
        absent_vals  = weekly.get("absent",  [])
        late_vals    = weekly.get("late",    [])

        # Do not show "absent in advance" for future days of the current week.
        # (Keeps the UI correct even if the DAO/backend returns future-day values.)
        try:
            today_wd = datetime.date.today().weekday()  # Mon=0 .. Sun=6
            n = min(7, len(present_vals), len(absent_vals), len(late_vals))
            for i in range(n):
                if i > today_wd:
                    present_vals[i] = 0
                    absent_vals[i] = 0
                    late_vals[i] = 0
        except Exception:
            pass

        present_set = QBarSet("Present"); present_set.setColor(QColor("#14B863"))
        absent_set  = QBarSet("Absent");  absent_set.setColor(QColor("#ef4444"))
        late_set    = QBarSet("Late");    late_set.setColor(QColor("#F0C105"))

        for v in present_vals: present_set.append(int(v))
        for v in absent_vals:  absent_set.append(int(v))
        for v in late_vals:    late_set.append(int(v))

        series = QBarSeries()
        series.append(present_set)
        series.append(absent_set)
        series.append(late_set)
        self._bar_chart.addSeries(series)

        ax_x = QBarCategoryAxis()
        ax_x.append(labels)
        ax_x.setLabelsFont(_FONT_AXIS)
        ax_x.setLabelsColor(_C_AXIS)
        # Style vertical grid lines (category axis grid).
        ax_x.setGridLinePen(QPen(_C_GRID))
        ax_x.setLinePen(QPen(_C_GRID))

        all_bar = list(present_vals) + list(absent_vals) + list(late_vals)
        y_max   = max(5, self._total_employees,
                      max((int(v) for v in all_bar), default=0))
        y_ceil  = int((y_max * 1.2 + 4) // 5 * 5)

        ax_y = QValueAxis()
        ax_y.setRange(0, y_ceil)
        ax_y.setLabelFormat("%d")
        ax_y.setTickCount(6)
        ax_y.setLabelsFont(_FONT_AXIS)
        ax_y.setLabelsColor(_C_AXIS)
        ax_y.setGridLineColor(_C_GRID)
        ax_y.setLinePen(QPen(_C_GRID))

        self._bar_chart.addAxis(ax_x, Qt.AlignmentFlag.AlignBottom)
        self._bar_chart.addAxis(ax_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(ax_x)
        series.attachAxis(ax_y)

        self._bar_chart.legend().setVisible(True)
        self._bar_chart.legend().setFont(_FONT_LEG)
        self._bar_chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)

    # ── Event handlers ─────────────────────────────────────────────────────────

    def _on_month_changed(self, text: str) -> None:
        try:
            parsed = datetime.datetime.strptime(text.strip(), "%B %Y")
            self._selected_month = parsed.month
            self._selected_year  = parsed.year
            self._populate_line_chart(self._selected_year, self._selected_month)
        except (ValueError, AttributeError):
            return

    # ── Helpers ────────────────────────────────────────────────────────────────

    @staticmethod
    def _recent_month_labels(limit: int = 24) -> list[str]:
        labels: list[str] = []
        today  = datetime.date.today().replace(day=1)
        year, month = today.year, today.month
        for _ in range(limit):
            labels.append(datetime.date(year, month, 1).strftime("%B %Y"))
            month -= 1
            if month == 0:
                month = 12
                year -= 1
        return labels
