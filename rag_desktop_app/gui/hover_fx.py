"""카드 호버·클릭 효과 — 마우스를 올리면 그림자가 커지며 떠오르고, 누르면 살짝 내려앉는다.

사용: add_hover_lift(widget)                 # 호버만 (통계 카드처럼 클릭 기능 없는 카드)
      add_hover_lift(widget, pressable=True) # 호버 + 눌림 (버튼·클릭 카드)
"""
from PySide6.QtCore import QEasingCurve, QEvent, QObject, QVariantAnimation
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QWidget

_SHADOW_RGB = (70, 45, 25)   # 웜 스튜디오 갈색 그림자


class _HoverLift(QObject):
    def __init__(self, widget: QWidget, pressable: bool):
        super().__init__(widget)
        self._w = widget
        self._pressable = pressable
        self._shadow = QGraphicsDropShadowEffect(widget)
        widget.setGraphicsEffect(self._shadow)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._apply)
        self._level = 0.0
        self._apply(0.0)
        widget.installEventFilter(self)

    def _apply(self, level):
        self._level = float(level)
        self._shadow.setBlurRadius(10 + 20 * self._level)
        self._shadow.setOffset(0, 2 + 6 * self._level)
        r, g, b = _SHADOW_RGB
        self._shadow.setColor(QColor(r, g, b, int(22 + 40 * self._level)))

    def _go(self, end: float):
        self._anim.stop()
        self._anim.setStartValue(self._level)
        self._anim.setEndValue(end)
        self._anim.start()

    def eventFilter(self, obj, event):
        t = event.type()
        if t == QEvent.Enter:
            self._go(1.0)
        elif t == QEvent.Leave:
            self._go(0.0)
        elif self._pressable and t == QEvent.MouseButtonPress:
            self._go(0.25)                     # 눌림: 그림자가 줄어 카드가 내려앉는 느낌
        elif self._pressable and t == QEvent.MouseButtonRelease:
            self._go(1.0 if self._w.underMouse() else 0.0)
        return False


def add_hover_lift(widget: QWidget, pressable: bool = False) -> QWidget:
    """widget 에 호버 그림자 효과를 단다. widget 에 다른 QGraphicsEffect 가 있으면 대체된다."""
    _HoverLift(widget, pressable)
    return widget
