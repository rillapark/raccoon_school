# CLAUDE.md — 너구리 이직사관학교 (raccoon-academy)

수강생 "릴라씨"의 이직을 돕는 멀티 에이전트 시스템.
교관 에이전트들이 채용공고 분석 · 지식 조사 · 토이 프로젝트 기획을 하고, 다른 회사 모델의 검수관이 통과/반려한다.
모든 동작은 이벤트로 기록되어 픽셀 아트 교실에 실시간으로 표시된다.

**전체 명세: `docs/SPEC.md` — 작업 전에 반드시 읽을 것.**

## 현재 단계
- [x] Phase 0 — 뼈대
- [ ] Phase 1 — 글자로만 2인 루프 (공고분석관 + 검수관) ← 지금 여기까지가 목표
  - 코드·mock 테스트 완료. 남은 것: 실제 API 키로 공고 1개 실행 확인 (`uv run pytest -m live` + CLI)
- [x] Phase 2 — 실시간 화면 연결 (도형만)
  - mock 모델로 브라우저 확인 완료 (실행 시작 → 사각형 이동·말풍선, 사람 확인, 다시보기)
- [x] Phase 3 — 픽셀 아트
  - 너구리·교실 자체 제작 (`frontend/art/` → `npm run sprites`), 폰트 갈무리. 출처: `frontend/ASSETS.md`
- [ ] Phase 4 — 교관 확장

Phase를 끝낼 때마다 위 체크박스를 갱신한다.

## 기술 스택
- 백엔드: Python 3.11+, uv, LiteLLM, LangGraph, Pydantic v2, FastAPI, SQLite
- 프론트: Vite + TypeScript + Phaser
- 라이브러리 API는 자주 바뀌므로 구현 전 공식 문서로 현재 사용법을 확인한다

## 명령어
- 설치: `cd backend && uv sync`
- 테스트: `cd backend && uv run pytest` (mock만, 실제 API 호출 없음)
- 실제 API 테스트: `cd backend && uv run pytest -m live` (`.env` 키 필요)
- CLI (Phase 1): `cd backend && uv run python -m app.cli --postings examples/posting_sample.txt`
  - 공고 여러 개는 파일 안에서 `---` 줄로 구분
  - 반려 루프 확인: `--bad-first-draft examples/bad_draft.json` (첫 초안을 불량 JSON으로 교체)
  - 결과: `notes/<run_id>/*.md`, 이벤트·실행 기록: `data/academy.db`
- 서버: `cd backend && uv run uvicorn app.main:create_app --factory --reload` (포트 8000)
  - API 키 없이: 앞에 `RACCOON_MOCK_LLM=1` (대본 모델, 비용 0, 반려 1회 → 통과). CLI는 `--mock`
  - mock에서 공고에 `[mock:always-reject]`를 넣으면 계속 반려되어 사람 확인 단계로 감
- 프론트: `cd frontend && npm install && npm run dev` → http://localhost:5173 (`/api`, `/ws`를 8000으로 프록시)
  - 테스트: `npm test` (vitest) / 빌드: `npm run build`
  - 픽셀 아트 다시 생성: `npm run sprites` (`art/*.mjs` → `public/assets/*.png`, `src/generated/sprites.json`)
  - action ↔ 애니메이션 대응표: `frontend/src/scene/animations.ts`
- API: SPEC §9 + `GET /agents`(이름표), `GET /runs`(다시보기 목록). WebSocket은 접속 시 이전 이벤트 → 실시간 순서로 보냄

## 반드시 지킬 규칙
1. **모든 LLM 호출은 `backend/app/llm.py`를 거친다.** 노드에서 litellm을 직접 부르지 않는다.
2. **모델명을 코드에 하드코딩하지 않는다.** 항상 `config/agents.yaml`에서 읽는다.
3. **모든 LLM 출력은 Pydantic 스키마로 검증한다** (`backend/app/schemas.py`).
4. **에이전트가 무언가 하면 반드시 이벤트를 발생시킨다** (`backend/app/events.py`). 프론트는 이벤트로만 움직이며, 이벤트 없는 가짜 애니메이션은 만들지 않는다.
5. **비용·루프 한도**: `max_review_retries`, `run_budget_usd`를 항상 확인한다.
6. **개인정보**: 프로필·이력서는 `privacy.mask()`를 거친 뒤에만 모델에 보낸다.
7. **커밋 금지 파일**: `.env`, `config/profile.yaml`, `notes/`
8. 기본 테스트는 실제 API를 호출하지 않는다 (mock 사용). 실제 호출 테스트는 `@pytest.mark.live`.

## 코드 스타일
- 코드 식별자·주석은 영어, 사용자에게 보이는 문구(말풍선, 노트, 에러 메시지)는 한국어
- 타입 힌트 필수, 함수는 작게
- 새 에이전트 추가 = 프롬프트(`backend/prompts/<agent_id>.md`) + 스키마 + 노드 + `agents.yaml` 항목 + 테스트

## 작업 방식
- 한 번에 한 Phase만 진행한다. 시작 전에 계획(만들 파일, 순서)을 먼저 보여주고 확인을 받는다.
- Phase 완료 조건(`docs/SPEC.md` §13)을 테스트로 확인한 뒤 보고한다.
- 명세와 다르게 해야 할 이유가 생기면 임의로 바꾸지 말고 먼저 물어본다.
- 명세의 미정 사항(§14)은 기본값으로 진행하되, 결정이 필요하면 알려준다.
