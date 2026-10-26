"""LLM 실행 방식 선택 · MLX 전용 스레드 테스트 (실제 모델 없이 가짜 mlx_lm 사용)."""
import sys
import threading
import types

import pytest

import core.local_llm as llm


@pytest.fixture
def fake_mlx(monkeypatch, tmp_path):
    """mlx_lm · huggingface_hub 를 가짜로 바꾸고, 생성이 어느 스레드에서 돌았는지 기록한다."""
    seen = {"load": [], "gen": []}

    mlx_lm = types.ModuleType("mlx_lm")

    class Tok:
        def apply_chat_template(self, messages, tokenize, add_generation_prompt):
            return messages[0]["content"]

    def load(path):
        seen["load"].append(threading.current_thread().name)
        return object(), Tok()

    def stream_generate(model, tok, text, max_tokens, logits_processors):
        seen["gen"].append(threading.current_thread().name)
        if text == "boom":
            raise RuntimeError("metal 오류")
        for word in text.split():
            yield types.SimpleNamespace(text=word + " ")

    mlx_lm.load = load
    mlx_lm.stream_generate = stream_generate
    sample_utils = types.ModuleType("mlx_lm.sample_utils")
    sample_utils.make_logits_processors = lambda repetition_penalty: []
    hub = types.ModuleType("huggingface_hub")
    hub.snapshot_download = lambda repo, cache_dir, local_files_only=False: f"/models/{repo}"

    monkeypatch.setitem(sys.modules, "mlx_lm", mlx_lm)
    monkeypatch.setitem(sys.modules, "mlx_lm.sample_utils", sample_utils)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    monkeypatch.setattr(llm, "ADAPTER_DIR", tmp_path / "adapter")
    monkeypatch.setattr(llm, "LLM_MODEL_NAME", "Qwen/Qwen2.5-3B-Instruct")
    monkeypatch.setattr(llm, "_mlx_runner", None)
    return seen


def test_local_first_skips_network_when_cached():
    """캐시에 있으면 local_files_only=True 한 번으로 끝 — 서버에 묻지 않는다 (오프라인 즉시 시작)."""
    from config import local_first
    calls = []

    def loader(name, cache_dir, local_files_only=False):
        calls.append(local_files_only)
        return f"loaded {name}"

    assert local_first(loader, "m", cache_dir="/c") == "loaded m"
    assert calls == [True]


def test_local_first_downloads_when_not_cached():
    """캐시에 없을 때(첫 실행)만 평소처럼 내려받는다."""
    from config import local_first
    calls = []

    def loader(name, cache_dir, local_files_only=False):
        calls.append(local_files_only)
        if local_files_only:
            raise OSError("not in cache")
        return "downloaded"

    assert local_first(loader, "m", cache_dir="/c") == "downloaded"
    assert calls == [True, False]


def test_mlx_used_for_default_model(fake_mlx):
    assert llm._mlx_repo() == "mlx-community/Qwen2.5-3B-Instruct-8bit"


def test_transformers_for_other_model_or_adapter(fake_mlx, monkeypatch):
    monkeypatch.setattr(llm, "LLM_MODEL_NAME", "someone/other-model")
    assert llm._mlx_repo() is None
    monkeypatch.setattr(llm, "LLM_MODEL_NAME", "Qwen/Qwen2.5-3B-Instruct")
    (llm.ADAPTER_DIR).mkdir()
    (llm.ADAPTER_DIR / "adapter_config.json").write_text("{}")
    assert llm._mlx_repo() is None


def test_transformers_when_mlx_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "ADAPTER_DIR", tmp_path / "adapter")
    monkeypatch.setattr(llm, "LLM_MODEL_NAME", "Qwen/Qwen2.5-3B-Instruct")
    monkeypatch.setitem(sys.modules, "mlx_lm", None)       # import 실패
    assert llm._mlx_repo() is None


def test_load_and_generate_run_on_one_mlx_thread(fake_mlx):
    """워밍업 스레드·여러 작업 스레드에서 불러도 로드·생성은 전용 스레드 하나에서만 돈다."""
    t = threading.Thread(target=llm.warm_up, name="warmup")
    t.start()
    t.join()
    results = []
    workers = [threading.Thread(target=lambda: results.append(llm.generate("교착 상태 네 조건")),
                                name=f"qthread{i}") for i in range(3)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()

    assert results == ["교착 상태 네 조건"] * 3
    assert list(llm.generate_stream("a b")) == ["a ", "b "]
    assert fake_mlx["load"] == ["mlx-llm"]                 # 한 번만 로드
    assert set(fake_mlx["gen"]) == {"mlx-llm"}


def test_mlx_error_is_raised_in_caller_and_runner_survives(fake_mlx):
    with pytest.raises(RuntimeError, match="metal"):
        llm.generate("boom")
    assert llm.generate("다시 된다") == "다시 된다"
