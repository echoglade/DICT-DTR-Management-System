
from __future__ import annotations
from PySide6.QtWidgets import (
    QLabel, QPushButton, QFrame, QWidget, QHBoxLayout,
    QSizePolicy, QGraphicsDropShadowEffect,
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QFont


# ── Helpers ────────────────────────────────────────────────────────────────────

def label(text: str, obj_name: str = "", parent=None) -> QLabel:
    lbl = QLabel(text, parent)
    if obj_name:
        lbl.setObjectName(obj_name)
    return lbl


def button(text: str, obj_name: str = "", parent=None) -> QPushButton:
    btn = QPushButton(text, parent)
    if obj_name:
        btn.setObjectName(obj_name)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    return btn


def h_line(parent=None) -> QFrame:
    """1-px horizontal divider."""
    line = QFrame(parent)
    line.setFrameShape(QFrame.Shape.HLine)
    line.setObjectName("SidebarDivider")
    line.setFixedHeight(1)
    return line


def spacer() -> QWidget:
    """Transparent expanding spacer."""
    sp = QWidget()
    sp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    return sp


def badge(text: str, style: str = "BadgeSuccess") -> QLabel:
    """Pill badge label — style = BadgeSuccess | BadgeDanger | BadgeWarning | TagBlue."""
    lbl = QLabel(text)
    lbl.setObjectName(style)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setFixedHeight(20)
    return lbl


def card_shadow() -> QGraphicsDropShadowEffect:
    shadow = QGraphicsDropShadowEffect()
    shadow.setBlurRadius(16)
    shadow.setOffset(0, 2)
    shadow.setColor(QColor(0, 0, 0, 25))
    return shadow
