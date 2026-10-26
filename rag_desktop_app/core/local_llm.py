"""
로컬 LLM — 첫 실행 시 모델 자동 다운로드 후 캐시 재사용 (Ollama 불필요)

[실행 방식 두 가지]
  1) MLX 8bit (Apple Silicon 기본) — mlx-lm 설치 + 기본 모델(Qwen2.5-3B) + 어댑터 없음
     측정 (M1 16GB, RAG 프롬프트 616토큰): 8.7 → 15.3 tok/s, 로딩 15s → 1.7s,
     메모리 ≈6GB → ≈3.3GB, 답변은 float16 과 같았다.
     (4bit 는 31 tok/s 였지만 근거를 엉뚱한 조건에 붙이는 오답이 나와 쓰지 않는다)
  2) transformers float16 + MPS — 그 외 모든 경우 (다른 모델 · LoRA 어댑터 · mlx 미설치)

[어댑터]
  data/models/adapter/ 폴더가 있으면 LoRA 어댑터 자동 적용 (transformers 경로)
  ※ 어댑터는 반드시 현재 LLM_MODEL_NAME과 동일한 베이스 모델로 학습된 것이어야 함
"""
import queue
import sys
import threading
import time
from typing import Iterator, Optional

from config import LLM_MODEL_NAME, MODELS_DIR, local_first

# 설정의 모델 이름 → 같은 모델의 MLX 8bit 변환본. 없는 모델은 transformers 로 돈다.
_MLX_EQUIVALENT = {
    "Qwen/Qwen2.5-3B-Instruct": "mlx-community/Qwen2.5-3B-Instruct-8bit",
}

_pipeline = None
_load_lock = threading.Lock()
# 같은 모델로 두 스레드가 동시에 생성하지 않도록 (MPS 는 스레드 안전 보장 없음) — 나중 요청은 기다린다
_gen_lock = threading.Lock()
ADAPTER_DIR = MODELS_DIR / "adapter"


# ── MLX 경로 ─────────────────────────────────────────────────────────────────

def _mlx_repo() -> Optional[str]:
    """MLX 로 돌릴 모델 저장소 이름. MLX 를 쓸 수 없으면 None → transformers 경로."""
    if (ADAPTER_DIR / "adapter_config.json").exists():
        return None                      # LoRA 어댑터는 peft(transformers) 로만 적용된다
    repo = _MLX_EQUIVALENT.get(LLM_MODEL_NAME)
    if repo is None:
        return None
    try:
        import mlx_lm  # noqa: F401
    except Exception:                    # 미설치 · 인텔 맥 등
        return None
    return repo


class _MlxRunner:
    """모델 로드와 모든 생성을 전용 스레드 하나에서 한다.

    MLX 의 GPU 스트림은 만든 스레드에 묶일 수 있어, QThread·워밍업 스레드가 직접 부르지 않고
    요청을 대기열에 넣고 토큰을 받아 간다. 한 번에 한 요청씩 처리되므로 동시 생성도 생기지 않는다.
    """

    _DONE = object()

    def __init__(self, repo: str):
        self._repo = repo
        self._jobs: "queue.Queue" = queue.Queue()
        threading.Thread(target=self._loop, name="mlx-llm", daemon=True).start()

    def _loop(self):
        model = tok = None
        while True:
            prompt, max_tokens, out = self._jobs.get()
            try:
                if model is None:
                    from huggingface_hub import snapshot_download
                    from mlx_lm import load
                    # stderr: 번들 앱에서는 stderr 만 logs/ 파일로 남는다 (stdout 은 버려짐)
                    print(f"[LLM] 모델 로딩 중: {self._repo} (MLX)", file=sys.stderr)
                    t0 = time.perf_counter()
                    model, tok = load(local_first(snapshot_download, self._repo, cache_dir=str(MODELS_DIR)))
                    print(f"[LLM] 모델 로딩 완료 (MLX, {time.perf_counter() - t0:.1f}s)",
                          file=sys.stderr)
                from mlx_lm import stream_generate
                from mlx_lm.sample_utils import make_logits_processors
                text = tok.apply_chat_template([{"role": "user", "content": prompt}],
                                               tokenize=False, add_generation_prompt=True)
                # 샘플러 기본값 = 그리디 (transformers 경로의 do_sample=False 와 같음)
                for r in stream_generate(model, tok, text, max_tokens=max_tokens,
                                         logits_processors=make_logits_processors(
                                             repetition_penalty=1.1)):
                    out.put(r.text)
                out.put(self._DONE)
            except Exception as exc:             # 호출한 스레드에서 다시 raise
                print(f"[LLM] MLX 오류: {type(exc).__name__}: {exc}", file=sys.stderr)
                out.put(exc)

    def stream(self, prompt: str, max_tokens: int) -> Iterator[str]:
        out: "queue.Queue" = queue.Queue()
        self._jobs.put((prompt, max_tokens, out))
        while True:
            item = out.get()
            if item is self._DONE:
                return
            if isinstance(item, Exception):
                raise item
            yield item


_mlx_runner: Optional[_MlxRunner] = None


def _get_mlx_runner(repo: str) -> _MlxRunner:
    global _mlx_runner
    with _load_lock:
        if _mlx_runner is None:
            _mlx_runner = _MlxRunner(repo)
        return _mlx_runner


def warm_up() -> None:
    """앱 시작 직후 백그라운드에서 호출 — 실제로 쓸 실행 방식의 모델만 미리 올린다."""
    repo = _mlx_repo()
    if repo:
        # 한 토큰 실제로 생성 — Metal 커널까지 미리 준비돼 첫 질문이 빨라지고, 번들에서 생성이 되는지도 확인된다
        t0 = time.perf_counter()
        out = "".join(_get_mlx_runner(repo).stream("안녕", 1))
        print(f"[LLM] 워밍업 완료 ({time.perf_counter() - t0:.1f}s, {out!r})", file=sys.stderr)
    else:
        _get_pipeline()


# ── transformers 경로 ────────────────────────────────────────────────────────


def _get_pipeline():
    # 두 워커(요약·메일 등)가 동시에 불러 6GB 모델을 두 번 올리지 않도록
    with _load_lock:
        return _load_pipeline()


def _load_pipeline():
    global _pipeline
    if _pipeline is not None:
        return _pipeline

    from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
    import torch

    # 디바이스 자동 선택: MPS(Apple Silicon) > CUDA > CPU
    if torch.backends.mps.is_available():
        device = "mps"
    elif torch.cuda.is_available():
        device = "cuda"
    else:
        device = "cpu"

    print(f"[LLM] 모델 로딩 중: {LLM_MODEL_NAME} (device={device})")

    tokenizer = local_first(AutoTokenizer.from_pretrained, LLM_MODEL_NAME, cache_dir=str(MODELS_DIR))
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # float16으로 로드 — 7B 모델을 16GB M1에서 안전하게 사용하기 위한 핵심 설정
    # float32 대비 메모리 절반 (7B: ≈14GB vs ≈28GB)
    # low_cpu_mem_usage: 로딩 중 RAM 피크를 줄여 OOM 방지
    model = local_first(
        AutoModelForCausalLM.from_pretrained,
        LLM_MODEL_NAME,
        cache_dir=str(MODELS_DIR),
        torch_dtype=torch.float16,
        low_cpu_mem_usage=True,
    )

    # LoRA 어댑터 자동 적용 (data/models/adapter/ 존재 시)
    if ADAPTER_DIR.exists() and (ADAPTER_DIR / "adapter_config.json").exists():
        try:
            from peft import PeftModel
            print(f"[LLM] LoRA 어댑터 적용 중: {ADAPTER_DIR}")
            model = PeftModel.from_pretrained(model, str(ADAPTER_DIR))
            model = model.merge_and_unload()
            print("[LLM] 어댑터 병합 완료")
        except Exception as e:
            print(f"[LLM] 어댑터 적용 실패 (기본 모델 사용): {e}")

    model = model.to(device)
    print(f"[LLM] 모델 로딩 완료 ({device})")

    _pipeline = pipeline(
        "text-generation",
        model=model,
        tokenizer=tokenizer,
        device=device,
    )
    return _pipeline


def generate(prompt: str, max_new_tokens: int = 512) -> str:
    """프롬프트를 받아 텍스트 생성 (비스트리밍)"""
    repo = _mlx_repo()
    if repo:
        return "".join(_get_mlx_runner(repo).stream(prompt, max_new_tokens)).strip()

    pipe = _get_pipeline()

    messages = [{"role": "user", "content": prompt}]

    with _gen_lock:
        outputs = pipe(
            messages,
            max_new_tokens=max_new_tokens,
            do_sample=False,           # 그리디 디코딩 — do_sample=True 대비 15~25% 빠름
            repetition_penalty=1.1,
            pad_token_id=pipe.tokenizer.eos_token_id,
        )

    # chat template 결과에서 assistant 응답만 추출
    result = outputs[0]["generated_text"]
    if isinstance(result, list):
        for msg in reversed(result):
            if msg.get("role") == "assistant":
                return msg.get("content", "").strip()

    return str(result).strip()


def generate_stream(prompt: str, max_new_tokens: int = 512):
    """
    스트리밍 텍스트 생성 — 토큰 단위로 yield.

    사용법:
        for token in generate_stream(prompt):
            print(token, end="", flush=True)

    transformers TextIteratorStreamer 기반.
    생성 스레드는 별도 daemon 스레드에서 실행되므로
    호출자 스레드(QThread)가 블록되지 않고 토큰을 소비할 수 있음.
    """
    repo = _mlx_repo()
    if repo:
        yield from _get_mlx_runner(repo).stream(prompt, max_new_tokens)
        return

    from transformers import TextIteratorStreamer

    pipe = _get_pipeline()
    tokenizer = pipe.tokenizer
    model     = pipe.model

    # chat template 적용
    try:
        input_text = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
        )
    except Exception:
        input_text = prompt

    inputs = tokenizer(input_text, return_tensors="pt").to(model.device)

    streamer = TextIteratorStreamer(
        tokenizer,
        skip_prompt=True,       # 입력 프롬프트는 스트림에서 제외
        skip_special_tokens=True,
    )

    gen_kwargs = {
        **inputs,
        "streamer": streamer,
        "max_new_tokens": max_new_tokens,
        "do_sample": False,
        "repetition_penalty": 1.1,
        "pad_token_id": tokenizer.eos_token_id,
    }

    # 별도 스레드에서 생성 (호출 스레드는 streamer에서 토큰 소비)
    def _locked_generate(**kw):
        with _gen_lock:
            model.generate(**kw)

    gen_thread = threading.Thread(target=_locked_generate, kwargs=gen_kwargs, daemon=True)
    gen_thread.start()

    for token in streamer:
        yield token

    gen_thread.join()
