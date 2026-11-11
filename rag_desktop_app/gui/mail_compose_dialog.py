"""PLAN_15 M1 — 메일 쓰기 창.

왼쪽: 받는 사람 · 보내는 사람 · 상황 · 핵심 내용 · 말투 · AI 다듬기
오른쪽: 제목 · 본문 · 첨부(추천 · 견적서 생성 · 파일 추가) · 보내기 전 검수 · 보내기

초안·검수 로직은 core/mail_composer.py, 첨부는 services/mail_service.py (Qt 비의존).
"""
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

from datetime import date

from PySide6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QButtonGroup, QScrollArea, QFrame,
    QFileDialog, QMessageBox, QApplication, QCheckBox, QDateEdit,
)
from PySide6.QtCore import Qt, QTimer, QUrl, QDate
from PySide6.QtGui import QDesktopServices

from config import load_settings, save_settings
from core import mail_composer as mc
from gui import icons
from schemas import ContactSchema
from services import mail_service
from services import followup_service

_ACCENT = "#2F5D8A"
_LEVEL_COLOR = {"error": "#B5473C", "warning": "#B9771F", "info": "#5F6B79"}


def _section(title: str) -> QLabel:
    lbl = QLabel(title)
    lbl.setStyleSheet("color: #556170; font-size: 12px; font-weight: bold; background: transparent;")
    return lbl


def _card() -> QWidget:
    w = QWidget()
    w.setObjectName("section_card")
    w.setAttribute(Qt.WA_StyledBackground, True)
    return w


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w:
            w.hide()            # deleteLater 전까지 화면에 남아 겹치는 것 방지
            w.setParent(None)
            w.deleteLater()
        elif item.layout():
            _clear(item.layout())


class MailComposeDialog(QDialog):
    def __init__(self, contact: ContactSchema = None, parent=None):
        super().__init__(parent)
        self._contact = contact
        self._situation = "quote"
        self._tone = "정중하게"
        self._values: Dict[str, str] = {}
        self._attachments: List[Path] = []
        self._programmatic = False
        self._user_edited = False
        self._followup_date_user_edited = False
        self._worker = None
        self._suggest_timer = QTimer(self, singleShot=True, interval=350)
        self._suggest_timer.timeout.connect(self._refresh_suggestions)

        self.setWindowTitle("메일 쓰기")
        self.setMinimumSize(1080, 720)
        self.setStyleSheet("QDialog { background: #ECEFF2; }")
        self._setup_ui()
        self._rebuild_fields()
        self._refresh_attachments()
        self._apply_draft()
        self._reset_followup_defaults()

    # ── UI ──────────────────────────────────────────────────────────────────

    def _setup_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        # 왼쪽 패널
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.NoFrame)
        left_scroll.setFixedWidth(370)
        left = _card()
        left_scroll.setWidget(left)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(20, 20, 20, 20)
        lv.setSpacing(10)

        title = QLabel("메일 도우미")
        title.setObjectName("card_title")
        lv.addWidget(title)

        lv.addWidget(_section("받는 사람"))
        self.to_edit = QLineEdit(self._contact.email if self._contact and self._contact.email else "")
        self.to_edit.setPlaceholderText("name@example.com")
        self.to_edit.textChanged.connect(self._run_check)
        lv.addWidget(self.to_edit)
        if self._contact:
            who = QLabel(self._contact.name)
            who.setObjectName("card_hint")
            lv.addWidget(who)

        lv.addWidget(_section("보내는 사람 (내 이름)"))
        self.sender_edit = QLineEdit(load_settings().get("mail_sender_name", ""))
        self.sender_edit.setPlaceholderText("예: 허태량")
        self.sender_edit.textChanged.connect(self._on_input_changed)
        lv.addWidget(self.sender_edit)

        lv.addSpacing(4)
        lv.addWidget(_section("상황"))
        grid = QGridLayout()
        grid.setSpacing(6)
        self._sit_group = QButtonGroup(self)
        for i, (key, sit) in enumerate(mc.SITUATIONS.items()):
            b = QPushButton(sit.label)
            b.setObjectName("chip_btn")
            b.setCheckable(True)
            b.setFixedHeight(34)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(key == self._situation)
            b.clicked.connect(lambda _, k=key: self._on_situation(k))
            self._sit_group.addButton(b)
            grid.addWidget(b, i // 2, i % 2)
        lv.addLayout(grid)

        lv.addSpacing(4)
        lv.addWidget(_section("핵심 내용"))
        self._fields_form = QFormLayout()
        self._fields_form.setSpacing(8)
        self._fields_form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lv.addLayout(self._fields_form)

        lv.addSpacing(4)
        lv.addWidget(_section("말투"))
        tones = QGridLayout()
        tones.setSpacing(6)
        self._tone_group = QButtonGroup(self)
        for i, tone in enumerate(mc.TONES):
            b = QPushButton(tone)
            b.setObjectName("chip_btn")
            b.setCheckable(True)
            b.setFixedHeight(34)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(tone == self._tone)
            b.clicked.connect(lambda _, t=tone: self._on_tone(t))
            self._tone_group.addButton(b)
            tones.addWidget(b, i // 2, i % 2)
        lv.addLayout(tones)

        lv.addSpacing(8)
        self.ai_btn = QPushButton("  AI로 문장 다듬기")
        self.ai_btn.setObjectName("action_btn")
        self.ai_btn.setIcon(icons.icon("sparkle", _ACCENT))
        self.ai_btn.setFixedHeight(42)
        self.ai_btn.setCursor(Qt.PointingHandCursor)
        self.ai_btn.clicked.connect(self._on_ai)
        lv.addWidget(self.ai_btn)
        self.ai_status = QLabel("로컬 AI가 말투만 다듬어요 · 숫자·날짜·주소는 바꾸지 않아요")
        self.ai_status.setObjectName("card_hint")
        self.ai_status.setWordWrap(True)
        lv.addWidget(self.ai_status)
        lv.addStretch()
        root.addWidget(left_scroll)

        # 오른쪽 패널
        right = QVBoxLayout()
        right.setSpacing(12)

        editor = _card()
        ev = QVBoxLayout(editor)
        ev.setContentsMargins(20, 18, 20, 18)
        ev.setSpacing(8)
        ev.addWidget(_section("제목"))
        self.subject_edit = QLineEdit()
        self.subject_edit.textChanged.connect(self._on_text_edited)
        ev.addWidget(self.subject_edit)
        ev.addWidget(_section("본문"))
        self.body_edit = QPlainTextEdit()
        self.body_edit.setStyleSheet("QPlainTextEdit { background: #F5F7F9; border: 1px solid #CED6DF; "
                                     "border-radius: 12px; padding: 12px; font-size: 14px; }")
        self.body_edit.textChanged.connect(self._on_text_edited)
        ev.addWidget(self.body_edit, stretch=1)

        self.regen_row = QWidget()
        rr = QHBoxLayout(self.regen_row)
        rr.setContentsMargins(0, 0, 0, 0)
        note = QLabel("직접 고친 내용이 있어서 초안을 자동으로 바꾸지 않았어요")
        note.setObjectName("card_hint")
        rr.addWidget(note, stretch=1)
        regen = QPushButton("초안 다시 만들기")
        regen.setObjectName("chip_btn")
        regen.setFixedHeight(30)
        regen.setCursor(Qt.PointingHandCursor)
        regen.clicked.connect(self._force_redraft)
        rr.addWidget(regen)
        self.regen_row.setVisible(False)
        ev.addWidget(self.regen_row)
        right.addWidget(editor, stretch=1)

        # 첨부
        attach = _card()
        av = QVBoxLayout(attach)
        av.setContentsMargins(20, 14, 20, 14)
        av.setSpacing(8)
        ah = QHBoxLayout()
        ah.addWidget(_section("첨부"))
        ah.addStretch()
        self.quote_btn = QPushButton("견적서 파일 만들기")
        self.quote_btn.setObjectName("chip_btn")
        self.quote_btn.setFixedHeight(30)
        self.quote_btn.setCursor(Qt.PointingHandCursor)
        self.quote_btn.clicked.connect(self._on_make_quote)
        ah.addWidget(self.quote_btn)
        add_btn = QPushButton("파일 추가")
        add_btn.setObjectName("chip_btn")
        add_btn.setFixedHeight(30)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._on_add_files)
        ah.addWidget(add_btn)
        av.addLayout(ah)
        self._attach_row = QHBoxLayout()
        self._attach_row.setSpacing(6)
        av.addLayout(self._attach_row)
        self._suggest_row = QHBoxLayout()
        self._suggest_row.setSpacing(6)
        av.addLayout(self._suggest_row)
        right.addWidget(attach)

        # 검수
        checks = _card()
        cv = QVBoxLayout(checks)
        cv.setContentsMargins(20, 14, 20, 14)
        cv.setSpacing(6)
        cv.addWidget(_section("보내기 전 검수"))
        self._check_list = QVBoxLayout()
        self._check_list.setSpacing(4)
        cv.addLayout(self._check_list)
        right.addWidget(checks)

        # 버튼
        # 회신 대기 체크박스 + 날짜
        followup_row = QHBoxLayout()
        self._followup_chk = QCheckBox("회신 기다리기")
        self._followup_chk.setStyleSheet("color: #556170; font-size: 12px;")
        self._followup_date = QDateEdit()
        self._followup_date.setCalendarPopup(True)
        self._followup_date.setDisplayFormat("yyyy-MM-dd")
        self._followup_date.setFixedHeight(32)
        self._followup_chk.toggled.connect(self._followup_date.setVisible)
        self._followup_date.dateChanged.connect(lambda _: setattr(self, "_followup_date_user_edited", True))
        followup_row.addWidget(self._followup_chk)
        followup_row.addWidget(self._followup_date)
        followup_row.addStretch()
        right.addLayout(followup_row)

        bottom = QHBoxLayout()
        bottom.addStretch()
        copy_btn = QPushButton("복사")
        copy_btn.setObjectName("action_btn")
        copy_btn.setFixedHeight(44)
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.clicked.connect(self._on_copy)
        bottom.addWidget(copy_btn)
        self.send_btn = QPushButton("  메일 앱으로 보내기")
        self.send_btn.setObjectName("pill_primary")
        self.send_btn.setIcon(icons.icon("mail", "#FFFFFF"))
        self.send_btn.setFixedHeight(44)
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.clicked.connect(self._on_send)
        bottom.addWidget(self.send_btn)
        right.addLayout(bottom)

        root.addLayout(right, stretch=1)

    def _rebuild_fields(self):
        _clear(self._fields_form)
        for f in mc.SITUATIONS[self._situation].fields:
            edit = QLineEdit(self._values.get(f.key, ""))
            edit.setPlaceholderText(f.placeholder)
            edit.textChanged.connect(lambda text, k=f.key: self._on_field(k, text))
            lbl = QLabel(f.label)
            lbl.setStyleSheet("color: #556170; font-size: 12px; background: transparent;")
            self._fields_form.addRow(lbl, edit)
        self.quote_btn.setVisible(self._situation == "quote")

    # ── 초안 ────────────────────────────────────────────────────────────────

    def _current_draft(self) -> mc.Draft:
        return mc.build_draft(self._situation, self._values, self._tone,
                              self._contact.name if self._contact else "", self.sender_edit.text())

    def _set_text(self, subject: str, body: str):
        self._programmatic = True
        self.subject_edit.setText(subject)
        self.body_edit.setPlainText(body)
        self._programmatic = False
        self._run_check()

    def _apply_draft(self):
        if self._user_edited:
            self.regen_row.setVisible(True)
        else:
            d = self._current_draft()
            self._set_text(d.subject, d.body)
        self._suggest_timer.start()

    def _force_redraft(self):
        self._user_edited = False
        self.regen_row.setVisible(False)
        self._apply_draft()

    def _on_situation(self, key: str):
        self._situation = key
        self._rebuild_fields()
        self._apply_draft()
        self._reset_followup_defaults()

    def _on_tone(self, tone: str):
        self._tone = tone
        self._apply_draft()

    def _on_field(self, key: str, text: str):
        self._values[key] = text
        self._apply_draft()
        if key == "due":
            self._recalc_due_date()

    def _on_input_changed(self, *args):
        self._apply_draft()

    def _on_text_edited(self):
        if not self._programmatic:
            self._user_edited = True
        self._run_check()

    # ── AI ──────────────────────────────────────────────────────────────────

    def _on_ai(self):
        if self._worker is not None and self._worker.isRunning():
            return
        from gui.workers import MailDraftWorker
        draft = mc.Draft(self.subject_edit.text(), self.body_edit.toPlainText())
        self._worker = MailDraftWorker(draft, self._tone)
        self._worker.draft_ready.connect(self._on_ai_ready)
        self._worker.failed.connect(self._on_ai_failed)
        self._worker.finished.connect(lambda: self._ai_busy(False))
        self._ai_busy(True)
        self._worker.start()

    def _ai_busy(self, busy: bool):
        self.ai_btn.setEnabled(not busy)
        self.ai_btn.setText("  AI가 다듬는 중…" if busy else "  AI로 문장 다듬기")
        if busy:
            self.ai_status.setText("처음 한 번은 모델을 불러오느라 시간이 걸려요")

    def _on_ai_ready(self, draft):
        self._set_text(draft.subject, draft.body)
        self._user_edited = True
        self.ai_status.setText("✓ AI가 다듬었어요 — 마음에 들지 않으면 '초안 다시 만들기'")
        self.regen_row.setVisible(True)

    def _on_ai_failed(self, reason: str):
        self.ai_status.setText(reason)

    # ── 첨부 ────────────────────────────────────────────────────────────────

    def _attach(self, path: Path):
        path = Path(path)
        if path not in self._attachments:
            self._attachments.append(path)
        self._refresh_attachments()
        self._refresh_suggestions()
        self._run_check()

    def _detach(self, path: Path):
        self._attachments = [p for p in self._attachments if p != path]
        self._refresh_attachments()
        self._refresh_suggestions()
        self._run_check()

    def _refresh_attachments(self):
        _clear(self._attach_row)
        if not self._attachments:
            empty = QLabel("첨부한 파일이 없어요")
            empty.setObjectName("card_hint")
            self._attach_row.addWidget(empty)
        for p in self._attachments:
            chip = QPushButton(f"{p.name}   ✕")
            chip.setObjectName("chip_btn")
            chip.setFixedHeight(30)
            chip.setToolTip(f"{p}\n누르면 첨부에서 빼요")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _, x=p: self._detach(x))
            self._attach_row.addWidget(chip)
        self._attach_row.addStretch()

    def _refresh_suggestions(self):
        _clear(self._suggest_row)
        text = " ".join(self._values.values()) + " " + self.subject_edit.text()
        try:
            docs = mail_service.suggest_documents(text)
        except Exception:
            docs = []
        attached = {p.name for p in self._attachments}
        docs = [d for d in docs if d.filename not in attached]
        if not docs:
            return
        hint = QLabel("내 문서 추천")
        hint.setObjectName("card_hint")
        self._suggest_row.addWidget(hint)
        for doc in docs[:3]:
            b = QPushButton(f"＋ {doc.filename}")
            b.setObjectName("chip_btn")
            b.setFixedHeight(30)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, d=doc: self._attach_doc(d))
            self._suggest_row.addWidget(b)
        self._suggest_row.addStretch()

    def _attach_doc(self, doc):
        try:
            self._attach(mail_service.export_document(doc))
        except OSError as exc:
            QMessageBox.warning(self, "첨부 실패", f"문서를 꺼내지 못했어요: {exc}")

    def _on_add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "첨부할 파일 선택", str(Path.home()))
        for p in paths:
            self._attach(Path(p))

    def _on_make_quote(self):
        v = self._values
        try:
            path = mail_service.create_quote_file(
                self._contact.name if self._contact else "", v.get("item", ""),
                v.get("amount", ""), v.get("due", ""))
        except Exception as exc:
            QMessageBox.warning(self, "견적서 만들기 실패", str(exc))
            return
        self._attach(path)
        self.ai_status.setText(f"✓ 견적서를 만들어 첨부했어요: {path.name}")

    # ── 검수 · 보내기 ───────────────────────────────────────────────────────

    def _issues(self):
        return mc.check(self.to_edit.text(), self.subject_edit.text(),
                        self.body_edit.toPlainText(), [str(p) for p in self._attachments])

    def _run_check(self, *args):
        if not hasattr(self, "_check_list"):
            return
        issues = self._issues()
        _clear(self._check_list)
        if not issues:
            ok = QLabel("✓  문제 없어요 — 보낼 준비가 됐어요")
            ok.setStyleSheet("color: #2C5E46; font-size: 13px; font-weight: bold; background: transparent;")
            self._check_list.addWidget(ok)
        for issue in issues:
            row = QLabel(f"●  {issue.message}")
            row.setWordWrap(True)
            row.setStyleSheet(f"color: {_LEVEL_COLOR[issue.level]}; font-size: 13px; background: transparent;")
            self._check_list.addWidget(row)
        self.send_btn.setEnabled(mc.can_send(issues))

    def _remember_sender(self):
        name = self.sender_edit.text().strip()
        settings = load_settings()
        if name and settings.get("mail_sender_name") != name:
            settings["mail_sender_name"] = name
            try:
                save_settings(settings)
            except OSError:
                pass

    def _on_copy(self):
        QApplication.clipboard().setText(f"{self.subject_edit.text()}\n\n{self.body_edit.toPlainText()}")
        self.ai_status.setText("✓ 제목과 본문을 복사했어요")

    def _reset_followup_defaults(self):
        checked = followup_service.should_followup(self._situation)
        self._followup_chk.setChecked(checked)
        self._followup_date_user_edited = False
        self._recalc_due_date()
        self._followup_date.setVisible(checked)

    def _recalc_due_date(self):
        """'due' 입력칸 값에서 날짜 파싱, 없으면 상황별 기본값. 사용자가 직접 바꿨으면 무시."""
        if self._followup_date_user_edited:
            return
        due_text = self._values.get("due", "")
        due = followup_service.parse_due(due_text, date.today(), self._situation)
        self._followup_date_user_edited = False  # parse 후 dateChanged 신호 무시
        self._followup_date.setDate(QDate(due.year, due.month, due.day))
        self._followup_date_user_edited = False

    def _on_send(self):
        issues = self._issues()
        warnings = [i for i in issues if i.level == "warning"]
        if warnings:
            msg = "\n".join(f"• {i.message}" for i in warnings)
            if QMessageBox.question(self, "확인할 점이 있어요", f"{msg}\n\n그래도 보낼까요?") != QMessageBox.Yes:
                return
        self._remember_sender()
        QDesktopServices.openUrl(QUrl(mc.mailto_url(
            self.to_edit.text(), self.subject_edit.text(), self.body_edit.toPlainText())))
        if self._attachments:
            if sys.platform == "darwin":
                subprocess.run(["open", "-R", *map(str, self._attachments)], check=False)
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._attachments[0].parent)))
            QMessageBox.information(
                self, "첨부 파일",
                f"메일 앱이 열렸어요.\n첨부 파일 {len(self._attachments)}개를 Finder에서 메일 창으로 끌어다 놓아 주세요.")
        if self._followup_chk.isChecked():
            try:
                qd = self._followup_date.date()
                followup_service.create(
                    to_email=self.to_edit.text(),
                    subject=self.subject_edit.text(),
                    situation=self._situation,
                    due_date=date(qd.year(), qd.month(), qd.day()),
                    contact_id=self._contact.id if self._contact else None,
                )
            except Exception:
                QMessageBox.warning(self, "알림", "업무 상태를 저장하지 못했어요.")
        self.accept()
