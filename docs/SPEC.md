# 너구리 이직사관학교 — 구현 명세서 (SPEC)

> 이 문서는 Claude Code가 구현할 때 기준으로 삼는 명세서다.
> 프로젝트 코드명: `raccoon-academy`
> 원본 설계도(사람용 화이트보드): https://claude.ai/artifact/CmjeCLNeyAkaQ7ZeoVxkER

---

## 1. 한 줄 요약

수강생 "릴라씨"의 이직을 돕는 **멀티 에이전트 시스템**.
교장 에이전트가 과제를 나누고, 교관 에이전트들이 작성하면, **작성자와 다른 회사 모델**을 쓰는 검수관이 통과/반려한다.
모든 에이전트 동작은 **이벤트**로 기록되고, 브라우저의 **픽셀 아트 교실**에서 캐릭터 움직임으로 실시간 표시된다.

## 2. 목표 / 비목표

**목표**
- 채용공고 분석, 반도체·AI 지식 조사, 포트폴리오용 토이 프로젝트 기획을 에이전트 협업으로 수행
- 에이전트마다 OpenAI(ChatGPT) / Anthropic(Claude) / Google(Gemini) / 로컬(Ollama) 모델을 **설정 파일만 바꿔서** 교체
- 작성 → 검수 → (반려 시) 재작성 루프
- 에이전트 동작을 픽셀 교실로 시각화

**비목표 (MVP에서 하지 않음)**
- 채용 사이트 자동 크롤링 (공고는 텍스트 붙여넣기로 입력)
- 로그인/멀티 유저
- 클라우드 배포 (로컬 실행만)

## 3. 기술 스택

| 영역 | 선택 | 비고 |
|---|---|---|
| 언어 | Python 3.11+ / TypeScript | |
| 패키지 관리 | `uv` (백엔드), `npm` (프론트) | |
| 모델 호출 | **LiteLLM** (Python SDK) | 모든 LLM 호출은 반드시 `app/llm.py` 래퍼를 거친다 |
| 워크플로 | **LangGraph** | 상태 그래프, 조건부 분기, `interrupt`로 사람 승인 |
| 데이터 검증 | Pydantic v2 | 모든 LLM 출력은 Pydantic 스키마로 파싱 |
| 서버 | FastAPI + WebSocket | |
| 저장소 | SQLite | 실행 기록·이벤트·결과물 |
| 프론트 | Vite + TypeScript + Phaser | Phase 2는 도형만, Phase 3에서 스프라이트 |

> 라이브러리 API가 자주 바뀐다. 구현 전에 LiteLLM / LangGraph / Phaser의 **현재 공식 문서**를 확인하고 최신 안정 버전을 쓴다.

## 4. 디렉터리 구조 (제안)

```
raccoon-academy/
├─ CLAUDE.md
├─ docs/SPEC.md                 # 이 문서
├─ .env.example                 # API 키 템플릿 (실제 .env는 커밋 금지)
├─ config/
│  ├─ agents.yaml               # 에이전트 ↔ 모델 매핑
│  └─ profile.example.yaml      # 릴라씨 프로필 템플릿 (실제 profile.yaml은 커밋 금지)
├─ backend/
│  ├─ pyproject.toml
│  ├─ app/
│  │  ├─ main.py                # FastAPI 앱, 라우트, WebSocket
│  │  ├─ config.py              # 설정 로딩 (.env, agents.yaml, profile.yaml)
│  │  ├─ llm.py                 # LiteLLM 래퍼: 호출, 재시도, 비용 집계, JSON 파싱
│  │  ├─ events.py              # Event 스키마 + EventBus
│  │  ├─ schemas.py             # 에이전트 출력 Pydantic 모델
│  │  ├─ privacy.py             # 개인정보 마스킹
│  │  ├─ store.py               # SQLite 접근
│  │  └─ graph/
│  │     ├─ state.py            # 그래프 상태 정의
│  │     ├─ build.py            # 그래프 조립
│  │     └─ nodes/              # 에이전트별 노드
│  ├─ prompts/                  # 에이전트별 시스템 프롬프트 (.md)
│  └─ tests/
├─ frontend/                    # Vite + TS + Phaser
└─ notes/                       # 통과한 결과물 마크다운 (실행별 폴더)
```

## 5. 에이전트 정의

| id | 이름 | 하는 일 | 출력 스키마 | Phase |
|---|---|---|---|---|
| `principal` | 교장 너구리 | 요청을 과제로 쪼개 배정, 마지막에 결과 취합 | `TaskPlan` | 4 |
| `job_analyst` | 공고분석관 | 공고에서 필수역량·우대사항·키워드 추출, 프로필과 갭 비교 | `JobAnalysis` | **1** |
| `researcher` | 리서처 | 반도체·AI 개념 조사, 모든 주장에 출처 URL | `ResearchNote` | 4 |
| `planner` | 기획관 | 갭 기반 2~3주 토이 프로젝트 설계 | `ProjectPlan` | 4 |
| `reviewer` | 검수관 | 다른 에이전트 결과물 채점, 통과/반려 | `Review` | **1** |

### 공통 규칙
- 에이전트 = (시스템 프롬프트 파일) + (출력 스키마) + (`agents.yaml`의 모델 설정)
- 출력은 **반드시 JSON**으로 받고 Pydantic으로 검증. 파싱 실패 시 1회 재요청, 그래도 실패하면 `error` 이벤트
- `reviewer`는 검수 대상 작성자와 **다른 provider**의 모델이어야 한다. 설정 로딩 시 검사하고, 같으면 경고 로그

### 출력 스키마 (Pydantic 초안)

```python
class Gap(BaseModel):
    skill: str
    evidence: str            # 공고의 어느 문장 때문에 필요한지
    priority: Literal["high", "medium", "low"]

class JobAnalysis(BaseModel):
    company: str
    position: str
    must_have: list[str]
    nice_to_have: list[str]
    keywords: list[str]
    gaps: list[Gap]          # 프로필 대비 부족한 점

class Claim(BaseModel):
    text: str
    source_url: str          # 비어 있으면 검수관이 반려

class ResearchNote(BaseModel):
    topic: str
    summary: str
    claims: list[Claim]

class ProjectPlan(BaseModel):
    title: str
    closes_gaps: list[str]   # 어떤 갭을 메우는지
    dataset: str             # 이름 + URL + 라이선스
    steps: list[str]
    duration_weeks: int
    deliverables: list[str]
    interview_points: list[str]

class Issue(BaseModel):
    type: Literal["no_source", "exaggeration", "mismatch", "format", "other"]
    location: str
    comment: str

class Review(BaseModel):
    verdict: Literal["pass", "reject"]
    score: int               # 0~100
    issues: list[Issue]
    fix_instructions: str    # 반려 시 작성자에게 줄 메모

class TaskPlan(BaseModel):
    tasks: list[dict]        # {agent_id, instruction, depends_on[]} — Phase 4에서 구체화
```

### 프롬프트 작성 방침 (`backend/prompts/*.md`)
- 역할, 입력 형식, 출력 JSON 스키마, 금지사항을 명시
- `job_analyst`: 공고에 없는 요구사항을 만들어내지 말 것. 갭의 근거로 공고 문장을 인용
- `researcher`: 출처 없는 문장 금지. 모르면 모른다고 쓸 것
- `planner`: 공개 데이터셋과 개인이 2~3주에 끝낼 수 있는 범위만
- `reviewer`: 채점 기준 — ① 출처 유무 ② 과장 표현 ③ 공고·프로필과의 적합성 ④ 스키마 준수. 반려 시 `fix_instructions`는 구체적으로

## 6. 설정 파일

### `config/agents.yaml`
모델명은 LiteLLM 형식(`provider/model`)으로 적는다. 아래 `<...>`는 실제 사용 가능한 모델명으로 교체.

```yaml
defaults:
  temperature: 0.3
  max_tokens: 4000

agents:
  principal:   { model: "anthropic/<MODEL>" }
  job_analyst: { model: "openai/<MODEL>" }
  researcher:  { model: "gemini/<MODEL>" }
  planner:     { model: "openai/<MODEL>" }
  reviewer:    { model: "anthropic/<MODEL>" }

# 개발 중 무료 테스트용: 모든 에이전트를 로컬 모델로 덮어쓰기
dev_override:
  enabled: false
  model: "ollama/<MODEL>"

limits:
  max_review_retries: 2       # 반려 최대 횟수. 넘으면 사람에게 넘김
  run_budget_usd: 1.0         # 실행(run) 1회당 비용 한도
```

### `config/profile.example.yaml`
```yaml
name: "릴라"                  # 모델로 보낼 때는 마스킹됨
current_role: ""
years_of_experience: 0
skills: []
projects: []
target_roles: []              # 예: 반도체 데이터 분석, AI 엔지니어
target_companies: []
```

### `.env.example`
```
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GEMINI_API_KEY=
```

## 7. 워크플로 (LangGraph)

### 상태
```python
class AcademyState(TypedDict):
    run_id: str
    request: str                  # 릴라씨 요청 원문
    profile: dict                 # 마스킹된 프로필
    postings: list[str]           # 붙여넣은 공고 텍스트
    current_author: str           # 지금 검수 받는 작성자 agent_id
    drafts: dict[str, dict]       # agent_id -> 최신 결과물 (JSON)
    review: dict | None           # 최신 Review
    retry_count: int
    approved: list[dict]          # 통과한 결과물
    cost_usd: float
```

### Phase 1 그래프 (MVP)
```
START → job_analyst → reviewer ─┬─ pass ──────────────→ save_note → END
                         ↑      ├─ reject & retry < N ─→ job_analyst (fix_instructions 전달)
                         │      └─ reject & retry ≥ N ─→ human_review (interrupt) → save_note
```
- 공고가 여러 개면 공고마다 이 흐름을 **병렬**로 실행 (LangGraph의 병렬 분기 기능 사용)
- 비용이 `run_budget_usd`를 넘으면 즉시 중단하고 `error` 이벤트

### Phase 4 그래프 (전체)
```
START → principal(계획) → [job_analyst | researcher | planner] (의존관계에 따라 순차/병렬)
      → 각 결과마다 reviewer 루프 → human_approval(프로젝트 주제 확정) → principal(취합) → save_note → END
```

## 8. 이벤트 (시각화의 유일한 입력)

**원칙: 픽셀 교실은 이벤트가 올 때만 움직인다. 가짜 연출 금지.**

### 스키마
```python
class Event(BaseModel):
    id: str
    ts: datetime
    run_id: str
    agent: str                    # agent_id 또는 "system"
    action: Literal[
        "idle", "thinking", "searching", "writing",
        "handoff", "review_pass", "review_reject",
        "waiting_human", "error", "done",
    ]
    target: str | None = None     # handoff/review 대상 agent_id
    summary: str                  # 말풍선용 한 줄, 40자 이내, 한국어
    tokens: int | None = None
    cost_usd: float | None = None
```

### 발생 지점
- LLM 호출 직전 `thinking`, 직후 `writing` (또는 결과 종류에 맞게)
- 웹 검색 도구 호출 시 `searching`
- 결과를 다음 노드로 넘길 때 `handoff`
- 검수 결과 `review_pass` / `review_reject`
- 사람 승인 대기 `waiting_human`, 예외 `error`, 종료 `done`

### 흐름
`EventBus.emit(event)` → ① SQLite `events` 테이블에 저장 ② 해당 `run_id`의 WebSocket 구독자 전체에 전송

## 9. 백엔드 API

| 메서드 | 경로 | 설명 |
|---|---|---|
| POST | `/runs` | 실행 시작. body: `{request, postings[]}` → `{run_id}` |
| GET | `/runs/{run_id}` | 상태·결과 요약 |
| GET | `/runs/{run_id}/events` | 저장된 이벤트 전체 (다시보기용) |
| WS | `/ws/runs/{run_id}` | 실시간 이벤트 스트림 |
| POST | `/runs/{run_id}/approve` | 사람 승인/수정 입력 → 그래프 재개 |

## 10. 프론트엔드 — 픽셀 교실

### 배치
교무실(교장), 교관 책상 4개, 도서관 책장, 진행판 칠판, 릴라씨 사물함(결과 노트)

### 이벤트 → 동작 매핑
| action | 캐릭터 동작 |
|---|---|
| `idle` | 책상에서 꾸벅꾸벅 (Zzz) |
| `thinking` | 머리 위 "…" 말풍선 |
| `searching` | 책장으로 걸어가 책 뒤적임 |
| `writing` | 타자 치기 + `summary` 말풍선 |
| `handoff` | 서류 들고 `target` 책상으로 걸어감 |
| `review_pass` / `review_reject` | 초록 / 빨간 도장 |
| `waiting_human` | 칠판 앞에서 손 들고 대기 |
| `error` | 머리 위 땀방울 |
| `done` | 사물함에 서류 넣기 |

### 구현 규칙
- 캐릭터마다 **이벤트 큐**를 두고 애니메이션을 순서대로 재생 (각 동작 최소 표시 시간 보장)
- 캐릭터 옆에 연결된 모델 이름표 표시 (`agents.yaml`에서 읽음)
- 칠판에 현재 진행 단계, 누적 비용, 반려 횟수 표시
- 다시보기: `/runs/{id}/events`를 받아 같은 큐로 재생
- 에셋: Phase 2는 색깔 사각형 + 이름표. Phase 3에서 스프라이트시트로 교체 (라이선스 확인된 에셋만, 출처는 `frontend/ASSETS.md`에 기록)

## 11. 보안 · 비용 · 개인정보

- API 키는 `.env`에만. `.env`, `config/profile.yaml`, `notes/`는 `.gitignore`
- 프로필·이력서 텍스트는 모델에 보내기 전 `privacy.mask()`로 이름·이메일·전화번호 마스킹
- 모든 LLM 호출 비용을 LiteLLM 비용 계산으로 집계해 `cost_usd`에 누적, 한도 초과 시 중단
- 반려 루프는 `max_review_retries` 초과 금지

## 12. 테스트

- 실제 API를 부르지 않는 테스트가 기본: LiteLLM의 mock 응답 기능 또는 `llm.py` 의존성 주입으로 가짜 응답 사용
- 필수 테스트
  - 그래프 분기: pass → 저장 / reject → 재작성 / reject 한도 초과 → human_review
  - 스키마: 잘못된 JSON → 1회 재요청 → 실패 시 error 이벤트
  - 이벤트: 각 노드가 정해진 이벤트를 순서대로 발생시키는지
  - 비용 한도 초과 시 중단
  - 마스킹 함수
- 실제 API 호출 테스트는 `@pytest.mark.live`로 분리, 기본 실행에서 제외

## 13. 단계별 작업과 완료 조건

### Phase 0 — 뼈대
- [ ] 디렉터리 구조, `pyproject.toml`, `.env.example`, `.gitignore`, 설정 로더
- [ ] `llm.py`: LiteLLM 호출 래퍼 (재시도, 비용 집계, JSON 파싱)
- **완료 조건:** `uv run pytest` 통과, mock 응답으로 `llm.py` 호출 테스트 통과

### Phase 1 — 글자로만 2인 루프 ⭐ 가장 중요
- [ ] `job_analyst`, `reviewer` 프롬프트 + 스키마 + 노드
- [ ] Phase 1 그래프 (재작성 루프, 한도, human_review)
- [ ] EventBus (일단 콘솔 출력 + SQLite 저장)
- [ ] CLI: `uv run python -m app.cli --postings postings.txt` → `notes/<run_id>/` 에 마크다운 저장
- **완료 조건:** 실제 공고 1개로 실행했을 때 갭 분석 결과가 마크다운으로 저장되고, 일부러 나쁜 결과를 넣으면 반려 → 재작성이 동작함

### Phase 2 — 실시간 화면 연결 (도형만)
- [ ] FastAPI 라우트 + WebSocket
- [ ] 프론트: 색깔 사각형 캐릭터 + 이름표 + 말풍선, 이벤트 큐
- **완료 조건:** 브라우저에서 실행 시작 → 사각형이 이벤트에 맞춰 이동·말풍선 표시, 다시보기 동작

### Phase 3 — 픽셀 아트
- [ ] 타일맵 교실, 캐릭터 스프라이트, 동작 애니메이션 매핑 (§10 표)
- **완료 조건:** §10의 모든 action이 고유 애니메이션으로 표시됨

### Phase 4 — 교관 확장
- [ ] `principal`, `researcher`(웹 검색 도구 포함), `planner` 추가
- [ ] 전체 그래프, 프로젝트 주제 사람 승인
- [ ] 에이전트별 모델을 고르는 설정 화면
- **완료 조건:** "공고 3개 보고 프로젝트 짜줘" 한 번으로 분석 → 조사 → 기획 → 검수 → 승인 → 노트 저장까지 동작

### Phase 5 — 나중에
- 모의면접관 에이전트, 주간 성장 리포트

## 14. 미정 사항 (현재 기본값)

| 질문 | 기본값 |
|---|---|
| 반려 최대 횟수 | 2회, 넘으면 사람에게 |
| 실행 1회 비용 한도 | 1달러 |
| 공고 입력 방식 | 텍스트 붙여넣기 (자동 수집은 약관 확인 후) |
| 이력서 개인정보 | 이름·연락처 마스킹 후 전송 |
| 교관별 모델 | 작성 GPT · 검수 Claude · 조사 Gemini |
