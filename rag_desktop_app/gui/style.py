"""
웜 스튜디오 테마 (UI 시안 C).

Color palette:
  bg-page     #F4EEE4   warm paper — 메인 배경
  bg-card     #FFFCF7   cream white — 카드 / 패널
  bg-inner    #FAF5EC   soft cream — 입력창 · 카드 안쪽
  bg-hover    #EFE2CF   sand — hover / 아이콘 바탕
  sidebar     #2E2622   espresso — 사이드바 · 강조 카드
  sidebar-act #4A3B33   사이드바 선택 항목

  accent      #7A5534   walnut — 주요 버튼 · 링크
  accent-dk   #6A4A2D   hover
  green       #4F7A3A / bg #E7F0DD / text #3B5E2B
  amber       #C28A2C / bg #F7EBD3 / text #7A4E0E
  red         #B4442E / bg #F6E3DC / text #8E3A26

  text-1      #2B231F   본문
  text-2      #6B5E55   보조
  text-3      #7D6F65   흐린 글자 (카드 위 4.5:1 이상)

  border      #E0D4C2   입력 테두리
  border-s    #E6DCCD   카드 테두리

  serif       Nanum Myeongjo → 제목 · 숫자
"""

SERIF = '"Nanum Myeongjo", "Noto Serif KR", "AppleMyungjo", serif'

STYLESHEET = """
/* ══════════════════════════════
   GLOBAL
══════════════════════════════ */
* {
    font-family: "Apple SD Gothic Neo", "Malgun Gothic", "Segoe UI", sans-serif;
    font-size: 14px;
}

QWidget {
    background-color: #F4EEE4;
    color: #2B231F;
    border: none;
    outline: none;
}

QMainWindow {
    background-color: #F4EEE4;
}

/* ══════════════════════════════
   SIDEBAR
══════════════════════════════ */
#sidebar {
    background-color: #2E2622;
}

#sidebar QLabel {
    background-color: transparent;
}

#logo_box {
    background-color: #E9D8BF;
    border-radius: 11px;
}

#logo_letter {
    color: #2E2622;
    font-family: __SERIF__;
    font-size: 18px;
    font-weight: bold;
    background: transparent;
}

#app_name {
    color: #F1E8DA;
    font-family: __SERIF__;
    font-size: 16px;
    font-weight: bold;
}

#app_sub {
    color: #C9BBAA;
    font-size: 11px;
}

#section_label {
    color: #C9BBAA;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 1px;
    padding: 0px 12px;
}

#nav_btn {
    background-color: transparent;
    color: #E3D7C6;
    border: none;
    border-radius: 10px;
    padding: 10px 12px;
    text-align: left;
    font-size: 14px;
}

#nav_btn:hover {
    background-color: #3B302A;
    color: #FFF6EA;
}

#nav_btn_active {
    background-color: #4A3B33;
    color: #FFF6EA;
    border: none;
    border-radius: 10px;
    padding: 10px 12px;
    text-align: left;
    font-size: 14px;
    font-weight: bold;
}

#privacy_badge {
    background-color: #3B302A;
    border-radius: 12px;
}

#privacy_badge QLabel {
    background-color: transparent;
    color: #D7E8C8;
    font-size: 12px;
}

/* ══════════════════════════════
   HEADER
══════════════════════════════ */
#header_bar {
    background-color: #F4EEE4;
}

#page_title {
    color: #2B231F;
    font-family: __SERIF__;
    font-size: 26px;
    font-weight: bold;
    background: transparent;
}

#page_subtitle {
    color: #6B5E55;
    font-size: 13px;
    background: transparent;
}

#search_pill {
    background-color: #FFFCF7;
    border: 1px solid #E0D4C2;
    border-radius: 22px;
}

#search_pill QLabel {
    background: transparent;
}

#search_pill QLineEdit {
    background: transparent;
    border: none;
    padding: 0px;
    font-size: 14px;
}

#search_bar {
    background-color: #FFFCF7;
    border: 1px solid #E0D4C2;
    border-radius: 22px;
    padding: 8px 16px;
    color: #2B231F;
}

#search_bar:focus {
    border-color: #7A5534;
}

/* ══════════════════════════════
   CARDS
══════════════════════════════ */
#section_card {
    background-color: #FFFCF7;
    border: 1px solid #E6DCCD;
    border-radius: 18px;
}

#section_card QLabel {
    background: transparent;
}

#card_title {
    color: #2B231F;
    font-family: __SERIF__;
    font-size: 17px;
    font-weight: bold;
    background: transparent;
}

#card_hint {
    color: #7D6F65;
    font-size: 12px;
    background: transparent;
}

#stat_card {
    background-color: #FFFCF7;
    border: 1px solid #E6DCCD;
    border-radius: 18px;
}

#stat_card_dark {
    background-color: #2E2622;
    border-radius: 18px;
}

#stat_card QLabel, #stat_card_dark QLabel {
    background: transparent;
}

#stat_label {
    color: #6B5E55;
    font-size: 13px;
}

#stat_card_dark #stat_label {
    color: #D9CBB8;
}

#stat_number {
    color: #2B231F;
    font-family: __SERIF__;
    font-size: 34px;
    font-weight: bold;
}

#stat_card_dark #stat_number {
    color: #FFF6EA;
}

/* AI 질문 카드 */
#ask_box {
    background-color: #FAF5EC;
    border: 1px solid #E0D4C2;
    border-radius: 18px;
}

#ask_box QLineEdit {
    background: transparent;
    border: none;
    padding: 0px 4px;
    font-size: 15px;
}

#ask_btn {
    background-color: #2E2622;
    color: #FFF6EA;
    border: none;
    border-radius: 14px;
    padding: 0px 22px;
    font-size: 15px;
    font-weight: bold;
}

#ask_btn:hover {
    background-color: #4A3B33;
}

#chip_btn {
    background-color: #FFFCF7;
    color: #4E3520;
    border: 1px solid #E0D4C2;
    border-radius: 17px;
    padding: 0px 14px;
    font-size: 13px;
    font-weight: normal;
}

#chip_btn:hover {
    background-color: #EFE2CF;
}

#chip_btn:checked {
    background-color: #2E2622;
    color: #FFF6EA;
    border-color: #2E2622;
    font-weight: bold;
}

/* 빠른 실행 행 */
#quick_row {
    background-color: #FAF5EC;
    border: 1px solid #EDE3D5;
    border-radius: 14px;
    text-align: left;
}

#quick_row:hover {
    background-color: #EFE2CF;
    border-color: #E0D4C2;
}

#quick_row QLabel {
    background: transparent;
}

#icon_tile {
    background-color: #EFE2CF;
    border-radius: 10px;
}

/* ══════════════════════════════
   BUTTONS
══════════════════════════════ */
QPushButton {
    background-color: #FFFCF7;
    color: #2B231F;
    border: 1px solid #E0D4C2;
    border-radius: 10px;
    padding: 8px 18px;
    font-weight: 600;
    font-size: 13px;
}

QPushButton:hover {
    background-color: #EFE2CF;
    border-color: #CDBDA6;
}

QPushButton:pressed {
    background-color: #E6D6BF;
    border-color: #7A5534;
}

QPushButton:disabled {
    background-color: #F4EEE4;
    color: #A39586;
    border-color: #E6DCCD;
}

#action_btn {
    background-color: #FFFCF7;
    color: #2B231F;
    border: 1px solid #E0D4C2;
    border-radius: 12px;
    padding: 10px 18px;
    font-size: 13px;
}

#action_btn:hover {
    background-color: #EFE2CF;
    border-color: #CDBDA6;
}

#action_btn_primary {
    background-color: #7A5534;
    color: #FFFFFF;
    border: none;
    border-radius: 12px;
    padding: 10px 20px;
    font-size: 14px;
    font-weight: bold;
}

#action_btn_primary:hover {
    background-color: #6A4A2D;
}

#action_btn_primary:pressed {
    background-color: #5C3F26;
}

#pill_primary {
    background-color: #7A5534;
    color: #FFFFFF;
    border: none;
    border-radius: 22px;
    padding: 0px 20px;
    font-size: 14px;
    font-weight: bold;
}

#pill_primary:hover {
    background-color: #6A4A2D;
}

#round_icon_btn {
    background-color: #FAF5EC;
    border: 1px solid #E0D4C2;
    border-radius: 20px;
    padding: 0px;
}

#round_icon_btn:hover {
    background-color: #EFE2CF;
}

#section_title {
    color: #2B231F;
    font-family: __SERIF__;
    font-size: 18px;
    font-weight: bold;
    background: transparent;
}

#hint_label {
    color: #6B5E55;
    font-size: 13px;
    background: transparent;
}

#scope_box {
    background-color: #FFFCF7;
    border: 1px solid #E6DCCD;
    border-radius: 14px;
}

#scope_box QLabel {
    background: transparent;
    border: none;
}

#doc_row {
    background-color: #FFFCF7;
    border: 1px solid #E6DCCD;
    border-radius: 12px;
}

#doc_row:hover {
    background-color: #FAF5EC;
    border-color: #CDBDA6;
}

#doc_row QLabel {
    background: transparent;
}

/* ══════════════════════════════
   DOCUMENT ITEMS / BADGES
══════════════════════════════ */
#doc_item {
    background-color: transparent;
    border: none;
    border-bottom: 1px solid #EFE6D9;
    border-radius: 0px;
}

#doc_item QLabel {
    background: transparent;
}

#doc_name {
    color: #2B231F;
    font-size: 14px;
    font-weight: 600;
}

#doc_date {
    color: #6B5E55;
    font-size: 12px;
}

QLabel#badge_indexed, QLabel#badge_processing, QLabel#badge_failed {
    border-radius: 11px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: bold;
}

#section_card QLabel#badge_indexed, QLabel#badge_indexed {
    background-color: #E7F0DD;
    color: #3B5E2B;
}

#section_card QLabel#badge_processing, QLabel#badge_processing {
    background-color: #F7EBD3;
    color: #7A4E0E;
}

#section_card QLabel#badge_failed, QLabel#badge_failed {
    background-color: #F6E3DC;
    color: #8E3A26;
}

#pipeline_item {
    background-color: transparent;
    color: #6B5E55;
    font-size: 13px;
}

#pipeline_count {
    color: #6B5E55;
    font-size: 13px;
    font-weight: bold;
    background: transparent;
}

/* ══════════════════════════════
   INPUTS
══════════════════════════════ */
QLineEdit {
    background-color: #FAF5EC;
    border: 1px solid #E0D4C2;
    border-radius: 10px;
    padding: 9px 14px;
    color: #2B231F;
    selection-background-color: #E6D6BF;
    selection-color: #2B231F;
}

QLineEdit:focus {
    border-color: #7A5534;
    background-color: #FFFCF7;
}

QTextEdit, QPlainTextEdit {
    background-color: #FFFCF7;
    border: 1px solid #E6DCCD;
    border-radius: 14px;
    padding: 14px;
    color: #2B231F;
    selection-background-color: #E6D6BF;
    selection-color: #2B231F;
}

QComboBox {
    background-color: #FAF5EC;
    border: 1px solid #E0D4C2;
    border-radius: 10px;
    padding: 8px 12px;
    color: #2B231F;
}

QComboBox:focus {
    border-color: #7A5534;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #FFFCF7;
    border: 1px solid #E0D4C2;
    border-radius: 10px;
    color: #2B231F;
    selection-background-color: #EFE2CF;
    selection-color: #2B231F;
    padding: 4px;
}

QSpinBox, QDoubleSpinBox {
    background-color: #FAF5EC;
    border: 1px solid #E0D4C2;
    border-radius: 10px;
    padding: 10px 14px;
    color: #2B231F;
    min-height: 22px;
}

QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #7A5534;
}

QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 18px;
    background-color: #EFE2CF;
    border: none;
}

QCheckBox {
    color: #2B231F;
    background: transparent;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #CDBDA6;
    border-radius: 4px;
    background: #FFFCF7;
}

QCheckBox::indicator:hover {
    border-color: #7A5534;
}

QCheckBox::indicator:checked {
    background-color: #7A5534;
    border-color: #7A5534;
}

QSlider::groove:horizontal {
    background: #E0D4C2;
    height: 4px;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #7A5534;
    border: 2px solid #7A5534;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

QSlider::sub-page:horizontal {
    background: #7A5534;
    border-radius: 2px;
}

/* ══════════════════════════════
   LISTS / TABS
══════════════════════════════ */
QListWidget {
    background-color: transparent;
    border: none;
    padding: 0px;
    outline: none;
}

QListWidget::item {
    background-color: #FFFCF7;
    border: 1px solid #E6DCCD;
    border-radius: 12px;
    padding: 12px 14px;
    margin: 3px 0px;
    color: #2B231F;
}

QListWidget::item:hover {
    background-color: #FAF5EC;
    border-color: #CDBDA6;
}

QListWidget::item:selected {
    background-color: #EFE2CF;
    border-color: #7A5534;
    color: #2B231F;
}

#contact_list::item {
    background-color: transparent;
    border: none;
    border-bottom: 1px solid #EFE6D9;
    border-radius: 0px;
    padding: 0px;
    margin: 0px;
}

#contact_list::item:hover, #contact_list::item:selected {
    background-color: #FAF5EC;
    border-radius: 12px;
}

QTabWidget::pane {
    background-color: #F4EEE4;
    border: none;
}

QTabBar {
    background-color: transparent;
}

QTabBar::tab {
    background-color: transparent;
    color: #6B5E55;
    padding: 10px 24px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: 14px;
    font-weight: 500;
}

QTabBar::tab:selected {
    color: #7A5534;
    border-bottom: 2px solid #7A5534;
    font-weight: bold;
}

QTabBar::tab:hover:!selected {
    color: #2B231F;
}

QGroupBox {
    background-color: #FFFCF7;
    border: 1px solid #E6DCCD;
    border-radius: 14px;
    margin-top: 22px;
    padding: 22px 16px 14px 16px;
    font-size: 13px;
    font-weight: bold;
    color: #6B5E55;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 16px;
    top: 2px;
    background-color: #FFFCF7;
    padding: 0 8px;
    color: #6B5E55;
    font-size: 13px;
    font-weight: bold;
}

/* ══════════════════════════════
   SCROLL BAR
══════════════════════════════ */
QScrollArea {
    background: transparent;
}

QScrollBar:vertical {
    background-color: transparent;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #E0D4C2;
    border-radius: 4px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #CDBDA6;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    height: 8px;
    background-color: transparent;
}

QScrollBar::handle:horizontal {
    background-color: #E0D4C2;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #CDBDA6;
}

QSplitter::handle {
    background-color: #E6DCCD;
    width: 1px;
    height: 1px;
}

/* ══════════════════════════════
   DIALOG / MENU / MISC
══════════════════════════════ */
QDialog {
    background-color: #FFFCF7;
}

QDialog QLabel {
    background: transparent;
}

QDialogButtonBox QPushButton {
    min-width: 80px;
}

QMenu {
    background-color: #FFFCF7;
    border: 1px solid #E0D4C2;
    border-radius: 10px;
    padding: 4px;
}

QMenu::item {
    color: #2B231F;
    padding: 7px 18px;
    border-radius: 6px;
}

QMenu::item:selected {
    background-color: #EFE2CF;
}

QMenu::item:disabled {
    color: #A39586;
}

QMenu::separator {
    height: 1px;
    background: #E6DCCD;
    margin: 4px 8px;
}

QStatusBar {
    background-color: #F4EEE4;
    border-top: 1px solid #E6DCCD;
    color: #6B5E55;
    font-size: 11px;
}

#divider {
    background-color: #E6DCCD;
    max-height: 1px;
    min-height: 1px;
}

#section_card QLabel#tag_badge, QLabel#tag_badge {
    background-color: #EFE2CF;
    color: #4E3520;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: bold;
}

#empty_hint {
    color: #7D6F65;
    font-size: 13px;
    background: transparent;
}

QToolTip {
    background-color: #2E2622;
    color: #FFF6EA;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}

QMessageBox {
    background-color: #FFFCF7;
    color: #2B231F;
}

QMessageBox QLabel {
    color: #2B231F;
    background: transparent;
}

QMessageBox QPushButton {
    min-width: 88px;
    padding: 8px 16px;
}

QProgressBar {
    background: #EFE2CF;
    border: none;
    border-radius: 6px;
    text-align: center;
    color: #2B231F;
    font-size: 11px;
    height: 8px;
}

QProgressBar::chunk {
    background-color: #7A5534;
    border-radius: 6px;
}
""".replace("__SERIF__", SERIF)
