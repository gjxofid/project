from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QSpinBox, QSlider, QFrame, QMessageBox, QGroupBox, QCheckBox,
    QScrollArea,
)
from PySide6.QtCore import Qt


class SettingsWidget(QWidget):
    """설정 페이지 — settings.json 기반 런타임 설정 변경"""

    def __init__(self):
        super().__init__()
        self._setup_ui()
        self._load()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # 스크롤 영역
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        inner_widget = QWidget()
        inner_widget.setObjectName("settings_inner")
        inner_widget.setStyleSheet("#settings_inner { background: transparent; }")
        root = QVBoxLayout(inner_widget)
        root.setContentsMargins(32, 24, 32, 24)
        root.setSpacing(28)

        # ── AI 모델 설정 ──
        model_group = QGroupBox("AI 모델 설정")
        model_layout = QVBoxLayout(model_group)
        model_layout.setContentsMargins(18, 22, 18, 18)
        model_layout.setSpacing(14)

        model_layout.addWidget(self._label("답변 모델"))
        self.llm_model = QLineEdit()
        self.llm_model.setPlaceholderText("Qwen/Qwen2.5-0.5B-Instruct")
        self.llm_model.setFixedHeight(40)
        model_layout.addWidget(self.llm_model)

        model_layout.addWidget(self._label("검색 모델 (문장 임베딩)"))
        self.emb_model = QLineEdit()
        self.emb_model.setPlaceholderText("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
        self.emb_model.setFixedHeight(40)
        model_layout.addWidget(self.emb_model)

        model_layout.addWidget(self._label("답변 최대 길이 (토큰)"))
        self.max_tokens = QSpinBox()
        self.max_tokens.setRange(64, 2048)
        self.max_tokens.setSingleStep(64)
        self.max_tokens.setFixedHeight(40)
        model_layout.addWidget(self.max_tokens)

        root.addWidget(model_group)

        # ── 검색 설정 ──
        search_group = QGroupBox("검색 설정")
        search_layout = QVBoxLayout(search_group)
        search_layout.setContentsMargins(18, 22, 18, 18)
        search_layout.setSpacing(14)

        search_layout.addWidget(self._label("답변에 참고할 문서 조각 수"))
        topk_row = QHBoxLayout()
        topk_row.setSpacing(12)
        self.topk_slider = QSlider(Qt.Horizontal)
        self.topk_slider.setRange(1, 20)
        self.topk_slider.setTickInterval(1)
        self.topk_lbl = QLabel("5")
        self.topk_lbl.setFixedWidth(36)
        self.topk_lbl.setStyleSheet("color: #1C2633; font-size: 14px; font-weight: bold; background: transparent;")
        self.topk_slider.valueChanged.connect(lambda v: self.topk_lbl.setText(str(v)))
        topk_row.addWidget(self.topk_slider)
        topk_row.addWidget(self.topk_lbl)
        search_layout.addLayout(topk_row)

        search_layout.addWidget(self._label("문서 조각 크기 (토큰)"))
        self.chunk_size = QSpinBox()
        self.chunk_size.setRange(32, 128)
        self.chunk_size.setSingleStep(4)
        self.chunk_size.setFixedHeight(40)
        search_layout.addWidget(self.chunk_size)

        search_layout.addWidget(self._label("조각끼리 겹치는 길이 (토큰)"))
        self.chunk_overlap = QSpinBox()
        self.chunk_overlap.setRange(0, 48)
        self.chunk_overlap.setSingleStep(4)
        self.chunk_overlap.setFixedHeight(40)
        search_layout.addWidget(self.chunk_overlap)

        root.addWidget(search_group)

        # ── 반문 엔진 설정 (PLAN_08) ──
        disambig_group = QGroupBox("되묻기")
        disambig_layout = QVBoxLayout(disambig_group)
        disambig_layout.setContentsMargins(18, 22, 18, 18)
        disambig_layout.setSpacing(14)

        self.disambig_enabled = QCheckBox("짧고 모호한 질문에 해석 후보 제안")
        self.disambig_enabled.setStyleSheet(
            "QCheckBox { color: #1C2633; font-size: 13px; background: transparent; }"
        )
        disambig_layout.addWidget(self.disambig_enabled)

        disambig_layout.addWidget(self._label("질문이 이 토큰 수 이하일 때"))
        self.disambig_max_tokens = QSpinBox()
        self.disambig_max_tokens.setRange(4, 40)
        self.disambig_max_tokens.setFixedHeight(40)
        disambig_layout.addWidget(self.disambig_max_tokens)

        disambig_layout.addWidget(self._label("명사가 이 개수 이하일 때"))
        self.disambig_max_nouns = QSpinBox()
        self.disambig_max_nouns.setRange(1, 10)
        self.disambig_max_nouns.setFixedHeight(40)
        disambig_layout.addWidget(self.disambig_max_nouns)

        root.addWidget(disambig_group)

        # ── 파일 설정 ──
        file_group = QGroupBox("파일 설정")
        file_layout = QVBoxLayout(file_group)
        file_layout.setContentsMargins(18, 22, 18, 18)
        file_layout.setSpacing(14)

        file_layout.addWidget(self._label("최대 파일 크기 (MB)"))
        self.max_file_mb = QSpinBox()
        self.max_file_mb.setRange(1, 500)
        self.max_file_mb.setFixedHeight(40)
        file_layout.addWidget(self.max_file_mb)

        root.addWidget(file_group)

        # ── 버튼 ──
        root.addStretch()
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        reset_btn = QPushButton("기본값 복원")
        reset_btn.setFixedHeight(40)
        reset_btn.clicked.connect(self._reset)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()
        save_btn = QPushButton("저장")
        save_btn.setObjectName("primary_btn")
        save_btn.setFixedHeight(40)
        save_btn.setFixedWidth(120)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

        notice = QLabel("* 모델명 변경은 앱 재시작 후 적용됩니다.")
        notice.setStyleSheet("color: #5F6B79; font-size: 12px; background: transparent;")
        root.addWidget(notice)

        scroll.setWidget(inner_widget)
        outer.addWidget(scroll)

    def _label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #556170; font-size: 13px; background: transparent;")
        return lbl

    def _load(self):
        from config import load_settings
        s = load_settings()
        self.llm_model.setText(s.get("llm_model_name", ""))
        self.emb_model.setText(s.get("embedding_model_name", ""))
        self.max_tokens.setValue(s.get("llm_max_new_tokens", 512))
        self.topk_slider.setValue(s.get("rag_top_k", 5))
        self.chunk_size.setValue(s.get("chunk_size", 120))
        self.chunk_overlap.setValue(s.get("chunk_overlap", 24))
        self.max_file_mb.setValue(s.get("max_file_size_mb", 50))
        self.disambig_enabled.setChecked(bool(s.get("disambiguate_enabled", True)))
        self.disambig_max_tokens.setValue(int(s.get("disambiguate_max_tokens", 12)))
        self.disambig_max_nouns.setValue(int(s.get("disambiguate_max_nouns", 3)))

    def _save(self):
        from config import save_settings, load_settings
        settings = load_settings()
        new = {
            "llm_model_name": self.llm_model.text().strip() or "Qwen/Qwen2.5-3B-Instruct",
            "embedding_model_name": self.emb_model.text().strip() or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            "llm_max_new_tokens": self.max_tokens.value(),
            "rag_top_k": self.topk_slider.value(),
            "chunk_size": self.chunk_size.value(),
            "chunk_overlap": self.chunk_overlap.value(),
            "max_file_size_mb": self.max_file_mb.value(),
            "disambiguate_enabled": self.disambig_enabled.isChecked(),
            "disambiguate_max_tokens": self.disambig_max_tokens.value(),
            "disambiguate_max_nouns": self.disambig_max_nouns.value(),
        }

        # 문서 색인에 쓰인 값 — 바꾸면 기존 문서는 다시 처리 전까지 검색에서 빠지거나 섞인다
        reindex = [k for k in ("embedding_model_name", "chunk_size", "chunk_overlap")
                   if settings.get(k) != new[k]]
        if reindex and QMessageBox.question(
            self, "문서를 다시 처리해야 해요",
            "임베딩 모델이나 청크 크기를 바꾸면, 기존 문서는 새 방식으로 다시 처리하기 전까지\n"
            "검색에서 빠지거나 예전 방식과 섞여요.\n\n"
            "저장한 뒤 앱을 다시 시작하고, 문서 목록의 '모든 문서 다시 처리'를 눌러 주세요.\n\n"
            "저장할까요?",
        ) != QMessageBox.Yes:
            return

        notes = ["앱을 다시 시작하면 적용돼요."]
        default_llm = "Qwen/Qwen2.5-3B-Instruct"
        if new["llm_model_name"] != default_llm and settings.get("llm_model_name") == default_llm:
            notes.append("기본 모델이 아니면 빠른 MLX 실행 대신 느린 방식(메모리 약 2배)으로 동작해요.")
        if reindex:
            notes.append("다시 시작한 뒤 '모든 문서 다시 처리'를 잊지 마세요.")

        settings.update(new)
        try:
            save_settings(settings)
            QMessageBox.information(self, "저장 완료", "설정을 저장했어요.\n" + "\n".join(notes))
        except Exception as e:
            QMessageBox.critical(self, "저장 실패", str(e))

    def _reset(self):
        reply = QMessageBox.question(
            self, "기본값 복원", "모든 설정을 기본값으로 복원하시겠습니까?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        from config import _DEFAULTS, save_settings
        save_settings(dict(_DEFAULTS))
        self._load()
        QMessageBox.information(self, "완료", "기본값으로 복원되었습니다.")
