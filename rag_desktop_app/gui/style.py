"""
서류함 테마 — 회청색 서류함 + 카테고리 색 인덱스 탭.

Color palette:
  bg-page     #ECEFF2   회청 — 메인 배경
  bg-card     #FFFFFF   흰 종이 — 카드 / 패널
  bg-inner    #F5F7F9   입력창 · 카드 안쪽
  bg-hover    #E1E7EE   hover / 아이콘 바탕
  sidebar     #1F2B3A   서류함 몸체 — 사이드바 · 강조 카드
  sidebar-act #33445A   사이드바 선택 항목 (왼쪽 탭 #D9822B)

  accent      #2F5D8A   코발트 — 주요 버튼 · 링크
  accent-dk   #244A6E   hover
  tab         #D9822B   인덱스 탭 (로고 · 선택 표시)
  green       #3B7D5E / bg #E2F1EA / text #2C5E46
  amber       #B9771F / bg #F8EBD8 / text #7A4A0E
  red         #B5473C / bg #F7E1DE / text #8E342B

  text-1      #1C2633   본문
  text-2      #556170   보조
  text-3      #5F6B79   흐린 글자 (카드 위 4.5:1 이상)

  border      #CED6DF   입력 테두리
  border-s    #DCE2E8   카드 테두리

  모서리: 카드 8px · 내부 요소 6px — 서류철처럼 각지게.
"""

TITLE_FONT = '"Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif'

STYLESHEET = """
/* ══════════════════════════════
   GLOBAL
══════════════════════════════ */
* {
    font-family: "Apple SD Gothic Neo", "Malgun Gothic", "Segoe UI", sans-serif;
    font-size: 14px;
}

QWidget {
    background-color: #ECEFF2;
    color: #1C2633;
    border: none;
    outline: none;
}

QMainWindow {
    background-color: #ECEFF2;
}

/* ══════════════════════════════
   SIDEBAR
══════════════════════════════ */
#sidebar {
    background-color: #1F2B3A;
}

#sidebar QLabel {
    background-color: transparent;
}

#logo_box {
    background-color: #D9822B;
    border-radius: 11px;
}

#logo_letter {
    color: #1F2B3A;
    font-family: __TITLE__;
    font-size: 18px;
    font-weight: bold;
    background: transparent;
}

#app_name {
    color: #EEF2F6;
    font-family: __TITLE__;
    font-size: 16px;
    font-weight: bold;
}

#app_sub {
    color: #A9B5C2;
    font-size: 11px;
}

#section_label {
    color: #A9B5C2;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 1px;
    padding: 0px 12px;
}

#nav_btn {
    background-color: transparent;
    color: #D5DDE6;
    border: none;
    border-radius: 6px;
    padding: 10px 12px;
    text-align: left;
    font-size: 14px;
}

#nav_btn:hover {
    background-color: #2A384A;
    color: #F7F9FB;
}

#nav_btn_active {
    background-color: #33445A;
    color: #F7F9FB;
    border: none;
    border-left: 4px solid #D9822B;
    border-radius: 0px;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    padding: 10px 12px 10px 8px;
    text-align: left;
    font-size: 14px;
    font-weight: bold;
}

#privacy_badge {
    background-color: #2A384A;
    border-radius: 12px;
}

#privacy_badge QLabel {
    background-color: transparent;
    color: #CFE8DD;
    font-size: 12px;
}

/* ══════════════════════════════
   HEADER
══════════════════════════════ */
#header_bar {
    background-color: #ECEFF2;
}

#page_title {
    color: #1C2633;
    font-family: __TITLE__;
    font-size: 26px;
    font-weight: bold;
    background: transparent;
}

#page_subtitle {
    color: #556170;
    font-size: 13px;
    background: transparent;
}

#search_pill {
    background-color: #FFFFFF;
    border: 1px solid #CED6DF;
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
    background-color: #FFFFFF;
    border: 1px solid #CED6DF;
    border-radius: 22px;
    padding: 8px 16px;
    color: #1C2633;
}

#search_bar:focus {
    border-color: #2F5D8A;
}

/* ══════════════════════════════
   CARDS
══════════════════════════════ */
#section_card {
    background-color: #FFFFFF;
    border: 1px solid #DCE2E8;
    border-radius: 8px;
}

#section_card QLabel {
    background: transparent;
}

#card_title {
    color: #1C2633;
    font-family: __TITLE__;
    font-size: 17px;
    font-weight: bold;
    background: transparent;
}

#card_hint {
    color: #5F6B79;
    font-size: 12px;
    background: transparent;
}

#stat_card {
    background-color: #FFFFFF;
    border: 1px solid #DCE2E8;
    border-radius: 8px;
}

#stat_card_dark {
    background-color: #1F2B3A;
    border-radius: 8px;
}

#stat_card QLabel, #stat_card_dark QLabel {
    background: transparent;
}

#stat_label {
    color: #556170;
    font-size: 13px;
}

#stat_card_dark #stat_label {
    color: #C5CFDA;
}

#stat_number {
    color: #1C2633;
    font-family: __TITLE__;
    font-size: 34px;
    font-weight: bold;
}

#stat_card_dark #stat_number {
    color: #F7F9FB;
}

/* AI 질문 카드 */
#ask_box {
    background-color: #F5F7F9;
    border: 1px solid #CED6DF;
    border-radius: 8px;
}

#ask_box QLineEdit {
    background: transparent;
    border: none;
    padding: 0px 4px;
    font-size: 15px;
}

#ask_btn {
    background-color: #2F5D8A;
    color: #F7F9FB;
    border: none;
    border-radius: 6px;
    padding: 0px 22px;
    font-size: 15px;
    font-weight: bold;
}

#ask_btn:hover {
    background-color: #244A6E;
}

#chip_btn {
    background-color: #FFFFFF;
    color: #1B3A57;
    border: 1px solid #CED6DF;
    border-radius: 17px;
    padding: 0px 14px;
    font-size: 13px;
    font-weight: normal;
}

#chip_btn:hover {
    background-color: #E1E7EE;
}

#chip_btn:checked {
    background-color: #1F2B3A;
    color: #F7F9FB;
    border-color: #1F2B3A;
    font-weight: bold;
}

/* 빠른 실행 행 */
#quick_row {
    background-color: #F5F7F9;
    border: 1px solid #E6EBF0;
    border-radius: 6px;
    text-align: left;
}

#quick_row:hover {
    background-color: #E1E7EE;
    border-color: #CED6DF;
}

#quick_row QLabel {
    background: transparent;
}

#icon_tile {
    background-color: #E1E7EE;
    border-radius: 10px;
}

/* ══════════════════════════════
   BUTTONS
══════════════════════════════ */
QPushButton {
    background-color: #FFFFFF;
    color: #1C2633;
    border: 1px solid #CED6DF;
    border-radius: 10px;
    padding: 8px 18px;
    font-weight: 600;
    font-size: 13px;
}

QPushButton:hover {
    background-color: #E1E7EE;
    border-color: #B7C2CE;
}

QPushButton:pressed {
    background-color: #D3DBE4;
    border-color: #2F5D8A;
}

QPushButton:disabled {
    background-color: #ECEFF2;
    color: #8D98A5;
    border-color: #DCE2E8;
}

#action_btn {
    background-color: #FFFFFF;
    color: #1C2633;
    border: 1px solid #CED6DF;
    border-radius: 12px;
    padding: 10px 18px;
    font-size: 13px;
}

#action_btn:hover {
    background-color: #E1E7EE;
    border-color: #B7C2CE;
}

#action_btn_primary {
    background-color: #2F5D8A;
    color: #FFFFFF;
    border: none;
    border-radius: 12px;
    padding: 10px 20px;
    font-size: 14px;
    font-weight: bold;
}

#action_btn_primary:hover {
    background-color: #244A6E;
}

#action_btn_primary:pressed {
    background-color: #1F4062;
}

#pill_primary {
    background-color: #2F5D8A;
    color: #FFFFFF;
    border: none;
    border-radius: 22px;
    padding: 0px 20px;
    font-size: 14px;
    font-weight: bold;
}

#pill_primary:hover {
    background-color: #244A6E;
}

#round_icon_btn {
    background-color: #F5F7F9;
    border: 1px solid #CED6DF;
    border-radius: 20px;
    padding: 0px;
}

#round_icon_btn:hover {
    background-color: #E1E7EE;
}

#section_title {
    color: #1C2633;
    font-family: __TITLE__;
    font-size: 18px;
    font-weight: bold;
    background: transparent;
}

#hint_label {
    color: #556170;
    font-size: 13px;
    background: transparent;
}

#scope_box {
    background-color: #FFFFFF;
    border: 1px solid #DCE2E8;
    border-radius: 6px;
}

#scope_box QLabel {
    background: transparent;
    border: none;
}

#doc_row {
    background-color: #FFFFFF;
    border: 1px solid #DCE2E8;
    border-radius: 6px;
}

#doc_row:hover {
    background-color: #F5F7F9;
    border-color: #B7C2CE;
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
    border-bottom: 1px solid #E8EDF2;
    border-radius: 0px;
}

#doc_item QLabel {
    background: transparent;
}

#doc_name {
    color: #1C2633;
    font-size: 14px;
    font-weight: 600;
}

#doc_date {
    color: #556170;
    font-size: 12px;
}

QLabel#badge_indexed, QLabel#badge_processing, QLabel#badge_failed {
    border-radius: 11px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: bold;
}

#section_card QLabel#badge_indexed, QLabel#badge_indexed {
    background-color: #E2F1EA;
    color: #2C5E46;
}

#section_card QLabel#badge_processing, QLabel#badge_processing {
    background-color: #F8EBD8;
    color: #7A4A0E;
}

#section_card QLabel#badge_failed, QLabel#badge_failed {
    background-color: #F7E1DE;
    color: #8E342B;
}

#pipeline_item {
    background-color: transparent;
    color: #556170;
    font-size: 13px;
}

#pipeline_count {
    color: #556170;
    font-size: 13px;
    font-weight: bold;
    background: transparent;
}

/* ══════════════════════════════
   INPUTS
══════════════════════════════ */
QLineEdit {
    background-color: #F5F7F9;
    border: 1px solid #CED6DF;
    border-radius: 10px;
    padding: 9px 14px;
    color: #1C2633;
    selection-background-color: #D3DBE4;
    selection-color: #1C2633;
}

QLineEdit:focus {
    border-color: #2F5D8A;
    background-color: #FFFFFF;
}

QTextEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #DCE2E8;
    border-radius: 6px;
    padding: 14px;
    color: #1C2633;
    selection-background-color: #D3DBE4;
    selection-color: #1C2633;
}

QComboBox {
    background-color: #F5F7F9;
    border: 1px solid #CED6DF;
    border-radius: 10px;
    padding: 8px 12px;
    color: #1C2633;
}

QComboBox:focus {
    border-color: #2F5D8A;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #CED6DF;
    border-radius: 10px;
    color: #1C2633;
    selection-background-color: #E1E7EE;
    selection-color: #1C2633;
    padding: 4px;
}

QSpinBox, QDoubleSpinBox {
    background-color: #F5F7F9;
    border: 1px solid #CED6DF;
    border-radius: 10px;
    padding: 10px 14px;
    color: #1C2633;
    min-height: 22px;
}

QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #2F5D8A;
}

QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 18px;
    background-color: #E1E7EE;
    border: none;
}

QCheckBox {
    color: #1C2633;
    background: transparent;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #B7C2CE;
    border-radius: 4px;
    background: #FFFFFF;
}

QCheckBox::indicator:hover {
    border-color: #2F5D8A;
}

QCheckBox::indicator:checked {
    background-color: #2F5D8A;
    border-color: #2F5D8A;
}

QSlider::groove:horizontal {
    background: #CED6DF;
    height: 4px;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #2F5D8A;
    border: 2px solid #2F5D8A;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

QSlider::sub-page:horizontal {
    background: #2F5D8A;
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
    background-color: #FFFFFF;
    border: 1px solid #DCE2E8;
    border-radius: 12px;
    padding: 12px 14px;
    margin: 3px 0px;
    color: #1C2633;
}

QListWidget::item:hover {
    background-color: #F5F7F9;
    border-color: #B7C2CE;
}

QListWidget::item:selected {
    background-color: #E1E7EE;
    border-color: #2F5D8A;
    color: #1C2633;
}

#contact_list::item {
    background-color: transparent;
    border: none;
    border-bottom: 1px solid #E8EDF2;
    border-radius: 0px;
    padding: 0px;
    margin: 0px;
}

#contact_list::item:hover, #contact_list::item:selected {
    background-color: #F5F7F9;
    border-radius: 12px;
}

QTabWidget::pane {
    background-color: #ECEFF2;
    border: none;
}

QTabBar {
    background-color: #ECEFF2;
    border-bottom: 1px solid #DCE2E8;
    qproperty-drawBase: 0;
}

QTabBar::tab {
    background-color: transparent;
    color: #556170;
    padding: 10px 24px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: 14px;
    font-weight: 500;
}

QTabBar::tab:selected {
    color: #2F5D8A;
    border-bottom: 2px solid #2F5D8A;
    font-weight: bold;
}

QTabBar::tab:hover:!selected {
    color: #1C2633;
}

QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #DCE2E8;
    border-radius: 6px;
    margin-top: 28px;
    padding: 4px 16px 14px 16px;
    font-size: 13px;
    font-weight: bold;
    color: #556170;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 2px;
    top: 0px;
    background-color: transparent;
    padding: 0px;
    color: #1C2633;
    font-size: 15px;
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
    background-color: #CED6DF;
    border-radius: 4px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #B7C2CE;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    height: 8px;
    background-color: transparent;
}

QScrollBar::handle:horizontal {
    background-color: #CED6DF;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #B7C2CE;
}

QSplitter::handle {
    background-color: #DCE2E8;
    width: 1px;
    height: 1px;
}

/* ══════════════════════════════
   DIALOG / MENU / MISC
══════════════════════════════ */
QDialog {
    background-color: #FFFFFF;
}

QDialog QLabel {
    background: transparent;
}

QDialogButtonBox QPushButton {
    min-width: 80px;
}

QMenu {
    background-color: #FFFFFF;
    border: 1px solid #CED6DF;
    border-radius: 10px;
    padding: 4px;
}

QMenu::item {
    color: #1C2633;
    padding: 7px 18px;
    border-radius: 6px;
}

QMenu::item:selected {
    background-color: #E1E7EE;
}

QMenu::item:disabled {
    color: #8D98A5;
}

QMenu::separator {
    height: 1px;
    background: #DCE2E8;
    margin: 4px 8px;
}

QStatusBar {
    background-color: #ECEFF2;
    border-top: 1px solid #DCE2E8;
    color: #556170;
    font-size: 11px;
}

#divider {
    background-color: #DCE2E8;
    max-height: 1px;
    min-height: 1px;
}

#section_card QLabel#tag_badge, QLabel#tag_badge {
    background-color: #E1E7EE;
    color: #1B3A57;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: bold;
}

#empty_hint {
    color: #5F6B79;
    font-size: 13px;
    background: transparent;
}

QToolTip {
    background-color: #1F2B3A;
    color: #F7F9FB;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}

QMessageBox {
    background-color: #FFFFFF;
    color: #1C2633;
}

QMessageBox QLabel {
    color: #1C2633;
    background: transparent;
}

QMessageBox QPushButton {
    min-width: 88px;
    padding: 8px 16px;
}

QProgressBar {
    background: #E1E7EE;
    border: none;
    border-radius: 6px;
    text-align: center;
    color: #1C2633;
    font-size: 11px;
    height: 8px;
}

QProgressBar::chunk {
    background-color: #2F5D8A;
    border-radius: 6px;
}
""".replace("__TITLE__", TITLE_FONT)
