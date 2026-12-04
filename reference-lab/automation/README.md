# 스킬·훅·MCP 실습

가상의 도서관 관찰을 위키 노트로 정리합니다. 스킬이 메모를 읽고 노트를 작성하면 Claude Code의 훅이 저장 표식을 남깁니다. 이어서 시간 MCP에 연결해 도구 호출 결과를 확인합니다.

## 준비

Git으로 클론한 저장소의 루트에서 `reference-lab/automation/` 전체를 저장소 밖의 **새 폴더**로 복사합니다. 숨김 파일인 `.claude/`와 `.mcp.json`도 함께 옮겨야 합니다.

```powershell
Copy-Item -LiteralPath 'reference-lab/automation' -Destination '../llm-wiki-practice' -Recurse
Set-Location '../llm-wiki-practice'
```

macOS나 Linux에서는 `cp -R reference-lab/automation ../llm-wiki-practice`로 복사한 뒤 `cd ../llm-wiki-practice`를 실행합니다.

터미널에서 `claude --version`과 `python --version`을 확인합니다. 훅은 최신 Claude Code와 Python 3.10 이상을 기준으로 합니다. Python 명령이 `python3`인 환경에서는 복사본의 `.claude/settings.json`에서 `command`를 `python3`으로 바꿉니다.

## 1. 스킬과 저장 훅

1. 실습 폴더에서 `claude`를 실행합니다. 폴더 신뢰를 요청하면 [훅 코드](.claude/hooks/record-write.py)와 [설정](.claude/settings.json)을 읽고 신뢰 여부를 선택합니다.
2. `/lab-wiki-note`를 호출합니다. 스킬이 [가상 관찰 메모](observation.md)를 읽고 `demo-out/wiki-note.md`를 작성합니다.
3. 위키 노트에서 두 명이 반납함 위치를 물었다는 사실, 추가로 확인할 질문, 원자료 링크를 찾아봅니다.
4. `demo-out/last-write.txt`를 열어 `Write demo-out/wiki-note.md` 또는 `Edit demo-out/wiki-note.md`가 있는지 확인합니다. 파일은 실습 훅이 마지막 저장 작업과 실습 파일명으로 갱신합니다. 표식이 없다면 `/hooks`에서 `PostToolUse`가 등록됐는지, Claude가 `Write` 또는 `Edit`를 사용했는지 확인합니다.

다른 AI에서는 [스킬 파일](.claude/skills/lab-wiki-note/SKILL.md)을 읽고 따르라고 요청할 수 있습니다. Codex·Antigravity가 스킬을 자동으로 찾게 하려면 실습 복사본의 `.agents/skills/lab-wiki-note/SKILL.md`에 같은 파일을 복사합니다. 저장 표식은 Claude Code 훅에서 생성됩니다.

## 2. 시간 MCP 설치와 호출

1. [uv 설치 안내](https://docs.astral.sh/uv/getting-started/installation/)를 따라 설치하고 새 터미널에서 `uvx --version`을 확인합니다.
2. 실습 폴더에서 Claude Code를 다시 시작합니다. [프로젝트 MCP 설정](.mcp.json)을 확인하고 `wiki-demo-time` 연결을 승인합니다. 첫 실행 때 `uvx`가 지정 버전을 다운로드하므로 인터넷 연결이 필요합니다.
3. Claude Code의 `/mcp`에서 `wiki-demo-time` 연결 상태를 확인합니다. 연결이 실패하면 터미널에서 `uvx mcp-server-time==2026.11.27`을 실행해 시작 오류를 확인한 뒤 Ctrl+C로 종료합니다.
4. “`wiki-demo-time`의 `get_current_time` 도구로 `Asia/Seoul`의 현재 시간을 조회하고 도구 결과를 보여주세요”라고 요청합니다. 성공하면 도구 결과에 `timezone`과 UTC 오프셋을 포함한 `datetime`이 표시됩니다. 이 MCP에는 외부 계정 연결이나 API 키가 필요 없습니다.

Codex에서는 실습 폴더를 신뢰한 뒤 아래 설정을 그 폴더의 `.codex/config.toml`에 추가합니다. Codex를 다시 열고 `/mcp`에서 확인한 후 같은 요청을 보냅니다.

```toml
[mcp_servers.wiki-demo-time]
command = "uvx"
args = ["mcp-server-time==2026.11.27"]
```

Antigravity CLI에서는 실습 복사본의 `.mcp.json` 내용을 `.agents/mcp_config.json`에 복사합니다. `/mcp`에서 활성화하거나 연결을 확인한 후 같은 요청을 보냅니다. 앱·IDE의 등록 메뉴는 공식 안내에서 확인할 수 있습니다. [Antigravity MCP](https://antigravity.google/docs/mcp)

설정 참고 문서입니다. [Claude Code 훅](https://code.claude.com/docs/en/hooks) · [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) · [시간 MCP](https://github.com/modelcontextprotocol/servers/tree/main/src/time)
