from PySide6.QtCore import QEvent, QObject, QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .images import image_column


LEFT_COLOR = (111, 200, 255)
RIGHT_COLOR = (255, 183, 106)
CARD_INSET = 10
CANVAS_COLOR = "#121110"
MUTED_COLOR = "#b9b3a9"

WORKSPACE_STYLE = """
QWidget#welcome, QWidget#workspace { background: #191817; }
QLabel { color: #f0ede7; }
QLabel[muted="true"] { color: #b9b3a9; }
QLabel#filename, QLabel#section-title { font-size: 20px; font-weight: 650; }
QLabel#summary { font-size: 22px; font-weight: 650; }
QLabel#metric { font-size: 31px; font-weight: 650; }
QLabel#method-tag {
    background: #302d29; color: #e3ded4; border-radius: 6px; padding: 4px 9px;
}
QFrame#tools, QFrame#metric-tile, QWidget[imageCard="true"], QGroupBox {
    background: #24221f; border: 1px solid #393530; border-radius: 10px;
}
QGroupBox { margin-top: 14px; padding-top: 7px; color: #f0ede7; font-weight: 600; }
QGroupBox::title { left: 10px; subcontrol-origin: margin; }
QWidget[imageCard="true"] > QLabel { font-weight: 600; }
QPushButton {
    background: transparent; color: #f0ede7; border: 1px solid transparent;
    border-radius: 7px; padding: 6px 12px;
}
QPushButton:hover, QFrame#action:hover { background: #34302b; }
QPushButton:checked, QFrame#action[selected="true"] { background: #39463a; color: #dcead8; }
QFrame#action { background: transparent; border: 1px solid transparent; border-radius: 8px; }
QFrame#action[group="comparison"][selected="true"], QFrame#action[group="inspection"][selected="true"] {
    background: transparent;
}
QFrame#action[group="inspection"][selected="true"] QPushButton { color: #f1e0cb; }
QFrame#action QPushButton { background: transparent; padding: 6px 5px 6px 10px; }
QFrame#action[selected="true"] QPushButton { color: #dcead8; }
QFrame#action[primary="true"], QPushButton[primary="true"] { background: #b7d1aa; }
QFrame#action[primary="true"]:hover, QPushButton[primary="true"]:hover { background: #c7debc; }
QFrame#action[primary="true"] QPushButton, QFrame#action[primary="true"] QToolButton,
QPushButton[primary="true"] { color: #1c281c; }
QFrame#action[primary="true"]:disabled, QPushButton[primary="true"]:disabled { background: #53584d; }
QFrame#action[primary="true"] QPushButton:disabled, QPushButton:disabled, QCheckBox:disabled { color: #949087; }
QPushButton[keyboardFocus="true"] { border-color: #e4d8bb; }
QFrame#action[primary="true"] QPushButton[keyboardFocus="true"],
QPushButton[primary="true"][keyboardFocus="true"] { border-color: #314631; }
QPushButton#welcome-open { padding: 13px 29px; font-size: 16px; font-weight: 650; }
QToolButton#tool-info {
    color: #b9b3a9; background: transparent; border: 1px solid #736c61;
    border-radius: 9px; font-size: 11px; font-weight: 650; padding: 0;
}
QFrame#action[primary="true"] QToolButton#tool-info { border-color: #657861; }
QToolButton#tool-info:hover, QToolButton#tool-info[keyboardFocus="true"] { background: #49443c; color: #f0ede7; }
QFrame#action[primary="true"] QToolButton#tool-info:hover,
QFrame#action[primary="true"] QToolButton#tool-info[keyboardFocus="true"] { background: #d4e8cb; color: #1c281c; }
QCheckBox[keyboardFocus="true"] { background: #49443c; border-radius: 4px; }
QTabWidget::pane { border: 1px solid #393530; border-radius: 8px; }
QTabBar::tab { background: #2e2b27; color: #b9b3a9; padding: 7px 14px; }
QTabBar::tab:selected { background: #39463a; color: #dcead8; }
QListWidget { background: #24221f; color: #f0ede7; border: 1px solid #393530; border-radius: 8px; padding: 4px; }
QListWidget::item { padding: 8px; }
QListWidget::item:selected { background: #39463a; color: #dcead8; }
QSpinBox { background: #2e2b27; color: #f0ede7; border: 1px solid #47413a; padding: 4px; }
QStatusBar { background: #191817; color: #b9b3a9; }
QProgressBar { background: #393530; border: 0; border-radius: 4px; }
QCheckBox { color: #f0ede7; spacing: 6px; }
"""


def dark_palette():
    palette = QPalette()
    for role, color in (
        (QPalette.ColorRole.Window, "#191817"),
        (QPalette.ColorRole.WindowText, "#f0ede7"),
        (QPalette.ColorRole.Base, "#121110"),
        (QPalette.ColorRole.AlternateBase, "#24221f"),
        (QPalette.ColorRole.Text, "#f0ede7"),
        (QPalette.ColorRole.Button, "#2e2b27"),
        (QPalette.ColorRole.ButtonText, "#f0ede7"),
        (QPalette.ColorRole.Highlight, "#39463a"),
        (QPalette.ColorRole.HighlightedText, "#dcead8"),
        (QPalette.ColorRole.ToolTipBase, "#302d29"),
        (QPalette.ColorRole.ToolTipText, "#f0ede7"),
    ):
        palette.setColor(role, QColor(color))
    return palette


def refresh_style(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class KeyboardFocus(QObject):
    def eventFilter(self, widget, event):
        if isinstance(widget, (QPushButton, QToolButton, QCheckBox)):
            if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
                focused = event.type() == QEvent.Type.FocusIn and event.reason() in (
                    Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                    Qt.FocusReason.ShortcutFocusReason,
                )
                if bool(widget.property("keyboardFocus")) != focused:
                    widget.setProperty("keyboardFocus", focused)
                    refresh_style(widget)
        return False


class ToolGroupBar(QFrame):
    COLORS = {
        "comparison": ("#2c362b", "#93a685"),
        "inspection": ("#3b3126", "#c2a076"),
    }

    def __init__(self):
        super().__init__()
        self.setObjectName("tools")
        self.active_group = None

    def show_group(self, group, header=None, row=None):
        self.active_group = (group, header, row) if group else None
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.active_group is None:
            return

        group, header, row = self.active_group
        top = QRectF(header.mapTo(self, QPoint()), header.size()).adjusted(0.5, 0.5, -0.5, -0.5)
        bottom = QRectF(row.mapTo(self, QPoint()), row.size()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = 8
        heading_path = QPainterPath()
        heading_path.setFillRule(Qt.FillRule.WindingFill)
        heading_path.addRoundedRect(top, radius, radius)
        heading_path.addRect(QRectF(top.left(), top.bottom() - radius,
                                    top.width(), bottom.top() - top.bottom() + 2 * radius))
        row_path = QPainterPath()
        row_path.addRoundedRect(bottom, radius, radius)
        outline = heading_path.simplified().united(row_path)

        fill, stroke = self.COLORS[group]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(fill))
        painter.setPen(QPen(QColor(stroke), 1))
        painter.drawPath(outline)


class ToolWithInfo(QFrame):
    def __init__(self, control, description, *, group=""):
        super().__init__()
        is_checkbox = isinstance(control, QCheckBox)
        self.setObjectName("checkbox-option" if is_checkbox else "action")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setProperty("primary", bool(control.property("primary")))
        self.setProperty("group", group)
        self.control = control
        if not is_checkbox and control.isCheckable():
            control.toggled.connect(self.update_selection)
        self.info = QToolButton()
        self.info.setObjectName("tool-info")
        self.info.setText("i")
        self.info.setFixedSize(19, 19)
        self.info.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.info.clicked.connect(self.show_description)
        self.set_description(description)

        layout = QHBoxLayout(self)
        margins = (0, 0, 0, 0) if is_checkbox else (1, 1, 8, 1)
        layout.setContentsMargins(*margins)
        layout.setSpacing(18 if is_checkbox else 3)
        layout.addWidget(control)
        layout.addWidget(self.info)

    def update_selection(self, selected):
        self.setProperty("selected", selected)
        refresh_style(self)

    def set_description(self, description):
        self.info.setAccessibleName(f"{self.control.text()} hakkında bilgi")
        self.info.setAccessibleDescription(description)
        self.info.setToolTip(description)

    def show_description(self):
        location = self.info.mapToGlobal(QPoint(0, self.info.height()))
        QToolTip.showText(location, self.info.toolTip(), self.info)


class ChoiceButtons(QWidget):
    changed = Signal(int)

    def __init__(self, labels, accessible_name):
        super().__init__()
        self.setAccessibleName(accessible_name)
        self.group = QButtonGroup(self)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for index, label in enumerate(labels):
            button = QPushButton(label)
            button.setCheckable(True)
            self.group.addButton(button, index)
            layout.addWidget(button)
        self.group.button(0).setChecked(True)
        self.group.idClicked.connect(self.changed)


class MetricTile(QFrame):
    def __init__(self, caption, value="—"):
        super().__init__()
        self.setObjectName("metric-tile")
        self.value = QLabel(value)
        self.value.setObjectName("metric")
        self.caption = QLabel(caption)
        self.caption.setProperty("muted", True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 8)
        layout.setSpacing(1)
        layout.addWidget(self.value)
        layout.addWidget(self.caption)


def image_card(title, panel):
    container = image_column(title, panel)
    container.setProperty("imageCard", True)
    title.setMinimumHeight(max(22, title.minimumHeight()))
    container.layout().setContentsMargins(CARD_INSET, 8, CARD_INSET, 10)
    container.layout().setSpacing(6)
    panel.set_canvas_colors(CANVAS_COLOR, MUTED_COLOR)
    return container


def accent(label, color):
    label.setStyleSheet(f"color: rgb{color};")
