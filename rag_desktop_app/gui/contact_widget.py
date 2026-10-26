"""PLAN_14 — 주요 연락처 패널 (대시보드 오른쪽).

- 상단: 검색창 + "＋ 새 연락처" 버튼
- 목록: 클릭 → 기본 메일 앱으로 새 메일 (mailto:)
- 우클릭: 수정 / 삭제 / 메일·전화번호 복사
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QListWidget, QListWidgetItem, QDialog, QFormLayout, QMenu, QMessageBox,
    QApplication, QFrame,
)
from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QDesktopServices

from schemas import ContactSchema
from services.contact_service import (
    add_contact, update_contact, delete_contact, list_contacts, validate_contact, mailto_url,
)


class ContactDialog(QDialog):
    """새 연락처 / 수정 팝업 — 이름, 메일, 전화번호."""

    def __init__(self, parent=None, contact: ContactSchema = None):
        super().__init__(parent)
        self._contact = contact
        self.saved: ContactSchema = None
        self.setWindowTitle("연락처 수정" if contact else "새 연락처")
        self.setModal(True)
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        title = QLabel("연락처 수정" if contact else "새 연락처 추가")
        title.setObjectName("card_title")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.name_edit = QLineEdit(contact.name if contact else "")
        self.name_edit.setPlaceholderText("홍길동")
        self.email_edit = QLineEdit((contact.email or "") if contact else "")
        self.email_edit.setPlaceholderText("name@example.com")
        self.phone_edit = QLineEdit((contact.phone or "") if contact else "")
        self.phone_edit.setPlaceholderText("010-1234-5678")
        for label, edit in (("이름", self.name_edit), ("메일", self.email_edit), ("전화번호", self.phone_edit)):
            lbl = QLabel(label)
            lbl.setStyleSheet("color: #7A6E64; font-size: 12px; font-weight: bold; background: transparent;")
            form.addRow(lbl, edit)
        layout.addLayout(form)

        hint = QLabel("메일이나 전화번호 중 하나만 입력해도 됩니다.")
        hint.setObjectName("card_hint")
        layout.addWidget(hint)

        self.error_lbl = QLabel("")
        self.error_lbl.setStyleSheet("color: #A50E0E; font-size: 12px; background: transparent;")
        self.error_lbl.setVisible(False)
        layout.addWidget(self.error_lbl)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel = QPushButton("취소")
        cancel.setObjectName("action_btn")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        save = QPushButton("저장")
        save.setObjectName("action_btn_primary")
        save.setCursor(Qt.PointingHandCursor)
        save.setDefault(True)
        save.clicked.connect(self._on_save)
        btn_row.addWidget(cancel)
        btn_row.addWidget(save)
        layout.addLayout(btn_row)

        self.name_edit.setFocus()

    def _on_save(self):
        name, email, phone = self.name_edit.text(), self.email_edit.text(), self.phone_edit.text()
        try:
            validate_contact(name, email, phone)
            if self._contact:
                self.saved = update_contact(self._contact.id, name, email, phone)
            else:
                self.saved = add_contact(name, email, phone)
        except ValueError as exc:
            self.error_lbl.setText(str(exc))
            self.error_lbl.setVisible(True)
            return
        self.accept()


class ContactPanel(QWidget):
    """대시보드 오른쪽 주요 연락처 패널."""

    status_updated = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("section_card")
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("주요 연락처")
        title.setObjectName("card_title")
        self.count_lbl = QLabel("0")
        self.count_lbl.setStyleSheet(
            "background: #FDFBF7; color: #7A6E64; border-radius: 10px;"
            "padding: 2px 10px; font-size: 11px; font-weight: bold; border: 1px solid #D4C9B5;"
        )
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.count_lbl)
        layout.addLayout(header)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("search_bar")
        self.search_input.setStyleSheet("min-width: 0px;")
        self.search_input.setPlaceholderText("🔍  이름 · 메일 · 번호 검색")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh)
        layout.addWidget(self.search_input)

        add_btn = QPushButton("＋  새 연락처")
        add_btn.setObjectName("action_btn_primary")
        add_btn.setFixedHeight(38)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._on_add)
        layout.addWidget(add_btn)

        div = QFrame()
        div.setObjectName("divider")
        div.setFrameShape(QFrame.HLine)
        layout.addWidget(div)

        self.list = QListWidget()
        self.list.setCursor(Qt.PointingHandCursor)
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._on_context_menu)
        self.list.itemClicked.connect(self._on_clicked)
        layout.addWidget(self.list, stretch=1)

        self.empty_lbl = QLabel("")
        self.empty_lbl.setObjectName("empty_hint")
        self.empty_lbl.setAlignment(Qt.AlignCenter)
        self.empty_lbl.setWordWrap(True)
        layout.addWidget(self.empty_lbl)

        tip = QLabel("클릭하면 메일 쓰기 · 우클릭하면 수정/삭제")
        tip.setObjectName("card_hint")
        tip.setAlignment(Qt.AlignCenter)
        layout.addWidget(tip)

    # ── 데이터 ──────────────────────────────────────────────────────────────

    def refresh(self, *args):
        query = self.search_input.text()
        try:
            contacts = list_contacts(query)
        except Exception as exc:   # DB 미초기화 등 — 패널만 비우고 앱은 계속
            contacts = []
            self.status_updated.emit(f"연락처 로드 실패: {exc}")

        self.list.clear()
        for c in contacts:
            lines = [c.name] + [x for x in (c.email, c.phone) if x]
            item = QListWidgetItem("\n".join(lines))
            item.setData(Qt.UserRole, c)
            item.setToolTip(f"{c.email}로 메일 보내기" if c.email else "메일 주소 없음 — 우클릭으로 번호 복사")
            self.list.addItem(item)

        self.count_lbl.setText(str(len(contacts)))
        has_any = bool(contacts)
        self.list.setVisible(has_any)
        self.empty_lbl.setVisible(not has_any)
        self.empty_lbl.setText(
            f"'{query.strip()}' 검색 결과가 없습니다" if query.strip() else "아직 연락처가 없습니다\n＋ 새 연락처로 추가하세요"
        )

    # ── 동작 ────────────────────────────────────────────────────────────────

    def _on_add(self):
        dlg = ContactDialog(self)
        if dlg.exec() == QDialog.Accepted and dlg.saved:
            self.refresh()
            self.status_updated.emit(f"연락처 저장: {dlg.saved.name}")

    def _on_clicked(self, item: QListWidgetItem):
        contact: ContactSchema = item.data(Qt.UserRole)
        url = mailto_url(contact)
        if url:
            QDesktopServices.openUrl(QUrl(url))
            self.status_updated.emit(f"{contact.name}에게 메일 쓰기")
        else:
            QApplication.clipboard().setText(contact.phone or "")
            self.status_updated.emit(f"{contact.name}: 메일 주소가 없어 전화번호를 복사했습니다")

    def _on_context_menu(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        contact: ContactSchema = item.data(Qt.UserRole)
        menu = QMenu(self)
        act_mail = menu.addAction("메일 보내기")
        act_mail.setEnabled(bool(contact.email))
        act_copy_mail = menu.addAction("메일 주소 복사")
        act_copy_mail.setEnabled(bool(contact.email))
        act_copy_phone = menu.addAction("전화번호 복사")
        act_copy_phone.setEnabled(bool(contact.phone))
        menu.addSeparator()
        act_edit = menu.addAction("수정")
        act_delete = menu.addAction("삭제")

        chosen = menu.exec(self.list.mapToGlobal(pos))
        if chosen is act_mail:
            self._on_clicked(item)
        elif chosen is act_copy_mail:
            QApplication.clipboard().setText(contact.email)
        elif chosen is act_copy_phone:
            QApplication.clipboard().setText(contact.phone)
        elif chosen is act_edit:
            dlg = ContactDialog(self, contact)
            if dlg.exec() == QDialog.Accepted:
                self.refresh()
        elif chosen is act_delete:
            ok = QMessageBox.question(self, "연락처 삭제", f"'{contact.name}' 연락처를 삭제할까요?")
            if ok == QMessageBox.Yes:
                delete_contact(contact.id)
                self.refresh()
                self.status_updated.emit(f"연락처 삭제: {contact.name}")
