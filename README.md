# LLM Wiki Framework

중앙 볼트(`central-vault/`)와 고정 운영 기준점(`LLM-WIKI-LAB/`)을 받은 뒤, 자신의 프로젝트(`projects/`)와 자료 보관함(`archives/`)을 추가해 운영하는 **한국어 AI 보조 지식 관리 시작 틀**입니다.

파일 접근 가능한 AI가 같은 운영 규칙을 읽고 자료 정리·질의·기록을 돕도록 구성했습니다. 도구별 진입 문서는 다음과 같습니다.

| 사용 도구 | 진입 문서 | 읽을 운영 규칙 |
| --- | --- | --- |
| Codex 등 `AGENTS.md`를 사용하는 도구 | [AGENTS.md](AGENTS.md) | 공통 규칙 본문 → LAB 기준 → 대상 볼트 지침 |
| Claude Code | [CLAUDE.md](CLAUDE.md) | `@AGENTS.md`로 같은 공통 규칙 참조 |
| Gemini CLI | [GEMINI.md](GEMINI.md) | `@AGENTS.md`로 같은 공통 규칙 참조 |

다른 AI에도 `AGENTS.md`를 먼저 읽도록 요청할 수 있습니다. 실제 파일 읽기·쓰기 권한과 지침 로딩 여부는 사용 도구에서 확인합니다. Claude Code·Gemini CLI용 파일 접근 설정 예시는 [5절](#5-ai-파일-접근과-git-공개-범위)에 설명합니다.

- 개인 주제·프로젝트·강의 원본·논문·데이터셋은 제공하지 않습니다.
- 자체 문서·양식·예제·검증 도구에는 저장소의 MIT 라이선스를 적용합니다. 함께 제공하는 Obsidian 스킬은 [별도 저작권 표시와 MIT 라이선스](reference-lab/obsidian-skills/LICENSE)를 따릅니다.
- `/ingest`, `/query`, `/lint`, `/log`, `/diary-route`는 **AI 보조 절차 이름**이며 자동 명령이나 백그라운드 실행기를 설치하지 않습니다. 모든 볼트 간 전달은 사용자 확인 후 진행합니다.
- 주간·월간 마감과 월간 사실 집계는 `python tools/check_cadence.py`, `python tools/collect_monthly_facts.py`로 읽기만 합니다. 노트를 수정하거나 작업 스케줄러를 설치하지 않습니다.
- [스킬·훅·MCP 실습](reference-lab/automation/README.md)은 가상 자료로 위키 노트를 만들고, Claude Code 저장 훅과 시간 MCP를 확인하는 별도 예제입니다.

---

## 1. 한눈에 보는 구조

처음 보시는 분은 **"중앙 1개 + 기준점 1개 + 내가 추가하는 볼트들"**로 이해하시면 됩니다.

```mermaid
flowchart TB
    LAB["LLM-WIKI-LAB/<br/>규칙 · 양식 창고"]
    HUB["central-vault/<br/>일기 · 등록부 · 통합 리뷰"]
    PROJ["projects/&lt;이름&gt;/<br/>진행 중인 프로젝트"]
    ARCH["archives/&lt;이름&gt;/<br/>단순 자료 보관함"]

    LAB -.->|양식 복사| PROJ
    LAB -.->|양식 복사| ARCH
    HUB <-->|/diary-route<br/>/log| PROJ
```

- **`central-vault/` (중앙 허브)**: 내 기준, 일기 원문, 어떤 프로젝트가 있는지 적는 등록부(`VAULT_REGISTRY.md`), 전체 통합 리뷰가 모이는 곳입니다.
- **`LLM-WIKI-LAB/` (고정 기준점)**: 운영 원칙(`FRAMEWORK.md`), AI 보조 절차 5종, 새 볼트를 찍어내는 깨끗한 양식(`_TEMPLATES_/`)이 들어 있습니다. 프로젝트처럼 쓰지 않고 그대로 둡니다.
- **`projects/` (내 프로젝트 공간)**: 비어 있는 상태로 시작합니다. 실제 진행할 프로젝트마다 양식을 복사해 독립 볼트로 추가합니다. `active` 상태 프로젝트만 중앙과 일기 발췌·세션 보고를 주고받습니다.
- **`archives/` (내 자료 보관 공간)**: 비어 있는 상태로 시작합니다. 일정·태스크 없이 자료만 모아두고 근거 위키를 만드는 보관함입니다. 자동 업무 배분은 하지 않습니다.

### 헷갈리기 쉬운 용어 구분

| 구분 | 위치 / 값 | 역할 |
| --- | --- | --- |
| **사용자 보관함** | `archives/` (루트) | 사용자가 추가하는 독립 자료 보관 볼트 (`archive-vault` 양식) |
| **중앙 자료실** | `central-vault/Archive/` | 중앙 볼트 내부의 공용 `raw/` → `wiki/` 자료실 |
| **종료 상태** | `archived` (등록부 상태값) | 종료 후 보존 중인 볼트 (자동 일기 발췌·로그 대상 제외) |
| **가상 연습** | `reference-lab/` | 흐름을 따라 해보며 대조하는 연습 공간 (실제 시작 경로가 아님) |

---

## 2. 디렉토리 구조 (사용 흐름순)

폴더가 많아 보이지만, 실제 사용 흐름은 **① 중앙에 기록 → ② LAB 양식으로 프로젝트/보관함 추가 → ③ 도구로 안전 검사와 리뷰 마감 확인** 순서로 단순합니다.

```text
LLM-Wiki-Framework/
│
├── [진입점 & 보안 설정]
│   ├── AGENTS.md                         ← Codex 등의 진입점이자 공통 운영 규칙
│   ├── CLAUDE.md                         ← Claude Code 진입점 (@AGENTS.md 참조)
│   ├── GEMINI.md                         ← Gemini CLI 진입점 (@AGENTS.md 참조)
│   ├── .gitignore                        ← 새 개인 노트를 기본 제외('*')해 Git 유출 방지
│   ├── .claude/settings.json             ← Claude Code용 파일 탐색·민감 파일 읽기 차단 설정
│   └── .gemini/settings.json, .geminiignore  ← Gemini CLI용 파일 읽기 범위 설정
│
├── [① 내 중심: central-vault/]           ← 매일 일기를 쓰고 전체 현황을 보는 중앙 허브
│   ├── VAULT_REGISTRY.md                 ← 내가 만든 프로젝트·보관함 목록표 (초기 비어 있음)
│   ├── VAULT_WORKFLOW.md                 ← 발췌·보고·정정·리뷰 상세 운영 규칙 정본
│   ├── 0_Me/                             ← 나의 기준·원칙 (명시적 요청 없이 AI 수정 금지)
│   ├── Welcome/                          ← 일단 던져두는 미분류 입력함
│   ├── Ark/
│   │   ├── Blocks/                       ← 내 생각·원자 지식 조각
│   │   └── 기록-인사이트/
│   │       ├── 일기-원본/                 ← 일기 전문을 손대지 않고 그대로 보관 (YYYY-MM-DD.md)
│   │       ├── Daily/                    ← 프로젝트에서 승인되어 올라온 세션 보고 누적
│   │       └── Reviews/                  ← 통합 주간·월간 리뷰 (주간 파일은 토요일 귀속)
│   ├── Archive/
│   │   ├── raw/ → wiki/                  ← 중앙 공용 원자료 보존 및 근거 위키
│   └── Outputs/                          ← 내가 확인한 최종 산출물
│
├── [② 규칙과 양식: LLM-WIKI-LAB/]        ← 수정하지 않고 참조·복사만 하는 고정 기준점
│   ├── FRAMEWORK.md                      ← 전체 구조와 유지 원칙 정본
│   ├── .agents/skills/                   ← AI 보조 절차 5종 (ingest, query, lint, log, diary-route)
│   └── _TEMPLATES_/
│       ├── project-vault/                ← 새 프로젝트 만들 때 복사하는 뼈대
│       ├── archive-vault/                ← 새 보관함 만들 때 복사하는 뼈대
│       └── notes/                        ← Daily, Weekly, Monthly, Task, Source, Wiki, Integrated-Review
│
├── [③ 내가 채워 넣는 공간]                ← 초기에는 .gitkeep만 들어 있음
│   ├── projects/                         ← projects/<내-프로젝트>/ (Calendar, Action/Tasks, raw, wiki, outputs)
│   └── archives/                         ← archives/<내-보관함>/ (raw, wiki만 유지)
│
└── [④ 연습 · 문서 · 안전장치]
    ├── reference-lab/                    ← 가상 예제로 흐름을 미리 대조해 보는 연습실
    ├── docs/                             ← 운영 경계 · 배포 구조 · 공개 절차 · 검증 범위 안내
    └── tools/                            ← 읽기 전용 검사·주기 점검·월간 집계 (verify_vault.py, check_cadence.py, collect_monthly_facts.py, cadence.json)
```

---

## 3. 핵심 워크플로우

### 3.1 중앙 ↔ active 프로젝트 양방향 흐름 (`/diary-route` · `/log`)

모든 볼트 경계 이동은 **초안 제안 → 사용자 승인 → 기록 → 재확인** 단계를 거칩니다.

```mermaid
sequenceDiagram
    actor User as 사용자
    participant Hub as central-vault
    participant AI as AI
    participant Proj as projects

    Note over User,Proj: ① /diary-route
    User->>Hub: 일기 원문 보존
    AI->>Hub: 등록부 확인
    AI->>User: 업무 사실만 제안
    User->>AI: 발췌 승인
    AI->>Proj: Daily에 diary 기록

    Note over User,Proj: ② /log
    AI->>Proj: 작업 요약 제안
    User->>AI: 보고 승인
    AI->>Proj: session · pending
    AI->>Hub: 같은 session 기록
    AI->>Hub: 반영 확인
    AI->>Proj: pending을 synced로
```

### 3.2 지식 축적 · 질의 · 점검 루프 (`/ingest` · `/query` · `/lint`)

```mermaid
flowchart TB
    RAW["raw/<br/>원자료 보존"]
    WIKI["wiki/<br/>INDEX · log"]
    ANS["/query 답변<br/>출처 · 확신 수준"]
    CHECK["/lint 진단<br/>링크 · 중복 · 모순"]
    REV["리뷰<br/>Tasks · Calendar"]

    RAW -->|/ingest| WIKI
    WIKI --> ANS
    WIKI --> CHECK
    CHECK -.->|선택만 수정| WIKI
    WIKI -.->|기록 근거| REV
```

### 3.3 볼트 유형과 수명주기

| 유형 | 위치 | 필수 구조 | 상태 흐름 | 자동 `/diary-route` · `/log` · 통합 리뷰 |
| --- | --- | --- | --- | --- |
| `project` | `projects/<이름>/` | `PROJECT.md`, `Calendar/{Daily,Weekly,Monthly}`, `Action/Tasks`, `raw`, `wiki`, `outputs` | `candidate` → `active` → `archived` | **`active` 상태만 적용** (`candidate`·`archived` 제외) |
| `archive` | `archives/<이름>/` | `VAULT.md`, `raw`, `wiki` | `candidate` → `active` → `archived` | **적용 안 함** (사용자가 지정한 자료 작업만 수행) |

### 3.4 AI 보조 절차 5종

| 절차 | 주요 역할 | 대상 범위 |
| --- | --- | --- |
| `/ingest` | 원자료(`raw/`)를 보존한 채 근거 위키(`wiki/`)·`INDEX`·`log.md` 갱신 | 중앙, `active` 프로젝트, 지정 보관함 |
| `/query` | `INDEX` → `wiki` → `raw` 순으로 근거 확인 후 출처·확신 수준 명시 | 중앙, 프로젝트, 보관함 |
| `/lint` | 끊긴 링크·출처·중복·모순·등록부와 볼트 구조를 읽기 전용으로 진단 | 저장소 전체 |
| `/diary-route` | 중앙 일기 원문을 보존하고 승인된 업무 사실만 발췌 전달 | 중앙 → `active` 프로젝트 |
| `/log` | 프로젝트 작업·산출물을 2~3줄로 압축해 프로젝트·중앙에 동기화 기록 | `active` 프로젝트 → 중앙 |

### 3.5 주간·월간 리뷰 마감

중앙 주간 리뷰는 `central-vault/Ark/기록-인사이트/Reviews/YYYY-Www.md`, 월간 리뷰는 같은 폴더의 `YYYY-MM.md`입니다. 양식은 `LLM-WIKI-LAB/_TEMPLATES_/notes/Weekly.md`와 `Monthly.md`입니다.

- 일간 노트, 산출물, `Archive/log.md`는 달력 월(`YYYY-MM-01`부터 말일)에 넣습니다. 주간 리뷰는 그 주 **토요일**이 들어 있는 달에 넣습니다. 토요일이 다른 달에 있는 날짜는 월간 양식의 경계 줄에만 적고, 주간 합계와 다시 더하지 않습니다.
- 마감 확인은 읽기 전용 `python tools/check_cadence.py`입니다. 기본 루틴은 중앙 주간 리뷰, 중앙 월간 리뷰, 주간 lint 세 가지이며 규칙은 `tools/cadence.json`에 있습니다. `start_date`가 없고 해당 기록이 아직 없으면 기한 초과로 세지 않습니다. 첫 기록이 생긴 뒤부터, 또는 `start_date`를 적은 뒤부터 마감을 계산합니다.
- 월간 리뷰를 쓰기 전에 `python tools/collect_monthly_facts.py`로 일간·주간·산출물·원장·active 프로젝트 기록을 읽습니다. `--month`를 생략하면 고정 시계 기준 전달입니다. 테마, 한 문장, 잘한 점과 아쉬운 점, 다음 달 우선순위는 스크립트가 채우지 않습니다.
- 일상적인 월간 근거는 `Monthly.md`에 적습니다. `Integrated-Review.md`는 분기나 공식 마일스톤을 같은 기준으로 볼 때 씁니다.
- 프로젝트 볼트의 주간·월간 파일은 사실 목록에만 나옵니다. 기한 초과 판정에는 넣지 않습니다.

---

## 4. 시작하기

1. **저장소 복제**
   ```bash
   git clone https://github.com/lee6147/LLM-Wiki-Framework.git
   cd LLM-Wiki-Framework
   ```
2. **원격 연결 분리 (개인용 복사본만)**

   복제한 폴더에서, 개인 노트나 자료를 추가하기 전에 실행하세요. 이 공개 저장소에 변경사항을 푸시할 작업용 복제본이라면 이 단계를 건너뛰세요.

   ```bash
   git remote remove origin
   ```
   - 개인 백업은 별도 비공개 저장소를 사용하세요.
   - `git status`에 새 노트가 안 보이는 것은 `.gitignore`의 `*`가 의도한 기본 제외입니다. 새 개인 노트는 자동 Git 백업되지 않습니다.
3. **Obsidian에서 볼트 열기**
   - `central-vault/`와 `LLM-WIKI-LAB/`을 각각 기존 폴더로 엽니다.
   - 새 프로젝트·보관함도 생성한 폴더를 각각 별도 볼트로 엽니다. 기기 설정은 각자 만듭니다.
4. **AI 진입점 지정**
   - 저장소 루트에서 사용하는 AI의 진입 문서(`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`)를 읽게 합니다. 세 진입 문서는 `AGENTS.md`의 공통 운영 규칙으로 연결됩니다.
   - 공통 규칙에 따라 [고정 기준점](LLM-WIKI-LAB/FRAMEWORK.md)과 대상 볼트의 `AGENTS.md`를 읽게 합니다.
   - 대상 볼트에 필요한 권한을 직접 부여합니다.
5. **첫 프로젝트 또는 보관함 만들기**
   - 초기에 등록된 프로젝트나 보관함은 없습니다. LAB 전체를 프로젝트로 복사하지 않습니다.
   - 프로젝트 생성 예시:
     > "프로젝트 이름과 ID는 제가 정하겠습니다. LAB의 `project-vault` 양식으로 만들고 등록 초안을 보여 주세요."
   - 보관함은 `archive-vault` 양식을 사용합니다.
   - 영상 클리핑은 [web-clipper 양식](LLM-WIKI-LAB/_TEMPLATES_/web-clipper/README.md)을 복사합니다. 주제 값은 비어 있으며 각자 채웁니다.
   - 실제 자료를 넣기 전에 [가상 연습](reference-lab/README.md)으로 전체 흐름을 따라 해볼 수 있습니다.

6. **리뷰 마감 확인**
   - 기록이 생기기 전에는 주기 점검이 기한 초과를 내지 않습니다.
   ```bash
   python tools/check_cadence.py --format banner
   python tools/collect_monthly_facts.py --format markdown
   ```
   - 특정 달은 `--month 2026-11`처럼 `YYYY-MM`을 실제 값으로 바꿉니다. `YYYY-MM` 글자 그대로는 오류입니다.

볼트 구조가 어긋났다면 AI에게 “이 볼트를 LAB 기준으로 점검하고, 영향받는 경로와 수정안을 먼저 보여 주세요”라고 요청하세요. AI는 [LAB 구조 점검 기준](LLM-WIKI-LAB/FRAMEWORK.md#구조-점검-기준)과 [중앙 재정렬 절차](central-vault/VAULT_WORKFLOW.md#구조-설계와-재정렬)를 따릅니다.

---

## 5. AI 파일 접근과 Git 공개 범위

이 저장소는 **"AI가 개인 노트를 읽는 범위"**와 **"Git에 공개·추적되는 범위"**를 별도로 관리합니다.

모든 AI 도구에서 작업 대상 폴더의 읽기·쓰기 권한을 확인합니다. `CLAUDE.md`·`AGENTS.md`·`GEMINI.md`는 작업 규칙을 전달하며, 파일 접근 권한은 도구에서 설정합니다.

| 계층 | 설정 파일 | 동작 방식 |
| --- | --- | --- |
| **Git 추적/공개 범위** | `.gitignore`, `tools/PUBLIC_FILES.txt` | `*`로 새 개인 노트를 기본 제외하고, 검토된 공개 파일만 화이트리스트로 추적 |
| **Claude Code 읽기 범위** | `.claude/settings.json` | `respectGitignore: false`로 개인 기록 탐색을 허용하되, `permissions.deny`로 인증정보(`.env`, `*.key`, `*.pem`)와 기기 상태(`.obsidian/`, `.git/`) 읽기를 차단 |
| **Gemini CLI 읽기 범위** | `.gemini/settings.json`, `.geminiignore` | `respectGitIgnore: false`로 개인 기록을 읽을 수 있게 하되, `.geminiignore`에서 인증정보(`.env`, `*.key`, `*.pem`)와 기기 상태(`.obsidian/`, `.git/`)를 별도 제외 |

### 도구별 설정 예시 확인

위 표의 Claude Code·Gemini CLI 설정은 함께 제공하는 도구별 설정 예시입니다. Codex·Cursor 등 다른 AI 도구에서도 사용 도구의 파일 접근 설정과 공통 지침이 실제로 반영됐는지 확인합니다.

- 다른 AI 도구에도 같은 두 범위를 별도로 설정하세요. 저장소 밖 개인 볼트는 권한을 주지 않습니다.
- Gemini CLI에서는 `/memory show`로 `GEMINI.md`가 `AGENTS.md`를 가져왔는지 확인할 수 있습니다.
- Obsidian, 파일 접근 가능한 AI, 검사에 필요한 Python 3.10+와 Git은 직접 설치합니다. 외부 서비스 로그인·그래프 실행기는 포함하지 않습니다.

---

## 6. 검사와 공개

```bash
# 1. 고정 LAB · 등록 경로 · 유형 · 상태 · 링크 · Daily 표식 검사
python tools/verify_vault.py

# 2. 정상/실패 사례 시험
python -m unittest discover -s tools -v

# 3. 공개 파일과 전체 Git 이력 검사 (개인화된 등록부는 공개 모드에서 실패합니다)
python tools/verify_vault.py --public

# 4. 빈 중앙 볼트의 주기 점검과 월간 사실 집계 (읽기 전용, 평소 확인과 동일)
python tools/check_cadence.py --format banner
python tools/collect_monthly_facts.py --format markdown
```

- 링크 검사는 공백·제목 없는 단순 인라인 상대 Markdown 파일 링크만 지원합니다.
- 위키링크·앵커와 AI의 의미 판단은 별도 점검합니다.

---

## 7. 참고 문서

- [고정 기준점 · FRAMEWORK.md](LLM-WIKI-LAB/FRAMEWORK.md)
- [중앙 운영 지침 · VAULT_WORKFLOW.md](central-vault/VAULT_WORKFLOW.md)
- [운영 경계 · OPERATING_RULES.md](docs/OPERATING_RULES.md)
- [배포 구조 · STRUCTURE_PARITY.md](docs/STRUCTURE_PARITY.md)
- [가상 연습 · reference-lab/README.md](reference-lab/README.md)
- [공개 절차 · PUBLISHING.md](docs/PUBLISHING.md)
- [검증 범위 · VERIFICATION.md](docs/VERIFICATION.md)
