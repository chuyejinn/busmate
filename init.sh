#!/usr/bin/env bash
# 세션 시작 루틴(clock in). 맥(macOS)과 WSL(리눅스)을 자동으로 구분한다.
# 사용: ./init.sh          준비물 점검 → PROGRESS·DECISION 출력 → make check
#       ./init.sh --check  준비물 점검만
set -euo pipefail
cd "$(dirname "$0")"

# ---------- 0. 준비물 점검 ----------
case "$(uname -s)" in
  Darwin) OS=mac ;;
  Linux) grep -qi microsoft /proc/version 2>/dev/null && OS=wsl || OS=linux ;;
  *) OS=other ;;
esac
OS="${INIT_OS:-$OS}"   # 점검 문구 시험용 (예: INIT_OS=mac ./init.sh --check)

# 준비물마다 설치 방법: hint <이름>
hint() {
  case "$OS:$1" in
    mac:git)      echo "xcode-select --install" ;;
    mac:node)     echo "brew install node   (또는 nvm: https://github.com/nvm-sh/nvm)" ;;
    mac:uv)       echo "brew install uv   (또는 curl -LsSf https://astral.sh/uv/install.sh | sh)" ;;
    mac:make)     echo "xcode-select --install" ;;
    mac:gh)       echo "brew install gh && gh auth login" ;;
    mac:chromium) echo "cd frontend && npx playwright install chromium" ;;
    *:claude)     echo "npm install -g @anthropic-ai/claude-code" ;;
    *:git)        echo "sudo apt install -y git" ;;
    *:node)       echo "nvm 설치 후 nvm install --lts   (https://github.com/nvm-sh/nvm)" ;;
    *:uv)         echo "curl -LsSf https://astral.sh/uv/install.sh | sh" ;;
    *:make)       echo "sudo apt install -y make   (sudo 없이: cd /tmp && apt-get download make && mkdir -p ~/.local/opt/make && dpkg-deb -x make_*.deb ~/.local/opt/make && ln -sf ~/.local/opt/make/usr/bin/make ~/.local/bin/make)" ;;
    *:gh)         echo "sudo apt install -y gh && gh auth login" ;;
    *:chromium)   echo "cd frontend && npx playwright install chromium   (라이브러리 오류가 나면: sudo npx playwright install-deps chromium)" ;;
  esac
}

missing=0
need() { # need <명령> <설명>
  if command -v "$1" >/dev/null 2>&1; then echo "  ✓ $2"
  else echo "  ✗ $2 — 설치: $(hint "$1")"; missing=1; fi
}
want() { # want <명령> <설명> : 없어도 진행은 된다
  if command -v "$1" >/dev/null 2>&1; then echo "  ✓ $2"
  else echo "  △ $2 (선택) — 설치: $(hint "$1")"; fi
}

echo "== 0. 준비물 점검 (OS: $OS)"
need git  "git"
command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1 && echo "  ✓ node $(node -v), npm" || { echo "  ✗ node·npm — 설치: $(hint node)"; missing=1; }
need uv   "uv (Python 3.12는 uv가 받는다)"
need make "make (make check)"
want gh   "gh (PR 만들기)"
want claude "claude (Claude Code CLI)"

# Playwright Chromium (e2e_tester가 쓰는 .mcp.json)
if [ "$OS" = mac ]; then PW="$HOME/Library/Caches/ms-playwright"; else PW="$HOME/.cache/ms-playwright"; fi
if ls -d "$PW"/chromium-* >/dev/null 2>&1; then echo "  ✓ Playwright Chromium"
else echo "  △ Playwright Chromium (e2e에 필요) — 설치: $(hint chromium)"; fi

# API 키: 값은 출력하지 않고 이름만
ENVF=backend/.env
if [ ! -f "$ENVF" ]; then
  echo "  ✗ $ENVF 없음 — cp backend/.env.example backend/.env 후 키를 채우세요 (git·채팅으로 옮기지 말 것)"; missing=1
else
  for k in $(grep -oE '^[A-Z_]+' backend/.env.example); do
    v=$(grep -E "^$k=" "$ENVF" | head -1 | cut -d= -f2- || true)
    [ -n "$v" ] && echo "  ✓ $k" || { echo "  ✗ $k 비어 있음 ($ENVF)"; missing=1; }
  done
fi

if [ "$missing" = 1 ]; then echo; echo "✗ 표시를 먼저 준비한 뒤 ./init.sh를 다시 실행하세요."; exit 1; fi
[ "${1:-}" = "--check" ] && { echo; echo "준비물 점검 통과"; exit 0; }

# ---------- 1~4. 세션 시작 ----------
echo; echo "== 1. 저장소"
git status -sb | head -1
echo "  (PROGRESS.md의 작업 브랜치와 다르면 git switch <브랜치>)"

echo; echo "== 2. PROGRESS.md 현재 상태"
sed -n '/^## 현재 상태/,/^## 실행 방법/p' PROGRESS.md | sed '$d'

echo "== 3. DECISION.md 결정 목록"
sed -n '/^## 기록/,$p' DECISION.md | grep '^### ' | sed 's/^### /- /'

echo; echo "== 4. make check"
[ -d frontend/node_modules ] || (cd frontend && npm install)
(cd backend && uv sync -q)
make check

echo; echo "== 5. PROGRESS.md '다음 step'부터 이어서 진행하세요."
