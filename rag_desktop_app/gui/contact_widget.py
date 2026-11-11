"""PLAN_14 — 주요 연락처 패널 (대시보드 오른쪽).

- 상단: 검색창 + "＋ 새 연락처" 버튼
- 목록: 클릭 → 기본 메일 앱으로 새 메일 (mailto:)
- 우클릭: 수정 / 삭제 / 메일·전화번호 복사
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QListWidget, QListWidgetItem, QDialog, QFormLayout, QMenu, QMessageBox,
    QApplication,
)
from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QDesktopServices

from gui import icons
from gui.style import TITLE_FONT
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
            lbl.setStyleSheet("color: #556170; font-size: 12px; font-weight: bold; background: transparent;")
            form.addRow(lbl, edit)
        layout.addLayout(form)

        hint = QLabel("메일이나 전화번호 중 하나만 입력해도 됩니다.")
        hint.setObjectName("card_hint")
        layout.addWidget(hint)

        self.error_lbl = QLabel("")
        self.error_lbl.setStyleSheet("color: #8E342B; font-size: 12px; background: transparent;")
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


# 이름 첫 글자 동그라미 색 (배경, 글자) — 이름별로 고정
_AVATAR_COLORS = [
    ("#1F2B3A", "#F7F9FB"),
    ("#E2F1EA", "#2C5E46"),
    ("#F8EBD8", "#7A4A0E"),
    ("#F7E1DE", "#8E342B"),
    ("#E2E8F2", "#2D4A7A"),
]


class ContactRow(QWidget):
    """연락처 한 줄 — 이니셜 · 이름/메일/번호 · 메일(또는 복사) 버튼."""

    def __init__(self, contact: ContactSchema, on_action):
        super().__init__()
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 10, 6, 10)
        row.setSpacing(12)

        bg, fg = _AVATAR_COLORS[sum(map(ord, contact.name)) % len(_AVATAR_COLORS)]
        avatar = QLabel(contact.name[:1])
        avatar.setFixedSize(40, 40)
        avatar.setAlignment(Qt.AlignCenter)
        avatar.setStyleSheet(
            f"background: {bg}; color: {fg}; border-radius: 20px;"
            f"font-family: {TITLE_FONT}; font-size: 16px; font-weight: bold;"
        )
        avatar.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        row.addWidget(avatar)

        col = QVBoxLayout()
        col.setSpacing(2)
        name = QLabel(contact.name)
        name.setStyleSheet("font-size: 14px; font-weight: bold; background: transparent;")
        col.addWidget(name)
        for line in (contact.email, contact.phone):
            if line:
                sub = QLabel(line)
                sub.setStyleSheet("font-size: 12px; color: #556170; background: transparent;")
                col.addWidget(sub)
        for i in range(col.count()):
            col.itemAt(i).widget().setAttribute(Qt.WA_TransparentForMouseEvents, True)
        row.addLayout(col, stretch=1)

        btn = QPushButton()
        btn.setObjectName("round_icon_btn")
        btn.setFixedSize(40, 40)
        btn.setCursor(Qt.PointingHandCursor)
        if contact.email:
            btn.setIcon(icons.icon("mail", "#2F5D8A"))
            btn.setToolTip(f"{contact.email}로 메일 보내기")
        else:
            btn.setIcon(icons.icon("copy", "#556170"))
            btn.setToolTip("전화번호 복사")
        btn.setIconSize(icons.icon_size(18))
        btn.clicked.connect(lambda: on_action(contact))
        row.addWidget(btn)


class ContactPanel(QWidget):
    """대시보드 오른쪽 주요 연락처 패널."""

    status_updated = Signal(str)
    mail_sent = Signal()  # M3: 메일 보낸 뒤 followup_card 갱신용

    def __init__(self):
        super().__init__()
        self.setObjectName("section_card")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("주요 연락처")
        title.setObjectName("card_title")
        self.count_lbl = QLabel("0명")
        self.count_lbl.setObjectName("tag_badge")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.count_lbl)
        layout.addLayout(header)

        pill = QWidget()
        pill.setObjectName("search_pill")
        pill.setAttribute(Qt.WA_StyledBackground, True)
        pill.setFixedHeight(44)
        pill_row = QHBoxLayout(pill)
        pill_row.setContentsMargins(14, 0, 14, 0)
        pill_row.setSpacing(8)
        glass = QLabel()
        glass.setPixmap(icons.pixmap("search", "#556170", 16))
        pill_row.addWidget(glass)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("이름 · 메일 · 번호 검색")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh)
        pill_row.addWidget(self.search_input, stretch=1)
        layout.addWidget(pill)

        add_btn = QPushButton("  새 연락처")
        add_btn.setObjectName("pill_primary")
        add_btn.setIcon(icons.icon("plus", "#FFFFFF"))
        add_btn.setFixedHeight(44)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._on_add)
        layout.addWidget(add_btn)

        self.list = QListWidget()
        self.list.setObjectName("contact_list")
        self.list.setCursor(Qt.PointingHandCursor)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._on_context_menu)
        self.list.itemClicked.connect(self._on_clicked)
        layout.addWidget(self.list, stretch=1)

        self.empty_lbl = QLabel("")
        self.empty_lbl.setObjectName("empty_hint")
        self.empty_lbl.setAlignment(Qt.AlignCenter)
        self.empty_lbl.setWordWrap(True)
        layout.addWidget(self.empty_lbl, stretch=1)

        self.tip_lbl = QLabel("클릭하면 메일 도우미 · 우클릭으로 수정/삭제")
        self.tip_lbl.setObjectName("card_hint")
        self.tip_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.tip_lbl)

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
            item = QListWidgetItem()
            item.setData(Qt.UserRole, c)
            row = ContactRow(c, self._open_contact)
            item.setSizeHint(row.sizeHint())
            self.list.addItem(item)
            self.list.setItemWidget(item, row)

        self.count_lbl.setText(f"{len(contacts)}명")
        has_any = bool(contacts)
        self.list.setVisible(has_any)
        self.empty_lbl.setVisible(not has_any)
        self.tip_lbl.setVisible(has_any)  # 연락처가 있을 때만 사용법 안내
        self.empty_lbl.setText(
            f"'{query.strip()}' 검색 결과가 없어요" if query.strip() else "아직 연락처가 없어요\n＋ 새 연락처로 추가하세요"
        )

    # ── 동작 ────────────────────────────────────────────────────────────────

    def _on_add(self):
        dlg = ContactDialog(self)
        if dlg.exec() == QDialog.Accepted and dlg.saved:
            self.refresh()
            self.status_updated.emit(f"연락처 저장: {dlg.saved.name}")

    def _on_clicked(self, item: QListWidgetItem):
        self._open_contact(item.data(Qt.UserRole))

    def _open_contact(self, contact: ContactSchema):
        """메일 주소가 있으면 메일 도우미, 없으면 전화번호 복사."""
        if contact.email:
            from gui.mail_compose_dialog import MailComposeDialog
            self.status_updated.emit(f"{contact.name}에게 메일 쓰기")
            dlg = MailComposeDialog(contact, self.window())
            if dlg.exec() == QDialog.Accepted:
                self.mail_sent.emit()
        else:
            QApplication.clipboard().setText(contact.phone or "")
            self.status_updated.emit(f"{contact.name}: 메일 주소가 없어 전화번호를 복사했습니다")

    def _on_context_menu(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        contact: ContactSchema = item.data(Qt.UserRole)
        menu = QMenu(self)
        act_mail = menu.addAction("메일 도우미로 쓰기")
        act_mail.setEnabled(bool(contact.email))
        act_mailto = menu.addAction("메일 앱으로 바로 열기")
        act_mailto.setEnabled(bool(contact.email))
        act_copy_mail = menu.addAction("메일 주소 복사")
        act_copy_mail.setEnabled(bool(contact.email))
        act_copy_phone = menu.addAction("전화번호 복사")
        act_copy_phone.setEnabled(bool(contact.phone))
        menu.addSeparator()
        act_edit = menu.addAction("수정")
        act_delete = menu.addAction("삭제")

        chosen = menu.exec(self.list.mapToGlobal(pos))
        if chosen is act_mail:
            self._open_contact(contact)
        elif chosen is act_mailto:
            QDesktopServices.openUrl(QUrl(mailto_url(contact)))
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
