from typing import List
import warnings
import numpy as np
from config import EMBEDDING_MODEL_NAME, MODELS_DIR, EMBEDDING_MAX_TOKENS


class LocalEmbedder:

    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(
            EMBEDDING_MODEL_NAME,
            cache_folder=str(MODELS_DIR),
        )
        # PLAN_07: 모델의 실제 max_seq_length 와 config 값 일치 확인
        actual_max = getattr(self.model, "max_seq_length", None)
        if actual_max is not None and actual_max < EMBEDDING_MAX_TOKENS:
            warnings.warn(
                f"[LocalEmbedder] config.EMBEDDING_MAX_TOKENS={EMBEDDING_MAX_TOKENS} "
                f"가 모델 max_seq_length={actual_max} 보다 큽니다. "
                f"청크가 잘릴 수 있습니다."
            )
        self.max_seq_length = actual_max or EMBEDDING_MAX_TOKENS

    def encode(self, texts: List[str]) -> np.ndarray:
        """텍스트 리스트를 벡터 배열로 변환 (배치 처리)"""
        vectors = self.model.encode(
            texts,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return vectors.astype(np.float32)
