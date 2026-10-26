"""
로컬 LLM — transformers 기반 (Ollama 불필요)
SentenceTransformers처럼 첫 실행 시 모델 자동 다운로드 후 캐시 재사용

[메모리 최적화 — 16GB M1 기준]
  - 3B-Instruct float16 ≈ 6GB: OS(2GB) + Qt(0.5GB) + 임베딩(0.5GB) 포함 시 9GB → 안전
  - low_cpu_mem_usage=True: 로딩 중 RAM 피크 억제
  - MPS 디바이스 자동 감지 (Apple Silicon 통합 메모리 활용)

[어댑터]
  data/models/adapter/ 폴더가 있으면 LoRA 어댑터 자동 적용
  ※ 어댑터는 반드시 현재 LLM_MODEL_NAME과 동일한 베이스 모델로 학습된 것이어야 함
"""
from config import LLM_MODEL_NAME, MODELS_DIR

_pipeline = None
ADAPTER_DIR = MODELS_DIR / "adapter"


def _get_pipeline():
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

    tokenizer = AutoTokenizer.from_pretrained(
        LLM_MODEL_NAME,
        cache_dir=str(MODELS_DIR),
        trust_remote_code=True,
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # float16으로 로드 — 7B 모델을 16GB M1에서 안전하게 사용하기 위한 핵심 설정
    # float32 대비 메모리 절반 (7B: ≈14GB vs ≈28GB)
    # low_cpu_mem_usage: 로딩 중 RAM 피크를 줄여 OOM 방지
    model = AutoModelForCausalLM.from_pretrained(
        LLM_MODEL_NAME,
        cache_dir=str(MODELS_DIR),
        trust_remote_code=True,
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
    pipe = _get_pipeline()

    messages = [{"role": "user", "content": prompt}]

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
    import threading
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
    gen_thread = threading.Thread(target=model.generate, kwargs=gen_kwargs, daemon=True)
    gen_thread.start()

    for token in streamer:
        yield token

    gen_thread.join()
