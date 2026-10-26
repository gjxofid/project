"""
애니메이션 진행바 컴포넌트 — 업로드 / 청킹 / 임베딩 / 검색 / 요약 시각화

구성:
  - SmoothProgressBar : 값 전환이 부드럽고, 불확정(indeterminate) 쉬머 애니메이션 지원
  - CountUpLabel      : 숫자가 부드럽게 카운트업하는 라벨 (%, 토큰 수 등)
  - ProcessingCard    : 파일명 + 단계 + 진행바 + CountUpLabel 을 페이드 인/아웃으로 표시
  - ShimmerLine       : 검색·요약처럼 길이를 모르는 작업을 위한 인라인 쉬머 라인

설계:
  - 값 애니메이션은 QPropertyAnimation(OutCubic, 350ms)
  - 카운트업은 QPropertyAnimation(InOutCubic, 280ms) — 숫자가 끊기지 않음
  - 쉬머 애니메이션은 16ms 타이머로 60fps 구동 (총 길이 ≈ 1.4s 반복)
  - 페이드 애니메이션은 QGraphicsOpacityEffect + QPropertyAnimation
  - 모든 애니메이션은 stop 후 재시작하여 상태 충돌 방지
"""

from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QGraphicsOpacityEffect,
)
from PySide6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, Property, QTimer, Signal,
)
from PySide6.QtGui import (
    QPainter, QLinearGradient, QColor, QBrush, QPen, QPainterPath,
)


# 단계 키 → (아이콘, 한글 라벨)
STAGE_META = {
    "prepare":  ("⏳", "업로드 준비 중…"),
    "save":     ("💾", "파일 저장 중…"),
    "extract":  ("📄", "텍스트 추출 중…"),
    "chunk":    ("✂️", "문장 청킹 중…"),
    "embed":    ("🧠", "임베딩 생성 중…"),
    "index":    ("🗂", "FAISS 인덱싱 중…"),
    "encrypt":  ("🔐", "암호화 중…"),
    "done":     ("✓", "처리 완료"),
    "error":    ("✕", "처리 실패"),
}

# 단계별 권장 진행률 구간 (백분율). Worker 측에서도 동일하게 사용.
STAGE_RANGES = {
    "prepare":  (0, 3),
    "save":     (3, 8),
    "extract":  (8, 22),
    "chunk":    (22, 34),
    "embed":    (34, 90),
    "index":    (90, 100),
    "encrypt":  (0, 100),
}


class SmoothProgressBar(QWidget):
    """
    커스텀 진행바. 값 전환은 QPropertyAnimation으로 부드럽게 보간하고,
    불확정 모드에서는 왼→오로 흐르는 쉬머 대역을 그립니다.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(10)
        self.setAttribute(Qt.WA_OpaquePaintEvent, False)
        self._value = 0.0           # 현재 표시 값 (0.0 ~ 100.0)
        self._indeterminate = False
        self._shimmer_pos = 0.0     # 쉬머 위치 (0 ~ 1.4)
        self._value_anim = QPropertyAnimation(self, b"value_prop")
        self._value_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._value_anim.setDuration(350)

        # 쉬머 타이머
        self._shimmer_timer = QTimer(self)
        self._shimmer_timer.setInterval(16)  # ≈60fps
        self._shimmer_timer.timeout.connect(self._advance_shimmer)

    # ── Qt Property (QPropertyAnimation 대상) ──
    def _get_value_prop(self) -> float:
        return self._value

    def _set_value_prop(self, v: float):
        self._value = max(0.0, min(100.0, float(v)))
        self.update()

    value_prop = Property(float, _get_value_prop, _set_value_prop)

    # ── Public API ──
    def set_progress(self, percent: float, animate: bool = True):
        """진행률을 설정합니다. animate=True이면 부드럽게 보간합니다."""
        self.set_indeterminate(False)
        target = max(0.0, min(100.0, float(percent)))
        self._value_anim.stop()
        if not animate:
            self._set_value_prop(target)
            return
        self._value_anim.setStartValue(self._value)
        self._value_anim.setEndValue(target)
        self._value_anim.start()

    def set_indeterminate(self, on: bool):
        """불확정 쉬머 애니메이션 on/off."""
        if on == self._indeterminate:
            return
        self._indeterminate = on
        if on:
            self._value_anim.stop()
            self._shimmer_pos = 0.0
            self._shimmer_timer.start()
        else:
            self._shimmer_timer.stop()
        self.update()

    def reset(self):
        """값 0으로 즉시 초기화하고 쉬머를 멈춥니다."""
        self._value_anim.stop()
        self._shimmer_timer.stop()
        self._indeterminate = False
        self._value = 0.0
        self._shimmer_pos = 0.0
        self.update()

    # ── 내부 ──
    def _advance_shimmer(self):
        # 0 → 1.4 로 진행하여 대역이 완전히 오른쪽 밖으로 빠져나가도록 함
        self._shimmer_pos = (self._shimmer_pos + 0.012) % 1.4
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        w = float(rect.width())
        h = float(rect.height())
        if w <= 0 or h <= 0:
            return
        radius = h / 2.0

        # 트랙
        track_path = QPainterPath()
        track_path.addRoundedRect(0.0, 0.0, w, h, radius, radius)
        p.fillPath(track_path, QColor("#1e2028"))

        # 얇은 내측 테두리
        pen = QPen(QColor("#272b38"))
        pen.setWidth(1)
        p.setPen(pen)
        p.drawPath(track_path)
        p.setPen(Qt.NoPen)

        # 채움
        p.setClipPath(track_path)
        if self._indeterminate:
            band_w = max(60.0, w * 0.35)
            travel = w + band_w
            x_start = self._shimmer_pos / 1.4 * travel - band_w
            grad = QLinearGradient(x_start, 0.0, x_start + band_w, 0.0)
            grad.setColorAt(0.00, QColor(124, 106, 247, 0))
            grad.setColorAt(0.50, QColor(124, 106, 247, 230))
            grad.setColorAt(1.00, QColor(94, 234, 212, 0))
            p.fillRect(int(x_start), 0, int(band_w) + 1, int(h), QBrush(grad))
        else:
            fill_w = w * (self._value / 100.0)
            if fill_w > 1.0:
                fill_path = QPainterPath()
                fill_path.addRoundedRect(0.0, 0.0, fill_w, h, radius, radius)
                grad = QLinearGradient(0.0, 0.0, w, 0.0)
                grad.setColorAt(0.0, QColor("#7c6af7"))
                grad.setColorAt(1.0, QColor("#5eead4"))
                p.fillPath(fill_path, QBrush(grad))


class CountUpLabel(QLabel):
    """
    숫자가 끊기지 않고 부드럽게 카운트업되는 라벨.
    - set_value(target) 호출 시 현재값 → target 으로 보간 (280ms InOutCubic).
    - suffix 로 "%", " tok" 같은 단위 부착.
    - 정수 표시이지만 내부적으로 float 보간이라 시각적으로는 연속적으로 변화.
    """

    def __init__(self, parent=None, suffix: str = "%", duration_ms: int = 280):
        super().__init__(parent)
        self._raw = 0.0
        self._suffix = suffix
        self._anim = QPropertyAnimation(self, b"raw_value")
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._anim.setDuration(duration_ms)
        self.setText("")
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

    # ── Qt Property ──
    def _get_raw(self) -> float:
        return self._raw

    def _set_raw(self, v: float):
        self._raw = float(v)
        # 보이는 값은 정수 — 깜빡임 없이 1 씩 증가하는 느낌
        self.setText(f"{int(round(self._raw))}{self._suffix}")

    raw_value = Property(float, _get_raw, _set_raw)

    # ── Public API ──
    def set_value(self, target: float, animate: bool = True):
        target = max(0.0, float(target))
        self._anim.stop()
        if not animate:
            self._set_raw(target)
            return
        self._anim.setStartValue(self._raw)
        self._anim.setEndValue(target)
        self._anim.start()

    def reset(self, suffix: str = None):
        if suffix is not None:
            self._suffix = suffix
        self._anim.stop()
        self._raw = 0.0
        self.setText("")


class ShimmerLine(QWidget):
    """
    얇은 인라인 쉬머 라인. 시간 알 수 없는 작업(검색/요약)에서 활성도 표시용.
    - start(text="검색 중…")  : 라벨 + 쉬머 시작
    - stop(text="")           : 즉시 페이드아웃, 위젯 숨김
    - 높이 4px, 폭은 부모에 맞춰 확장.
    """

    def __init__(self, parent=None, accent: tuple = (124, 106, 247), tail: tuple = (94, 234, 212)):
        super().__init__(parent)
        self.setFixedHeight(4)
        self._pos = 0.0
        self._accent = QColor(*accent)
        self._tail = QColor(*tail)
        self._active = False
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)
        self._fade = QPropertyAnimation(self._opacity, b"opacity")
        self._fade.setDuration(220)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._advance)
        self.setVisible(False)

    def start(self):
        if self._active:
            return
        self._active = True
        self.setVisible(True)
        self._pos = 0.0
        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._timer.start()

    def stop(self):
        if not self._active:
            return
        self._active = False
        self._timer.stop()
        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self._hide_if_done)
        self._fade.start()

    def _hide_if_done(self):
        try:
            self._fade.finished.disconnect(self._hide_if_done)
        except (TypeError, RuntimeError):
            pass
        if self._opacity.opacity() <= 0.01:
            self.setVisible(False)

    def _advance(self):
        self._pos = (self._pos + 0.014) % 1.4
        self.update()

    def paintEvent(self, event):
        if not self._active and self._opacity.opacity() <= 0.01:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        w = float(rect.width())
        h = float(rect.height())
        if w <= 0 or h <= 0:
            return
        radius = h / 2.0
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, w, h, radius, radius)
        p.fillPath(path, QColor("#1e2028"))
        p.setClipPath(path)
        band_w = max(40.0, w * 0.30)
        travel = w + band_w
        x_start = self._pos / 1.4 * travel - band_w
        grad = QLinearGradient(x_start, 0.0, x_start + band_w, 0.0)
        c_start = QColor(self._accent); c_start.setAlpha(0)
        c_mid = QColor(self._accent); c_mid.setAlpha(230)
        c_end = QColor(self._tail); c_end.setAlpha(0)
        grad.setColorAt(0.00, c_start)
        grad.setColorAt(0.50, c_mid)
        grad.setColorAt(1.00, c_end)
        p.fillRect(int(x_start), 0, int(band_w) + 1, int(h), QBrush(grad))


class ProcessingCard(QWidget):
    """
    업로드/처리 중 화면에 나타나는 카드.
    파일명 + 단계 아이콘 + 단계 텍스트 + 진행바 + 퍼센트 라벨을 담습니다.
    페이드 인/아웃 애니메이션으로 부드럽게 나타났다 사라집니다.
    """

    closed = Signal()  # 페이드아웃이 끝나 완전히 숨겨진 순간에 발행

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("processing_card")
        self.setStyleSheet(
            "#processing_card {"
            "  background-color: #1a1c20;"
            "  border: 1px solid #272b38;"
            "  border-radius: 14px;"
            "}"
        )
        self.setMinimumHeight(82)
        self.setMaximumHeight(92)
        self.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(12)

        self.icon_lbl = QLabel("⏳")
        self.icon_lbl.setFixedWidth(24)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setStyleSheet("font-size: 18px; background: transparent;")
        header.addWidget(self.icon_lbl)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.name_lbl = QLabel("처리 중…")
        self.name_lbl.setStyleSheet(
            "color: #e8eaf0; font-size: 13px; font-weight: bold; background: transparent;"
        )
        text_col.addWidget(self.name_lbl)

        self.stage_lbl = QLabel("준비 중")
        self.stage_lbl.setStyleSheet(
            "color: #8b92a5; font-size: 11px; background: transparent;"
        )
        text_col.addWidget(self.stage_lbl)
        header.addLayout(text_col, stretch=1)

        # 퍼센트는 끊기지 않고 카운트업 — 시각적으로 게이지가 차오르는 느낌
        self.percent_lbl = CountUpLabel(self, suffix="%", duration_ms=320)
        self.percent_lbl.setFixedWidth(54)
        self.percent_lbl.setStyleSheet(
            "color: #7c6af7; font-size: 13px; font-weight: bold; background: transparent;"
        )
        header.addWidget(self.percent_lbl)

        layout.addLayout(header)

        self.bar = SmoothProgressBar(self)
        layout.addWidget(self.bar)

        # 페이드 효과
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)
        self._fade_anim = QPropertyAnimation(self._opacity, b"opacity")
        self._fade_anim.setDuration(280)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_anim.finished.connect(self._on_fade_finished)
        self._fading_out = False

        # 자동 닫기 타이머 (완료/실패 후 일정 시간 뒤 페이드아웃)
        self._auto_close_timer = QTimer(self)
        self._auto_close_timer.setSingleShot(True)
        self._auto_close_timer.timeout.connect(self._hide_with_fade)

    # ── Public API ──
    def start(self, filename: str):
        """업로드 시작: 파일명 설정 후 페이드 인 + 불확정 애니메이션 시작."""
        self._auto_close_timer.stop()
        display = filename if len(filename) <= 55 else filename[:53] + "…"
        self.name_lbl.setText(display)
        self.update_stage("prepare")
        self.percent_lbl.reset()
        self.bar.reset()
        self.bar.set_indeterminate(True)
        self._show_with_fade()

    def update_stage(self, stage_key: str, extra: str = ""):
        """단계 변경. 아이콘과 한글 라벨을 동시에 갱신합니다."""
        icon, label = STAGE_META.get(stage_key, ("⏳", stage_key))
        self.icon_lbl.setText(icon)
        if extra:
            self.stage_lbl.setText(f"{label}  ·  {extra}")
        else:
            self.stage_lbl.setText(label)

    def update_percent(self, percent: float):
        """퍼센트 업데이트. 음수면 불확정 모드로 전환."""
        if percent is None or percent < 0:
            self.bar.set_indeterminate(True)
            self.percent_lbl.reset()
        else:
            pct = max(0.0, min(100.0, float(percent)))
            self.bar.set_progress(pct, animate=True)
            self.percent_lbl.set_value(pct)

    def mark_done(self, label_override: str = ""):
        """성공적으로 완료 표시 후 잠시 뒤 자동 페이드아웃."""
        self.icon_lbl.setText(STAGE_META["done"][0])
        self.stage_lbl.setText(label_override or STAGE_META["done"][1])
        self.bar.set_indeterminate(False)
        self.bar.set_progress(100, animate=True)
        self.percent_lbl.set_value(100)
        self._auto_close_timer.start(1600)

    def mark_error(self, msg: str):
        """실패 표시 후 잠시 뒤 자동 페이드아웃."""
        self.icon_lbl.setText(STAGE_META["error"][0])
        clip = msg if len(msg) <= 80 else msg[:78] + "…"
        self.stage_lbl.setText(f"{STAGE_META['error'][1]}: {clip}")
        self.stage_lbl.setStyleSheet(
            "color: #f87171; font-size: 11px; background: transparent;"
        )
        self.bar.set_indeterminate(False)
        self._auto_close_timer.start(3800)

    def hide_now(self):
        """즉시 페이드아웃 시작."""
        self._auto_close_timer.stop()
        self._hide_with_fade()

    # ── 내부 ──
    def _show_with_fade(self):
        # 에러 재사용 대비 스타일 복원
        self.stage_lbl.setStyleSheet(
            "color: #8b92a5; font-size: 11px; background: transparent;"
        )
        self._fading_out = False
        self.setVisible(True)
        self._fade_anim.stop()
        self._fade_anim.setStartValue(self._opacity.opacity())
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.start()

    def _hide_with_fade(self):
        self._fading_out = True
        self._fade_anim.stop()
        self._fade_anim.setStartValue(self._opacity.opacity())
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.start()

    def _on_fade_finished(self):
        if self._fading_out and self._opacity.opacity() <= 0.01:
            self.setVisible(False)
            self.bar.reset()
            self._fading_out = False
            self.closed.emit()


def attach_hover_animation(widget: QWidget, rise: int = 2, duration: int = 140):
    """
    주어진 위젯에 hover 시 살짝 위로 떠오르는 마이크로 인터랙션을 붙입니다.
    위젯은 레이아웃 여백을 갖고 있어야 하며(ContentsMargins),
    ContentsMargins의 top/bottom을 조절해 시각적 이동을 만듭니다.

    실패해도 기능에는 영향 없음 — 조용히 넘어갑니다.
    """
    try:
        layout = widget.layout()
        if layout is None:
            return
        orig = layout.contentsMargins()
        base = orig.top()
        anim = QPropertyAnimation(widget, b"_hover_dummy_")  # 사용되지 않음 (setter 호출용)

        # 쉬운 구현: QTimer + 플래그 대신 enter/leave 직접 처리
        def on_enter(ev):
            layout.setContentsMargins(orig.left(), max(0, base - rise), orig.right(), orig.bottom() + rise)
            QWidget.enterEvent(widget, ev)

        def on_leave(ev):
            layout.setContentsMargins(orig.left(), base, orig.right(), orig.bottom())
            QWidget.leaveEvent(widget, ev)

        widget.enterEvent = on_enter
        widget.leaveEvent = on_leave
        # anim은 가비지 컬렉트 방지용으로만 보관
        widget._hover_anim_ref = anim
    except Exception:
        pass
