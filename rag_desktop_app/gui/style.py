"""
Ivory/Cream light theme for DocuSearch AI.

Color palette:
  bg-base     #FDFBF7   ivory white — main background
  bg-sidebar  #F5F0E8   cream — sidebar background
  bg-card     #EDE8DC   beige — card / elevated surface
  bg-input    #FDFBF7   ivory white — input background
  bg-hover    #E8DFD0   warm beige — hover state
  bg-active   #E8DFD0   warm beige — active/selected state

  accent      #8B7355   warm brown — primary accent
  accent-2    #6B8E7F   sage green — secondary accent
  green       #4ade80   success
  yellow      #facc15   warning
  red         #f87171   danger/error
  blue        #60a5fa   info

  text-1      #3D3530   dark brown — primary text
  text-2      #7A6E64   medium brown — secondary text
  text-3      #9A8E84   muted brown — muted text

  border      #D4C9B5   light beige — regular border
  border-s    #E0D8C8   soft beige — subtle border
"""

STYLESHEET = """
/* ══════════════════════════════
   GLOBAL RESET
══════════════════════════════ */
* {
    font-family: "Apple SD Gothic Neo", "Malgun Gothic", "Segoe UI", "Inter", sans-serif;
    font-size: 14px;
}

QWidget {
    background-color: #FDFBF7;
    color: #3D3530;
    border: none;
    outline: none;
}

QMainWindow {
    background-color: #FDFBF7;
}

/* ══════════════════════════════
   SIDEBAR
══════════════════════════════ */
#sidebar {
    background-color: #F5F0E8;
    border-right: 1px solid #E0D8C8;
}

/* Logo area */
#logo_box {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #8B7355, stop:1 #6B8E7F);
    border-radius: 10px;
}

#logo_letter {
    color: #ffffff;
    font-size: 15px;
    font-weight: bold;
    background: transparent;
}

#app_name {
    color: #3D3530;
    font-size: 14px;
    font-weight: bold;
    background: transparent;
    letter-spacing: 0.3px;
}

#app_sub {
    color: #9A8E84;
    font-size: 10px;
    background: transparent;
    letter-spacing: 0.5px;
}

/* Section label */
#section_label {
    color: #9A8E84;
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 1.5px;
    background: transparent;
    padding: 0px;
    text-transform: uppercase;
}

/* Nav buttons */
#nav_btn {
    background-color: transparent;
    color: #7A6E64;
    border-radius: 8px;
    padding: 9px 12px;
    text-align: left;
    font-size: 13px;
}

#nav_btn:hover {
    background-color: #E8DFD0;
    color: #3D3530;
}

#nav_btn_active {
    background-color: #EDE8DC;
    color: #8B7355;
    border-radius: 8px;
    padding: 9px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: bold;
}

/* ══════════════════════════════
   HEADER BAR
══════════════════════════════ */
#header_bar {
    background-color: #FDFBF7;
    border-bottom: 1px solid #E0D8C8;
}

#page_title {
    color: #3D3530;
    font-size: 19px;
    font-weight: bold;
    background: transparent;
    letter-spacing: -0.3px;
}

#page_subtitle {
    color: #9A8E84;
    font-size: 11px;
    background: transparent;
}

#search_bar {
    background-color: #FDFBF7;
    border: 1px solid #D4C9B5;
    border-radius: 10px;
    padding: 8px 16px;
    color: #3D3530;
    min-width: 220px;
}

#search_bar:focus {
    border-color: #8B7355;
    background-color: #F5F0E8;
}

/* ══════════════════════════════
   STAT CARDS
══════════════════════════════ */
#stat_card {
    background-color: #EDE8DC;
    border: 1px solid #D4C9B5;
    border-radius: 14px;
}

#stat_label {
    color: #7A6E64;
    font-size: 11px;
    background: transparent;
    letter-spacing: 0.3px;
}

#stat_number {
    color: #3D3530;
    font-size: 32px;
    font-weight: bold;
    background: transparent;
    letter-spacing: -1px;
}

#stat_change_pos {
    color: #4ade80;
    font-size: 11px;
    background: transparent;
}

#stat_icon_green {
    background-color: #E8F5EE;
    border-radius: 10px;
}

#stat_icon_yellow {
    background-color: #FFF8E0;
    border-radius: 10px;
}

#stat_icon_red {
    background-color: #FDE8E8;
    border-radius: 10px;
}

#stat_icon_blue {
    background-color: #EAF0F8;
    border-radius: 10px;
}

#stat_icon_purple {
    background-color: #EDE8DC;
    border-radius: 10px;
}

#stat_icon_label {
    font-size: 20px;
    background: transparent;
}

/* ══════════════════════════════
   SECTION / CONTENT CARDS
══════════════════════════════ */
#section_card {
    background-color: #EDE8DC;
    border: 1px solid #D4C9B5;
    border-radius: 14px;
}

#card_title {
    color: #3D3530;
    font-size: 14px;
    font-weight: bold;
    background: transparent;
    letter-spacing: -0.2px;
}

#card_hint {
    color: #9A8E84;
    font-size: 11px;
    background: transparent;
}

/* ══════════════════════════════
   ACTION BUTTONS
══════════════════════════════ */
#action_btn {
    background-color: #FDFBF7;
    color: #3D3530;
    border: 1px solid #D4C9B5;
    border-radius: 9px;
    padding: 10px 18px;
    font-size: 13px;
}

#action_btn:hover {
    background-color: #E8DFD0;
    border-color: #C4B8A4;
    color: #3D3530;
}

#action_btn_primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8B7355, stop:1 #A08060);
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 10px 20px;
    font-size: 13px;
    font-weight: bold;
}

#action_btn_primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #7A6347, stop:1 #906E50);
}

#action_btn_primary:pressed {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #6B5540, stop:1 #7A6040);
}

/* ══════════════════════════════
   PIPELINE STATUS
══════════════════════════════ */
#pipeline_item {
    background-color: transparent;
    color: #7A6E64;
    font-size: 13px;
}

#pipeline_count {
    color: #7A6E64;
    font-size: 13px;
    font-weight: bold;
    background: transparent;
}

/* ══════════════════════════════
   DOCUMENT ITEMS
══════════════════════════════ */
#doc_item {
    background-color: #EDE8DC;
    border: 1px solid #D4C9B5;
    border-radius: 10px;
}

#doc_item:hover {
    background-color: #E8DFD0;
    border-color: #C4B8A4;
}

#doc_name {
    color: #3D3530;
    font-size: 13px;
    font-weight: 500;
    background: transparent;
}

#doc_date {
    color: #9A8E84;
    font-size: 11px;
    background: transparent;
}

#badge_indexed {
    background-color: #E8F5EE;
    color: #2d8a50;
    border-radius: 20px;
    padding: 3px 10px;
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 0.5px;
}

#badge_processing {
    background-color: #FFF8E0;
    color: #b8860b;
    border-radius: 20px;
    padding: 3px 10px;
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 0.5px;
}

#badge_failed {
    background-color: #FDE8E8;
    color: #c0392b;
    border-radius: 20px;
    padding: 3px 10px;
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 0.5px;
}

/* ══════════════════════════════
   GENERIC BUTTONS
══════════════════════════════ */
QPushButton {
    background-color: #EDE8DC;
    color: #3D3530;
    border: 1px solid #D4C9B5;
    border-radius: 8px;
    padding: 8px 18px;
    font-weight: 600;
    font-size: 13px;
}

QPushButton:hover {
    background-color: #E8DFD0;
    border-color: #C4B8A4;
    color: #3D3530;
}

QPushButton:pressed {
    background-color: #DDD3C0;
    border-color: #8B7355;
}

QPushButton:disabled {
    background-color: #F0EBE2;
    color: #B0A898;
    border-color: #D4C9B5;
}

/* ══════════════════════════════
   LINE EDIT / INPUT
══════════════════════════════ */
QLineEdit {
    background-color: #FDFBF7;
    border: 1px solid #D4C9B5;
    border-radius: 8px;
    padding: 9px 14px;
    color: #3D3530;
}

QLineEdit:focus {
    border-color: #8B7355;
    background-color: #F5F0E8;
}

QLineEdit::placeholder {
    color: #9A8E84;
}

/* ══════════════════════════════
   TEXT EDIT
══════════════════════════════ */
QTextEdit {
    background-color: #EDE8DC;
    border: 1px solid #D4C9B5;
    border-radius: 10px;
    padding: 14px;
    color: #3D3530;
    line-height: 1.7;
    selection-background-color: #D4C9B5;
}

/* ══════════════════════════════
   LIST WIDGET
══════════════════════════════ */
QListWidget {
    background-color: transparent;
    border: none;
    padding: 0px;
    outline: none;
}

QListWidget::item {
    background-color: #EDE8DC;
    border: 1px solid #D4C9B5;
    border-radius: 10px;
    padding: 12px 14px;
    margin: 3px 0px;
    color: #3D3530;
}

QListWidget::item:hover {
    background-color: #E8DFD0;
    border-color: #C4B8A4;
}

QListWidget::item:selected {
    background-color: #E8DFD0;
    border-color: #8B7355;
    color: #3D3530;
}

/* ══════════════════════════════
   TAB WIDGET
══════════════════════════════ */
QTabWidget::pane {
    background-color: #FDFBF7;
    border: none;
}

QTabBar {
    background-color: transparent;
}

QTabBar::tab {
    background-color: transparent;
    color: #9A8E84;
    padding: 10px 24px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: 13px;
    font-weight: 500;
}

QTabBar::tab:selected {
    color: #8B7355;
    border-bottom: 2px solid #8B7355;
}

QTabBar::tab:hover:!selected {
    color: #7A6E64;
}

/* ══════════════════════════════
   COMBO BOX
══════════════════════════════ */
QComboBox {
    background-color: #FDFBF7;
    border: 1px solid #D4C9B5;
    border-radius: 8px;
    padding: 8px 12px;
    color: #3D3530;
}

QComboBox:focus {
    border-color: #8B7355;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #FDFBF7;
    border: 1px solid #D4C9B5;
    border-radius: 8px;
    color: #3D3530;
    selection-background-color: #E8DFD0;
    selection-color: #8B7355;
    padding: 4px;
}

/* ══════════════════════════════
   SCROLL BAR
══════════════════════════════ */
QScrollBar:vertical {
    background-color: transparent;
    width: 6px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #D4C9B5;
    border-radius: 3px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #C4B8A4;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    height: 6px;
    background-color: transparent;
}

QScrollBar::handle:horizontal {
    background-color: #D4C9B5;
    border-radius: 3px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #C4B8A4;
}

/* ══════════════════════════════
   SPLITTER
══════════════════════════════ */
QSplitter::handle {
    background-color: #E0D8C8;
    width: 1px;
    height: 1px;
}

/* ══════════════════════════════
   DIALOG
══════════════════════════════ */
QDialog {
    background-color: #EDE8DC;
    border: 1px solid #D4C9B5;
}

QDialogButtonBox QPushButton {
    min-width: 80px;
}

/* ══════════════════════════════
   STATUS BAR
══════════════════════════════ */
QStatusBar {
    background-color: #F5F0E8;
    border-top: 1px solid #E0D8C8;
    color: #9A8E84;
    font-size: 11px;
}

/* ══════════════════════════════
   CHECK BOX
══════════════════════════════ */
QCheckBox {
    color: #3D3530;
    background: transparent;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #C4B8A4;
    border-radius: 4px;
    background: #FDFBF7;
}

QCheckBox::indicator:hover {
    border-color: #8B7355;
}

QCheckBox::indicator:checked {
    background-color: #8B7355;
    border-color: #8B7355;
}

/* ══════════════════════════════
   SPIN BOX / DOUBLE SPIN BOX
══════════════════════════════ */
QSpinBox,
QDoubleSpinBox {
    background-color: #FDFBF7;
    border: 1px solid #D4C9B5;
    border-radius: 8px;
    padding: 10px 14px;
    color: #3D3530;
    min-height: 22px;
}

QSpinBox:focus,
QDoubleSpinBox:focus {
    border-color: #8B7355;
}

QSpinBox::up-button,
QSpinBox::down-button,
QDoubleSpinBox::up-button,
QDoubleSpinBox::down-button {
    width: 18px;
    background-color: #EDE8DC;
    border: none;
}

/* ══════════════════════════════
   GROUP BOX
══════════════════════════════ */
QGroupBox {
    background-color: #EDE8DC;
    border: 1px solid #D4C9B5;
    border-radius: 12px;
    margin-top: 22px;
    padding: 22px 16px 14px 16px;
    font-size: 13px;
    font-weight: bold;
    color: #7A6E64;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 16px;
    top: 2px;
    background-color: #EDE8DC;
    padding: 0 8px;
    color: #7A6E64;
    font-size: 13px;
    font-weight: bold;
}

/* ══════════════════════════════
   SLIDER
══════════════════════════════ */
QSlider::groove:horizontal {
    background: #D4C9B5;
    height: 4px;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #8B7355;
    border: 2px solid #8B7355;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

QSlider::sub-page:horizontal {
    background: #8B7355;
    border-radius: 2px;
}

/* ══════════════════════════════
   LABEL UTILITIES
══════════════════════════════ */
#divider {
    background-color: #E0D8C8;
    max-height: 1px;
    min-height: 1px;
}

#tag_badge {
    background-color: #EDE8DC;
    color: #8B7355;
    border-radius: 20px;
    padding: 2px 10px;
    font-size: 10px;
    font-weight: bold;
}

#empty_hint {
    color: #9A8E84;
    font-size: 13px;
    background: transparent;
}

/* ══════════════════════════════
   TOOLTIP
══════════════════════════════ */
QToolTip {
    background-color: #EDE8DC;
    color: #3D3530;
    border: 1px solid #D4C9B5;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}

/* ══════════════════════════════
   MESSAGE BOX
══════════════════════════════ */
QMessageBox {
    background-color: #EDE8DC;
    color: #3D3530;
}

QMessageBox QLabel {
    color: #3D3530;
    background: transparent;
}

QMessageBox QPushButton {
    min-width: 88px;
    padding: 8px 16px;
}

/* ══════════════════════════════
   PROGRESS BAR
══════════════════════════════ */
QProgressBar {
    background: #EDE8DC;
    border: 1px solid #D4C9B5;
    border-radius: 6px;
    text-align: center;
    color: #3D3530;
    font-size: 11px;
    height: 8px;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8B7355, stop:1 #6B8E7F);
    border-radius: 6px;
}
"""
