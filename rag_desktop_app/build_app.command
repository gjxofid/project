#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════
#  SecondMind — macOS 앱 빌드 스크립트
#  사용법: Finder에서 이 파일을 더블클릭
#
#  빌드 결과물: ~/.cache/secondmind-build/dist/SecondMind.app
#  (가상환경·빌드 산출물은 iCloud 동기화되는 Desktop 밖에 둔다 — dataless 로 멈추는 문제 방지)
# ══════════════════════════════════════════════════════════════════
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="SecondMind"
SPEC_FILE="${SCRIPT_DIR}/${APP_NAME}.spec"
BUILD_ROOT="${HOME}/.cache/secondmind-build"
DIST_APP="${BUILD_ROOT}/dist/${APP_NAME}.app"
DESKTOP_APP="${HOME}/Desktop/${APP_NAME}.app"
VENV_DIR="${HOME}/.venvs/secondmind"   # 개발·빌드 공용 가상환경 (iCloud 밖)

# ── 컬러 출력 ──────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BOLD='\033[1m'; RESET='\033[0m'

banner() { echo -e "\n${BOLD}━━━ $* ━━━${RESET}"; }
ok()     { echo -e "${GREEN}✓${RESET} $*"; }
warn()   { echo -e "${YELLOW}⚠${RESET}  $*"; }
fail()   { echo -e "${RED}✗${RESET}  $*"; }

banner "${APP_NAME} 앱 빌드"
echo "  위치: ${SCRIPT_DIR}"
echo "  시각: $(date '+%Y-%m-%d %H:%M:%S')"


# ── 1. Python 베이스 확인 ─────────────────────────────────────────
banner "Python 환경 확인"

BASE_PYTHON=""
for cmd in python3.11 python3.12 python3.13 python3 python; do
    if command -v "$cmd" &>/dev/null; then
        VER=$("$cmd" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null || echo "")
        if [[ "$VER" == 3.* ]]; then
            BASE_PYTHON="$(command -v "$cmd")"
            break
        fi
    fi
done

if [[ -z "$BASE_PYTHON" ]]; then
    fail "Python 3을 찾을 수 없습니다."
    echo "    https://www.python.org 에서 설치 후 다시 실행하세요."
    read -rp "  Enter를 눌러 종료: "
    exit 1
fi

PY_VER=$("$BASE_PYTHON" --version 2>&1)
ok "베이스 Python: ${PY_VER}  (${BASE_PYTHON})"


# ── 2. 빌드 전용 가상환경 생성 / 재사용 ──────────────────────────
banner "가상환경 (~/.venvs/secondmind)"

if [[ -d "$VENV_DIR" ]]; then
    ok "기존 가상환경 재사용: ${VENV_DIR}"
else
    echo "  가상환경 생성 중..."
    "$BASE_PYTHON" -m venv "$VENV_DIR"
    ok "가상환경 생성: ${VENV_DIR}"
fi

# 가상환경 안의 Python / pip 사용
PYTHON="${VENV_DIR}/bin/python"
PIP="${VENV_DIR}/bin/pip"

ok "가상환경 Python: $("$PYTHON" --version)"


# ── 3. 의존성 설치 ────────────────────────────────────────────────
banner "의존성 설치"

# pip 업그레이드
"$PIP" install --upgrade pip --quiet
ok "pip 최신화"

# requirements.txt 설치
echo "  패키지 설치 중... (처음 실행 시 수 분 소요)"
"$PIP" install -r "${SCRIPT_DIR}/requirements.txt" --quiet
ok "requirements.txt 설치 완료"

# PyInstaller 설치
if ! "$PYTHON" -c "import PyInstaller" 2>/dev/null; then
    echo "  PyInstaller 설치 중..."
    "$PIP" install pyinstaller --quiet
fi
PI_VER=$("$PYTHON" -m PyInstaller --version 2>/dev/null || echo "unknown")
ok "PyInstaller ${PI_VER}"


# ── 4. 아이콘 생성 ────────────────────────────────────────────────
banner "앱 아이콘 준비"

ICON_PATH="${SCRIPT_DIR}/AppIcon.icns"
if [[ ! -f "$ICON_PATH" ]]; then
    # Pillow 설치 후 아이콘 생성 시도
    "$PIP" install pillow --quiet 2>/dev/null || true

    if "$PYTHON" -c "from PIL import Image, ImageDraw" 2>/dev/null && \
       command -v iconutil &>/dev/null; then
        echo "  아이콘 생성 중..."
        SCRIPT_DIR="$SCRIPT_DIR" "$PYTHON" << 'PYEOF'
from PIL import Image, ImageDraw, ImageFont
import os, subprocess, shutil
from pathlib import Path

script_dir = Path(os.environ["SCRIPT_DIR"])
sizes = [16, 32, 64, 128, 256, 512, 1024]
iconset = script_dir / "AppIcon.iconset"
iconset.mkdir(exist_ok=True)

for sz in sizes:
    img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    margin = sz // 8
    r = sz // 5
    d.rounded_rectangle(
        [margin, margin, sz - margin, sz - margin],
        radius=r, fill=(80, 40, 160, 255)
    )
    font_sz = max(sz // 3, 8)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_sz)
    except Exception:
        font = ImageFont.load_default()
    text = "SM"
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(
        ((sz - tw) / 2 - bbox[0], (sz - th) / 2 - bbox[1]),
        text, font=font, fill=(255, 255, 255, 255)
    )
    img.save(iconset / f"icon_{sz}x{sz}.png")
    if sz <= 512:
        img.resize((sz * 2, sz * 2), Image.LANCZOS).save(
            iconset / f"icon_{sz}x{sz}@2x.png"
        )

subprocess.run(
    ["iconutil", "-c", "icns", str(iconset), "-o", str(script_dir / "AppIcon.icns")],
    check=True
)
shutil.rmtree(iconset)
PYEOF
        ok "AppIcon.icns 생성 완료"
    else
        warn "아이콘 생성 생략 — 기본 아이콘으로 진행"
    fi
else
    ok "AppIcon.icns 기존 파일 사용"
fi


# ── 5. 빌드 ──────────────────────────────────────────────────────
banner "PyInstaller 빌드"
echo "  ML 라이브러리 포함 시 10~30분 소요될 수 있습니다."
echo ""

"$PYTHON" -m PyInstaller "${SPEC_FILE}" --clean --noconfirm \
    --workpath "${BUILD_ROOT}/build" --distpath "${BUILD_ROOT}/dist"

if [[ ! -d "$DIST_APP" ]]; then
    fail "빌드 실패: ${DIST_APP} 이 생성되지 않았습니다."
    echo "  위 출력에서 오류 원인을 확인하세요."
    read -rp "  Enter를 눌러 종료: "
    exit 1
fi

APP_SIZE=$(du -sh "$DIST_APP" | cut -f1)
ok "빌드 완료: ${DIST_APP}  (${APP_SIZE})"


# ── 6. 바탕화면 복사 ─────────────────────────────────────────────
banner "배포"
echo ""
read -rp "  바탕화면에 SecondMind.app을 복사할까요? (y/N): " COPY_CHOICE

if [[ "$COPY_CHOICE" =~ ^[Yy]$ ]]; then
    if [[ -d "$DESKTOP_APP" ]]; then
        BACKUP="${HOME}/.Trash/${APP_NAME}_$(date +%Y%m%d_%H%M%S).app"
        mv "$DESKTOP_APP" "$BACKUP"
        warn "기존 앱은 휴지통으로 이동: $(basename "$BACKUP")"
    fi
    ditto "$DIST_APP" "$DESKTOP_APP"
    ok "바탕화면 복사 완료: ~/Desktop/${APP_NAME}.app"
    xattr -cr "$DESKTOP_APP" 2>/dev/null && ok "Gatekeeper 속성 정리 완료" || true
fi


# ── 7. 완료 ──────────────────────────────────────────────────────
banner "완료"
echo ""
echo -e "  ${GREEN}${BOLD}SecondMind.app 빌드 성공!${RESET}"
echo ""
echo "  실행: 바탕화면의 SecondMind.app 더블클릭"
echo "  첫 실행 시 모델 다운로드로 수 분 걸릴 수 있습니다."
echo "  데이터 저장 위치: ~/Library/Application Support/SecondMind/"
echo ""

open "${BUILD_ROOT}/dist/"
read -rp "  Enter를 눌러 종료: "
