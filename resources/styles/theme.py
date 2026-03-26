
# ═══════════════════════════════════════════════════════════════════════════════
#  LIGHT THEME
# ═══════════════════════════════════════════════════════════════════════════════
LIGHT = """

/* ── 1. Global reset (font only — no background/color bleed) ── */
QWidget {
    font-family: "Segoe UI";
    font-size: 13px;
}
QMainWindow, QDialog {
    background-color: #f0f2f5;
}

/* ── 2. Scrollbars ──────────────────────────────────────────── */
QScrollBar:vertical   { background: transparent; width: 6px; margin: 0; }
QScrollBar:horizontal { background: transparent; height: 6px; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: #cbd5e1; border-radius: 3px; min-height: 20px;
}
QScrollBar::handle:vertical:hover,
QScrollBar::handle:horizontal:hover { background: #94a3b8; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ── 3. Sidebar (always dark regardless of theme) ───────────── */
#Sidebar {
    background-color: #0f172a;
    border-right: 1px solid #1e293b;
}
/* All direct QLabel children inside sidebar stay white/muted */
#Sidebar QLabel {
    background-color: transparent;
    color: #94a3b8;
}
#SidebarLogoName {
    background-color: transparent;
    color: #ffffff;
    font-size: 14px;
    font-weight: 700;
}
#SidebarLogoSub {
    background-color: transparent;
    color: #64748b;
    font-size: 10px;
}
#SidebarVersion {
    background-color: transparent;
    color: #64748b;
    font-size: 9px;
    font-weight: 600;
}
#NavLabel {
    background-color: transparent;
    color: #475569;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.08em;
}
#NavBtn {
    background-color: transparent;
    color: #94a3b8;
    border: none;
    border-radius: 8px;
    padding: 10px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}
#NavBtn:hover {
    background-color: rgba(255, 255, 255, 0.07);
    color: #cbd5e1;
}
#NavBtnActive {
    background-color: #1e3a5f;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 10px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}
#SidebarDivider {
    background-color: #1e293b;
    color: #1e293b;
    max-height: 1px;
}
#UserName {
    background-color: transparent;
    color: #e2e8f0;
    font-size: 12px;
    font-weight: 600;
}
#UserRole {
    background-color: transparent;
    color: #64748b;
    font-size: 10px;
}

/* ── 4. Topbar ─────────────────────────────────────────────── */
#Topbar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
    color: #0f172a;
}
#Topbar QWidget { background-color: transparent; }
#PageTitle {
    background-color: transparent;
    color: #0f172a;
    font-size: 17px;
    font-weight: 700;
}
#PageSub {
    background-color: transparent;
    color: #94a3b8;
    font-size: 11px;
}
#ClockWidget {
    background-color: #f7f8fa;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
}
#ClockWidget QLabel { background-color: transparent; }
#ClockTime {
    background-color: transparent;
    color: #0f172a;
    font-family: "Courier New";
    font-size: 15px;
    font-weight: 500;
}
#ClockDate {
    background-color: transparent;
    color: #94a3b8;
    font-size: 10px;
}
#ThemeLabel {
    background-color: transparent;
    color: #94a3b8;
    font-size: 11px;
    font-weight: 500;
}

/* ── 5. Content area background ────────────────────────────── */
#ContentArea, QStackedWidget, QScrollArea > QWidget > QWidget {
    background-color: #f0f2f5;
}
QScrollArea { background-color: transparent; border: none; }

/* ── 6. Cards ──────────────────────────────────────────────── */
#Card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    color: #0f172a;
}
#CardHeader {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
    border-radius: 16px 16px 0 0;
}
#CardHeader QLabel { background-color: transparent; }
#CardTitle {
    background-color: transparent;
    color: #0f172a;
    font-size: 14px;
    font-weight: 700;
}
#CardSub {
    background-color: transparent;
    color: #94a3b8;
    font-size: 11px;
}

/* ── 7. Stat Cards ─────────────────────────────────────────── */
#StatCard {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    color: #0f172a;
}
#StatCard QLabel { background-color: transparent; }
#StatNum {
    background-color: transparent;
    color: #0f172a;
    font-size: 28px;
    font-weight: 700;
}
#StatLabel {
    background-color: transparent;
    color: #94a3b8;
    font-size: 12px;
    font-weight: 500;
}
#StatTrend {
    background-color: transparent;
    font-size: 11px;
    font-weight: 600;
}

/* ── 8. Buttons ────────────────────────────────────────────── */
#BtnPrimary {
    background-color: #1d4ed8;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
#BtnPrimary:hover   { background-color: #1e40af; }
#BtnPrimary:pressed { background-color: #1e3a8a; }

#BtnOutline {
    background-color: #ffffff;
    color: #475569;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
#BtnOutline:hover { border-color: #1d4ed8; color: #1d4ed8; background-color: #f0f6ff; }

#BtnSuccess {
    background-color: #10b981;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
#BtnSuccess:hover { background-color: #059669; }

#BtnDanger {
    background-color: #ef4444;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 12px;
    font-weight: 600;
}
#BtnDanger:hover { background-color: #dc2626; }

#FilterBtn {
    background-color: #ffffff;
    color: #475569;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 500;
}
#FilterBtn:hover { border-color: #1d4ed8; color: #1d4ed8; background-color: #f0f6ff; }
#FilterBtnActive {
    background-color: #1d4ed8;
    color: #ffffff;
    border: 1px solid #1d4ed8;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}

#ActionIconBtn {
    background-color: #ffffff;
    color: #94a3b8;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 4px;
    font-size: 13px;
}
#ActionIconBtn:hover { border-color: #1d4ed8; color: #1d4ed8; background-color: #f0f6ff; }

/* Employees search */
#SearchFrame {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
}
#SearchIcon {
    background-color: transparent;
    color: #94a3b8;
    font-size: 13px;
}
#SearchInput {
    background-color: transparent;
    border: none;
    color: #0f172a;
    font-size: 13px;
}
#SearchInput::placeholder {
    color: #94a3b8;
}

/* ── 9. Inputs ─────────────────────────────────────────────── */
QLineEdit, QTextEdit, QSpinBox {
    background-color: #f7f8fa;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    color: #0f172a;
    selection-background-color: #dbeafe;
}
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus {
    border-color: #1d4ed8;
    background-color: #ffffff;
}
QSpinBox::up-button, QSpinBox::down-button { width: 18px; border: none; }

QComboBox {
    background-color: #f7f8fa;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    color: #0f172a;
}
QComboBox:focus { border-color: #1d4ed8; background-color: #ffffff; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #94a3b8;
    width: 0; height: 0;
    margin-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    selection-background-color: #dbeafe;
    selection-color: #1d4ed8;
    color: #0f172a;
    padding: 4px;
}
QDateEdit {
    background-color: #f7f8fa;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    color: #0f172a;
}
QDateEdit:focus { border-color: #1d4ed8; background-color: #ffffff; }
QDateEdit::drop-down { border: none; width: 20px; }

/* ── 10. Tables ─────────────────────────────────────────────── */
QTableWidget {
    background-color: #ffffff;
    border: none;
    gridline-color: #e2e8f0;
    font-size: 12px;
    color: #0f172a;
    alternate-background-color: #f7f8fa;
}
QTableWidget::item { padding: 8px 10px; color: #0f172a; background-color: transparent; }
QTableWidget::item:selected { background-color: #dbeafe; color: #1d4ed8; }
QTableWidget::item:hover    { background-color: #f0f6ff; }
QHeaderView::section {
    background-color: #f7f8fa;
    color: #94a3b8;
    font-size: 11px;
    font-weight: 600;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    border-right: 1px solid #e2e8f0;
}
QHeaderView::section:last { border-right: none; }

/* ── 11. Modal / Dialog ─────────────────────────────────────── */
QDialog { background-color: #ffffff; color: #0f172a; }
QDialog QLabel  { background-color: transparent; color: #0f172a; }
QDialogButtonBox QPushButton {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 6px 14px;
    min-width: 84px;
}
QDialogButtonBox QPushButton:hover { border-color: #94a3b8; background-color: #f7f8fa; }
QDialogButtonBox QPushButton:pressed { background-color: #e2e8f0; }
QDialogButtonBox QPushButton:default {
    background-color: #1d4ed8;
    color: #ffffff;
    border: 1px solid #1d4ed8;
}
QDialogButtonBox QPushButton:default:hover { background-color: #1e40af; border-color: #1e40af; }
#ModalTitle {
    background-color: transparent;
    color: #0f172a;
    font-size: 15px;
    font-weight: 700;
}
#ModalClose {
    background-color: transparent;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    color: #94a3b8;
    font-size: 16px;
    font-weight: bold;
    padding: 2px 8px;
}
#ModalClose:hover { background-color: #fee2e2; color: #ef4444; border-color: #ef4444; }
#FormLabel {
    background-color: transparent;
    color: #475569;
    font-size: 12px;
    font-weight: 600;
}

/* ── 12. Badges / Tags ─────────────────────────────────────── */
#BadgeSuccess {
    background-color: #d1fae5;
    color: #059669;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#BadgeDanger {
    background-color: #fee2e2;
    color: #dc2626;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#BadgeWarning {
    background-color: #fef3c7;
    color: #d97706;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#TagBlue {
    background-color: #dbeafe;
    color: #1d4ed8;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#EmpIdLabel {
    background-color: transparent;
    color: #1d4ed8;
    font-family: "Courier New";
    font-size: 11px;
    font-weight: 600;
}

/* ── 13. Pagination ────────────────────────────────────────── */
#PageBtn {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    color: #475569;
    font-size: 12px;
    padding: 4px 8px;
    min-width: 30px;
}
#PageBtn:hover  { border-color: #1d4ed8; color: #1d4ed8; }
#PageBtnActive  {
    background-color: #1d4ed8;
    border: 1px solid #1d4ed8;
    border-radius: 8px;
    color: #ffffff;
    font-size: 12px;
    padding: 4px 8px;
    min-width: 30px;
}

/* ── 14. DTR Preview panel ─────────────────────────────────── */
#PreviewPanel {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
}
#PreviewHeader {
    background-color: #f7f8fa;
    border-bottom: 1px solid #e2e8f0;
    border-radius: 16px 16px 0 0;
}
#PreviewHeader QLabel { background-color: transparent; }
#PreviewTitle  { background-color: transparent; color: #0f172a; font-size: 12px; font-weight: 700; }
#PreviewBadge  { background-color: #dbeafe; color: #1d4ed8; border-radius: 10px; font-size: 10px; font-weight: 600; padding: 2px 8px; }
#PrintArea     { background-color: #ffffff; color: #0f172a; font-family: "Courier New"; font-size: 9px; }

/* ── 15. Calendar ──────────────────────────────────────────── */
#CalTitle {
    background-color: transparent;
    color: #0f172a;
    font-size: 14px;
    font-weight: 700;
}
#CalNavBtn {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    color: #475569;
    font-size: 14px;
    padding: 2px 8px;
}
#CalNavBtn:hover { border-color: #1d4ed8; color: #1d4ed8; }
#CalDayName {
    background-color: transparent;
    color: #94a3b8;
    font-size: 10px;
    font-weight: 600;
}
#CalDay {
    background-color: transparent;
    border: 1.5px solid transparent;
    border-radius: 8px;
    color: #0f172a;
    font-size: 11px;
    font-weight: 500;
}
#CalDay:hover { background-color: #f0f2f5; border-color: #e2e8f0; }
#CalDayWeekend {
    background-color: rgba(239, 68, 68, 0.07);
    color: #dc2626;
    border-radius: 8px;
    border: 1.5px solid transparent;
    font-size: 11px;
    font-weight: 500;
}
#CalDayHoliday {
    background-color: rgba(29, 78, 216, 0.08);
    color: #1d4ed8;
    border-radius: 8px;
    border: 1.5px solid transparent;
    font-size: 11px;
    font-weight: 500;
}

/* ── 16. Settings ──────────────────────────────────────────── */
#SettingsCard {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    color: #0f172a;
}
#SettingsCard QLabel { background-color: transparent; }
#SettingsCardTitle { background-color: transparent; color: #0f172a; font-size: 13px; font-weight: 700; }
#SettingsCardSub   { background-color: transparent; color: #94a3b8; font-size: 11px; }
#SectionTitle { background-color: transparent; color: #0f172a; font-size: 15px; font-weight: 700; }
#SectionNum {
    background-color: #1d4ed8;
    color: #ffffff;
    border-radius: 12px;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
}
#ConnStatusIdle    { background-color: #f7f8fa;  color: #94a3b8; border-radius: 8px; font-size: 11px; padding: 8px 14px; }
#ConnStatusSuccess { background-color: #d1fae5;  color: #059669; border-radius: 8px; font-size: 11px; padding: 8px 14px; }
#ConnStatusError   { background-color: #fee2e2;  color: #dc2626; border-radius: 8px; font-size: 11px; padding: 8px 14px; }

/* ── 17. Splitter ──────────────────────────────────────────── */
QSplitter::handle { background-color: #e2e8f0; }
QSplitter::handle:hover { background-color: #1d4ed8; }
"""


# ═══════════════════════════════════════════════════════════════════════════════
#  DARK THEME  (standalone — no inheritance from LIGHT)
# ═══════════════════════════════════════════════════════════════════════════════
DARK = """

/* ── 1. Global reset (font only) ───────────────────────────── */
QWidget {
    font-family: "Segoe UI";
    font-size: 13px;
}
QMainWindow, QDialog {
    background-color: #0a0f1e;
}

/* ── 2. Scrollbars ──────────────────────────────────────────── */
QScrollBar:vertical   { background: transparent; width: 6px; margin: 0; }
QScrollBar:horizontal { background: transparent; height: 6px; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: #2d3748; border-radius: 3px; min-height: 20px;
}
QScrollBar::handle:vertical:hover,
QScrollBar::handle:horizontal:hover { background: #475569; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ── 3. Sidebar (stays dark in both themes) ─────────────────── */
#Sidebar {
    background-color: #070d1a;
    border-right: 1px solid #1e293b;
}
#Sidebar QLabel {
    background-color: transparent;
    color: #64748b;
}
#SidebarLogoName {
    background-color: transparent;
    color: #ffffff;
    font-size: 14px;
    font-weight: 700;
}
#SidebarLogoSub {
    background-color: transparent;
    color: #475569;
    font-size: 10px;
}
#SidebarVersion {
    background-color: transparent;
    color: #475569;
    font-size: 9px;
    font-weight: 600;
}
#NavLabel {
    background-color: transparent;
    color: #334155;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.08em;
}
#NavBtn {
    background-color: transparent;
    color: #64748b;
    border: none;
    border-radius: 8px;
    padding: 10px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}
#NavBtn:hover {
    background-color: rgba(255, 255, 255, 0.05);
    color: #94a3b8;
}
#NavBtnActive {
    background-color: #1e3a5f;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 10px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}
#SidebarDivider {
    background-color: #1e293b;
    color: #1e293b;
    max-height: 1px;
}
#UserName {
    background-color: transparent;
    color: #e2e8f0;
    font-size: 12px;
    font-weight: 600;
}
#UserRole {
    background-color: transparent;
    color: #475569;
    font-size: 10px;
}

/* ── 4. Topbar ─────────────────────────────────────────────── */
#Topbar {
    background-color: #111827;
    border-bottom: 1px solid #1e2a40;
    color: #f1f5f9;
}
#Topbar QWidget { background-color: transparent; }
#PageTitle {
    background-color: transparent;
    color: #f1f5f9;
    font-size: 17px;
    font-weight: 700;
}
#PageSub {
    background-color: transparent;
    color: #475569;
    font-size: 11px;
}
#ClockWidget {
    background-color: #1a2236;
    border: 1px solid #1e2a40;
    border-radius: 8px;
}
#ClockWidget QLabel { background-color: transparent; }
#ClockTime {
    background-color: transparent;
    color: #f1f5f9;
    font-family: "Courier New";
    font-size: 15px;
    font-weight: 500;
}
#ClockDate {
    background-color: transparent;
    color: #475569;
    font-size: 10px;
}
#ThemeLabel {
    background-color: transparent;
    color: #475569;
    font-size: 11px;
    font-weight: 500;
}

/* ── 5. Content area background ────────────────────────────── */
#ContentArea, QStackedWidget, QScrollArea > QWidget > QWidget {
    background-color: #0a0f1e;
}
QScrollArea { background-color: transparent; border: none; }

/* ── 6. Cards ──────────────────────────────────────────────── */
#Card {
    background-color: #111827;
    border: 1px solid #1e2a40;
    border-radius: 16px;
    color: #f1f5f9;
}
#CardHeader {
    background-color: #111827;
    border-bottom: 1px solid #1e2a40;
    border-radius: 16px 16px 0 0;
}
#CardHeader QLabel { background-color: transparent; }
#CardTitle {
    background-color: transparent;
    color: #f1f5f9;
    font-size: 14px;
    font-weight: 700;
}
#CardSub {
    background-color: transparent;
    color: #475569;
    font-size: 11px;
}

/* ── 7. Stat Cards ─────────────────────────────────────────── */
#StatCard {
    background-color: #111827;
    border: 1px solid #1e2a40;
    border-radius: 16px;
    color: #f1f5f9;
}
#StatCard QLabel { background-color: transparent; }
#StatNum {
    background-color: transparent;
    color: #f1f5f9;
    font-size: 28px;
    font-weight: 700;
}
#StatLabel {
    background-color: transparent;
    color: #475569;
    font-size: 12px;
    font-weight: 500;
}
#StatTrend {
    background-color: transparent;
    font-size: 11px;
    font-weight: 600;
}

/* ── 8. Buttons ────────────────────────────────────────────── */
#BtnPrimary {
    background-color: #3b82f6;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
#BtnPrimary:hover   { background-color: #2563eb; }
#BtnPrimary:pressed { background-color: #1d4ed8; }

#BtnOutline {
    background-color: #111827;
    color: #94a3b8;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
#BtnOutline:hover { border-color: #3b82f6; color: #60a5fa; background-color: #1a2236; }

#BtnSuccess {
    background-color: #10b981;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
#BtnSuccess:hover { background-color: #059669; }

#BtnDanger {
    background-color: #ef4444;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 12px;
    font-weight: 600;
}
#BtnDanger:hover { background-color: #dc2626; }

#FilterBtn {
    background-color: #111827;
    color: #64748b;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 500;
}
#FilterBtn:hover { border-color: #3b82f6; color: #60a5fa; background-color: #1a2236; }
#FilterBtnActive {
    background-color: #3b82f6;
    color: #ffffff;
    border: 1px solid #3b82f6;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}

#ActionIconBtn {
    background-color: #111827;
    color: #64748b;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    padding: 4px;
    font-size: 13px;
}
#ActionIconBtn:hover { border-color: #3b82f6; color: #60a5fa; background-color: #1a2236; }

/* Employees search */
#SearchFrame {
    background-color: #1a2236;
    border: 1px solid #1e2a40;
    border-radius: 8px;
}
#SearchIcon {
    background-color: transparent;
    color: #94a3b8;
    font-size: 13px;
}
#SearchInput {
    background-color: transparent;
    border: none;
    color: #f1f5f9;
    font-size: 13px;
}
#SearchInput::placeholder {
    color: #64748b;
}

/* ── 9. Inputs ─────────────────────────────────────────────── */
QLineEdit, QTextEdit, QSpinBox {
    background-color: #1a2236;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    color: #f1f5f9;
    selection-background-color: #1e3a5f;
}
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus {
    border-color: #3b82f6;
    background-color: #1e2a40;
}
QSpinBox::up-button, QSpinBox::down-button { width: 18px; border: none; }

QComboBox {
    background-color: #1a2236;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    color: #f1f5f9;
}
QComboBox:focus { border-color: #3b82f6; background-color: #1e2a40; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #64748b;
    width: 0; height: 0;
    margin-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #111827;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    selection-background-color: #1e3a5f;
    selection-color: #93c5fd;
    color: #f1f5f9;
    padding: 4px;
}
QDateEdit {
    background-color: #1a2236;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    color: #f1f5f9;
}
QDateEdit:focus { border-color: #3b82f6; }
QDateEdit::drop-down { border: none; width: 20px; }

/* ── 10. Tables ─────────────────────────────────────────────── */
QTableWidget {
    background-color: #111827;
    border: none;
    gridline-color: #1e2a40;
    font-size: 12px;
    color: #f1f5f9;
    alternate-background-color: #1a2236;
}
QTableWidget::item { padding: 8px 10px; color: #f1f5f9; background-color: transparent; }
QTableWidget::item:selected { background-color: #1e3a5f; color: #93c5fd; }
QTableWidget::item:hover    { background-color: #1a2236; }
QHeaderView::section {
    background-color: #1a2236;
    color: #475569;
    font-size: 11px;
    font-weight: 600;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #1e2a40;
    border-right: 1px solid #1e2a40;
}
QHeaderView::section:last { border-right: none; }

/* ── 11. Modal / Dialog ─────────────────────────────────────── */
QDialog { background-color: #111827; color: #f1f5f9; }
QDialog QLabel  { background-color: transparent; color: #f1f5f9; }
QDialogButtonBox QPushButton {
    background-color: #111827;
    color: #f1f5f9;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    padding: 6px 14px;
    min-width: 84px;
}
QDialogButtonBox QPushButton:hover { border-color: #334155; background-color: #1a2236; }
QDialogButtonBox QPushButton:pressed { background-color: #0f172a; }
QDialogButtonBox QPushButton:default {
    background-color: #3b82f6;
    color: #ffffff;
    border: 1px solid #3b82f6;
}
QDialogButtonBox QPushButton:default:hover { background-color: #2563eb; border-color: #2563eb; }
#ModalTitle {
    background-color: transparent;
    color: #f1f5f9;
    font-size: 15px;
    font-weight: 700;
}
#ModalClose {
    background-color: transparent;
    border: 1px solid #1e2a40;
    border-radius: 6px;
    color: #64748b;
    font-size: 16px;
    font-weight: bold;
    padding: 2px 8px;
}
#ModalClose:hover { background-color: #450a0a; color: #ef4444; border-color: #ef4444; }
#FormLabel {
    background-color: transparent;
    color: #94a3b8;
    font-size: 12px;
    font-weight: 600;
}

/* ── 12. Badges / Tags ─────────────────────────────────────── */
#BadgeSuccess {
    background-color: #064e3b;
    color: #10b981;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#BadgeDanger {
    background-color: #450a0a;
    color: #f87171;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#BadgeWarning {
    background-color: #451a03;
    color: #fbbf24;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#TagBlue {
    background-color: #1e3a5f;
    color: #93c5fd;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
#EmpIdLabel {
    background-color: transparent;
    color: #60a5fa;
    font-family: "Courier New";
    font-size: 11px;
    font-weight: 600;
}

/* ── 13. Pagination ────────────────────────────────────────── */
#PageBtn {
    background-color: #111827;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    color: #94a3b8;
    font-size: 12px;
    padding: 4px 8px;
    min-width: 30px;
}
#PageBtn:hover  { border-color: #3b82f6; color: #60a5fa; }
#PageBtnActive  {
    background-color: #3b82f6;
    border: 1px solid #3b82f6;
    border-radius: 8px;
    color: #ffffff;
    font-size: 12px;
    padding: 4px 8px;
    min-width: 30px;
}

/* ── 14. DTR Preview panel ─────────────────────────────────── */
#PreviewPanel {
    background-color: #111827;
    border: 1px solid #1e2a40;
    border-radius: 16px;
}
#PreviewHeader {
    background-color: #1a2236;
    border-bottom: 1px solid #1e2a40;
    border-radius: 16px 16px 0 0;
}
#PreviewHeader QLabel { background-color: transparent; }
#PreviewTitle  { background-color: transparent; color: #f1f5f9; font-size: 12px; font-weight: 700; }
#PreviewBadge  { background-color: #1e3a5f; color: #93c5fd; border-radius: 10px; font-size: 10px; font-weight: 600; padding: 2px 8px; }
#PrintArea     { background-color: #1a2236; color: #e2e8f0; font-family: "Courier New"; font-size: 9px; }

/* ── 15. Calendar ──────────────────────────────────────────── */
#CalTitle {
    background-color: transparent;
    color: #f1f5f9;
    font-size: 14px;
    font-weight: 700;
}
#CalNavBtn {
    background-color: #111827;
    border: 1px solid #1e2a40;
    border-radius: 8px;
    color: #94a3b8;
    font-size: 14px;
    padding: 2px 8px;
}
#CalNavBtn:hover { border-color: #3b82f6; color: #60a5fa; }
#CalDayName {
    background-color: transparent;
    color: #475569;
    font-size: 10px;
    font-weight: 600;
}
#CalDay {
    background-color: transparent;
    border: 1.5px solid transparent;
    border-radius: 8px;
    color: #f1f5f9;
    font-size: 11px;
    font-weight: 500;
}
#CalDay:hover { background-color: #1a2236; border-color: #1e2a40; }
#CalDayWeekend {
    background-color: rgba(239, 68, 68, 0.08);
    color: #fca5a5;
    border-radius: 8px;
    border: 1.5px solid transparent;
    font-size: 11px;
    font-weight: 500;
}
#CalDayHoliday {
    background-color: rgba(59, 130, 246, 0.08);
    color: #93c5fd;
    border-radius: 8px;
    border: 1.5px solid transparent;
    font-size: 11px;
    font-weight: 500;
}

/* ── 16. Settings ──────────────────────────────────────────── */
#SettingsCard {
    background-color: #111827;
    border: 1px solid #1e2a40;
    border-radius: 16px;
    color: #f1f5f9;
}
#SettingsCard QLabel { background-color: transparent; }
#SettingsCardTitle { background-color: transparent; color: #f1f5f9; font-size: 13px; font-weight: 700; }
#SettingsCardSub   { background-color: transparent; color: #475569; font-size: 11px; }
#SectionTitle { background-color: transparent; color: #f1f5f9; font-size: 15px; font-weight: 700; }
#SectionNum {
    background-color: #3b82f6;
    color: #ffffff;
    border-radius: 12px;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
}
#ConnStatusIdle    { background-color: #1a2236;  color: #475569; border-radius: 8px; font-size: 11px; padding: 8px 14px; }
#ConnStatusSuccess { background-color: #064e3b;  color: #10b981; border-radius: 8px; font-size: 11px; padding: 8px 14px; }
#ConnStatusError   { background-color: #450a0a;  color: #f87171; border-radius: 8px; font-size: 11px; padding: 8px 14px; }

/* ── 17. Splitter ──────────────────────────────────────────── */
QSplitter::handle { background-color: #1e2a40; }
QSplitter::handle:hover { background-color: #3b82f6; }
"""


def get_stylesheet(dark: bool = False) -> str:
    return DARK if dark else LIGHT
