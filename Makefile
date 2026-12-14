# 저장소 일관성 확인. 세션 시작(./init.sh)과 끝(clock out)에 실행한다.
.PHONY: check agents-lines test lint build

check: agents-lines test lint build
	@echo "make check: OK"

agents-lines:  ## AGENTS.md는 100줄 이내
	@n=$$(wc -l < AGENTS.md); test $$n -le 100 || { echo "AGENTS.md $$n줄 > 100: 컴팩션 필요"; exit 1; }

test:
	cd backend && uv run pytest -q
	cd frontend && npm test

lint:
	cd frontend && npm run lint

build:
	cd frontend && npm run build
