# LLM Wiki Framework

중앙 볼트와 고정 운영 기준점을 받은 뒤, 자신의 프로젝트와 보관함을 추가하는 한국어 AI 보조 시작 틀입니다. 개인 주제·프로젝트·강의·논문·데이터셋은 제공하지 않습니다. 문서·양식·검사 도구는 새로 작성했으며 MIT 라이선스를 적용합니다.

```text
central-vault/       중앙: 개인 기준, 일기 원문, 등록부, 통합 리뷰
LLM-WIKI-LAB/       고정: FRAMEWORK.md, 운영 지침과 깨끗한 양식
projects/           비어 있음: 사용자가 프로젝트 볼트 추가
archives/           비어 있음: 사용자가 자료 보관 볼트 추가
reference-lab/      가상 연습과 대조 결과
tools/              읽기 전용 검사와 테스트
```

루트 `archives/`는 사용자 보관함이고, 중앙 `Archive/`는 중앙 자료실이며, `archived`는 종료 상태입니다. `reference-lab/`는 연습이고 시작 경로가 아닙니다. `git status`에 새 노트가 안 보이는 것은 `.gitignore`의 `*`가 의도한 기본 제외입니다.

## 시작

1. `git clone https://github.com/lee6147/LLM-Wiki-Framework.git`
2. 개인화하기 전에 `git remote remove origin`을 실행합니다. 개인 백업은 별도 비공개 저장소를 사용하세요. 기본 제외 규칙 때문에 새 개인 노트는 자동 Git 백업되지 않습니다.
3. Obsidian에서 central-vault/와 LLM-WIKI-LAB/을 각각 기존 폴더로 엽니다. 새 프로젝트·보관함도 생성한 폴더를 별도 볼트로 엽니다. 기기 설정은 각자 만듭니다.
4. AI는 저장소 루트에서 시작하고 AGENTS.md와 [고정 기준점](LLM-WIKI-LAB/FRAMEWORK.md)을 읽게 합니다. 대상 볼트에 필요한 권한을 직접 부여합니다.
5. 프로젝트가 필요하면 “프로젝트 이름과 ID는 제가 정하겠습니다. LAB의 project-vault 양식으로 만들고 등록 초안을 보여 주세요”라고 요청합니다. 보관함은 archive-vault 양식을 사용합니다. 초기에 등록된 프로젝트나 보관함은 없습니다.

프로젝트의 자료 → 근거 위키 → 질문 → 실행 → 리뷰 흐름, 중앙 일기 분류와 승인된 보고는 [운영 지침](central-vault/VAULT_WORKFLOW.md)을 따릅니다. LAB 전체를 프로젝트로 복사하지 않습니다. /ingest·/query·/lint·/log·/diary-route는 AI 보조 절차 이름이며 자동 명령·백그라운드 실행을 설치하지 않습니다.

## Gemini와 파일 접근

Gemini CLI의 프로젝트 설정은 Git 제외 파일도 검색하도록 하고, .geminiignore에서 인증정보·기기 상태를 별도로 제외합니다. 그래서 사용자가 지정한 개인 기록은 AI가 읽을 수 있지만 Git에는 자동 추가되지 않습니다. 다른 도구에도 같은 두 범위를 별도로 설정하세요. 저장소 밖 개인 볼트는 권한을 주지 않습니다. `/memory show`에서 GEMINI.md가 AGENTS.md를 가져왔는지 확인할 수 있습니다.

Obsidian, 파일 접근 가능한 AI, 검사에 필요한 Python 3.10+와 Git은 직접 설치합니다. 외부 서비스 로그인·그래프 실행기는 포함하지 않습니다.

## 검사와 공개

- `python tools/verify_vault.py`: 고정 LAB·등록 경로·유형·상태·링크·Daily 표식 검사
- `python -m unittest discover -s tools -v`: 정상/실패 사례 시험
- `python tools/verify_vault.py --public`: 공개 파일과 전체 Git 이력 검사. 개인화된 등록부는 공개 모드에서 실패합니다.

링크 검사는 공백·제목 없는 단순 인라인 상대 Markdown 파일 링크만 지원합니다. 위키링크·앵커와 AI의 의미 판단은 별도 점검합니다. [가상 연습](reference-lab/README.md), [공개 절차](docs/PUBLISHING.md), [검증 범위](docs/VERIFICATION.md)를 확인하세요.
