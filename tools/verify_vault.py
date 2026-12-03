"""Read-only structural checks; --public also checks index, worktree and all Git history."""
from pathlib import Path
import argparse
import re
import subprocess
from urllib.parse import unquote, urlsplit

TASK_STATES = {'todo', 'doing', 'done', 'paused'}
PROJECT_STATES = {'candidate', 'active', 'archived'}
MARKER = re.compile(r'%%\[(?:(?P<kind>diary|session):(?P<label>[^\]\n]+)|end)\]%%')
SECRET = re.compile(r'(?:gh[pousr]_|github_pat_|sk-(?:proj-)?)[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:api_key|access_token|password|secret_key)\s*[:=]\s*[\"\x27]?[A-Za-z0-9_+/=.-]{12,}|(?:AKIA|ASIA)[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{20,}|AIza[A-Za-z0-9_-]{35}', re.I)
PRIVATE_PATH = re.compile(r'[A-Z]:[\\/]Users[\\/]|[/](?:Users|home)[/][^/\s]+[/]', re.I)


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.PIPE)


def registry_entries(text):
    for line in text.splitlines():
        if not line.strip().startswith('|'):
            continue
        cells = [x.strip().strip('`') for x in line.strip().strip('|').split('|')]
        if cells == ['ID', '유형', '볼트 경로', '상태', '설명'] or all(re.fullmatch(r':?-+:?', c) for c in cells):
            continue
        yield cells


def verify(root, public=False):
    errors = []

    def fail(kind, path):
        errors.append(f'{kind}: {path}')

    def inside(path):
        return path.resolve().is_relative_to(root)

    def safe_file(path):
        return inside(path) and not path.is_symlink() and path.is_file()

    hub = root / 'central-vault'
    lab = root / 'LLM-WIKI-LAB'
    if not safe_file(lab / 'FRAMEWORK.md'):
        fail('framework-missing', 'LLM-WIKI-LAB/FRAMEWORK.md')
    if (lab / 'PROJECT.md').exists():
        fail('framework-project', 'LLM-WIKI-LAB is a fixed operating reference')
    registry = hub / 'VAULT_REGISTRY.md'
    projects = []
    registry_rows = 0
    if not safe_file(registry):
        fail('registry-missing', 'central-vault/VAULT_REGISTRY.md')
    else:
        ids = set()
        paths = set()
        for cells in registry_entries(registry.read_text(encoding='utf-8')):
            if len(cells) != 5:
                fail('registry-row', 'expected five columns')
                continue
            pid, kind, relative, state, _ = cells
            registry_rows += 1
            target = hub / relative
            if pid in ids or target.resolve() in paths:
                fail('registry-duplicate', pid)
            ids.add(pid)
            paths.add(target.resolve())
            if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', pid):
                fail('registry-id', pid)
            if state not in PROJECT_STATES:
                fail('project-state', pid)
            if kind not in {'project', 'archive'}:
                fail('vault-kind', pid)
                continue
            parent = root / ('projects' if kind == 'project' else 'archives')
            if Path(relative).is_absolute() or not inside(target) or target.resolve().parent != parent:
                fail('registry-boundary', pid)
                continue
            if state == 'candidate' and not target.exists():
                continue
            if not target.is_dir():
                fail('registry-path', pid)
                continue
            projects.append((target, kind, state))
            required = ('Calendar/Daily', 'Calendar/Weekly', 'Calendar/Monthly', 'Action/Tasks', 'raw', 'wiki', 'outputs') if kind == 'project' else ('raw', 'wiki')
            for directory in required:
                if not (target / directory).is_dir():
                    fail('project-layout', f'{pid}/{directory}')
            project = target / ('PROJECT.md' if kind == 'project' else 'VAULT.md')
            if not safe_file(project) or f'- ID: `{pid}`' not in project.read_text(encoding='utf-8'):
                fail('project-id', pid)
            if safe_file(project) and f'- 상태: `{state}`' not in project.read_text(encoding='utf-8'):
                fail('project-state-mismatch', pid)

    central_sessions = set()
    for vault, role, vault_state in [(hub, 'central', None), (lab, 'lab', None), *projects]:
        markers = set()
        for path in vault.rglob('*'):
            if path.is_symlink():
                fail('symlink', path.relative_to(root))
                continue
            if not path.is_file() or path.suffix != '.md':
                continue
            if not inside(path):
                fail('file-boundary', path.name)
                continue
            rel = path.relative_to(vault)
            if path.name == 'VAULT_WORKFLOW.md' or any(x in rel.parts for x in ('_TEMPLATES_', '.agents', '.obsidian', '일기-원본')):
                continue
            text = path.read_text(encoding='utf-8')
            text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
            project_daily = role == 'project' and vault_state == 'active' and rel.parts[:2] == ('Calendar', 'Daily')
            central_daily = role == 'central' and rel.parts[:3] == ('Ark', '기록-인사이트', 'Daily')
            open_marker = None
            block_at = None
            for match in MARKER.finditer(text):
                if match.group('kind'):
                    if open_marker:
                        fail('marker-boundary', path.relative_to(root))
                    open_marker = f"%%[{match.group('kind')}:{match.group('label')}]%%"
                    block_at = match.end()
                    if open_marker in markers:
                        fail('duplicate-marker', path.relative_to(root))
                    markers.add(open_marker)
                    allowed = (project_daily or (central_daily and match.group('kind') == 'session'))
                    if not allowed:
                        fail('marker-route', path.relative_to(root))
                    elif central_daily:
                        central_sessions.add(open_marker)
                else:
                    if not open_marker:
                        fail('marker-boundary', path.relative_to(root))
                    elif project_daily and '[hub:synced]' in text[block_at:match.start()] and open_marker not in central_sessions:
                        fail('hub-sync', path.relative_to(root))
                    open_marker = None
            if open_marker:
                fail('marker-boundary', path.relative_to(root))
            if rel.parts[:2] in [('Action', 'Tasks'), ('Lab', 'Tasks')]:
                match = re.search(r'\A---\r?\n(.*?)\r?\n---', text, re.S)
                state = re.search(r'^status:\s*(\S+)\s*$', match[1], re.M) if match else None
                if not state or state[1] not in TASK_STATES:
                    fail('task-state', path.relative_to(root))
            for link in re.findall(r'(?<!!)\[[^\]]*\]\(([^\s)]+)\)', text):
                parsed = urlsplit(link)
                if parsed.scheme or not parsed.path:
                    continue
                target = path.parent / unquote(parsed.path)
                if not inside(target) or not target.exists():
                    fail('broken-link', path.relative_to(root))

    if public:
        if registry_rows:
            fail('public-registry-not-empty', 'Personal vault registrations must not be published')
        manifest = root / 'tools/PUBLIC_FILES.txt'
        if not safe_file(manifest):
            fail('manifest-missing', 'tools/PUBLIC_FILES.txt')
        else:
            allowed = set(manifest.read_text(encoding='utf-8').splitlines())
            policies = ['tools/PUBLIC_FILES.txt', '.gitignore', '.gitattributes', '.claude/settings.json', '.geminiignore', '.gemini/settings.json', 'central-vault/VAULT_REGISTRY.md']
            for policy in policies:
                path = root / policy
                if path.exists() and not safe_file(path):
                    fail('policy-boundary', policy)
                elif path.is_file() and path.read_bytes().replace(b'\r\n', b'\n') != git(root, 'show', ':' + policy).replace(b'\r\n', b'\n'):
                    fail('policy-drift', policy)
            tracked = set(git(root, 'ls-files', '-z').decode('utf-8').strip('\0').split('\0')) - {''}
            for entry in git(root, 'ls-files', '--stage', '-z').decode('utf-8').strip('\0').split('\0'):
                if entry and not entry.startswith('100644 '):
                    fail('index-file-mode', entry.split('\t', 1)[-1])
            for rel in sorted(tracked - allowed):
                fail('unreviewed-file', rel)
            for rel in sorted(allowed - tracked):
                fail('unstaged-public-file', rel)
            for rel in sorted(tracked):
                path = root / rel
                if not inside(path) or path.is_symlink() or not path.is_file():
                    fail('public-file-boundary', rel)
                    continue
                for label, data in [('worktree', path.read_bytes()), ('index', git(root, 'show', ':' + rel))]:
                    check_content(data, label, rel, fail)
                    if Path(rel).name.casefold() == 'vault_registry.md' and list(registry_entries(data.decode('utf-8'))):
                        fail(label + '-registry-not-empty', rel)
            refs = git(root, 'rev-list', '--all').strip()
            if refs:
                for commit in refs.decode('ascii').splitlines():
                    for entry in git(root, 'ls-tree', '-rz', commit).decode('utf-8').strip('\0').split('\0'):
                        info, rel = entry.split('\t', 1)
                        if rel not in allowed:
                            fail('history-unreviewed-file', commit + ':' + rel)
                        if not info.startswith('100644 blob '):
                            fail('history-file-mode', commit + ':' + rel)
                        if Path(rel).name.casefold() == 'vault_registry.md' and list(registry_entries(git(root, 'show', commit + ':' + rel).decode('utf-8'))):
                            fail('history-registry-not-empty', commit + ':' + rel)
                for line in git(root, 'rev-list', '--objects', '--all').decode('utf-8').splitlines():
                    sha = line.split(' ', 1)[0]
                    object_type = git(root, 'cat-file', '-t', sha).strip()
                    if object_type == b'blob':
                        check_content(git(root, 'cat-file', 'blob', sha), 'history', sha, fail)
                    elif object_type == b'tag':
                        check_content(git(root, 'cat-file', 'tag', sha), 'tag', sha, fail)
                check_content(git(root, 'log', '--all', '--format=%B%n%an <%ae>%n%cn <%ce>'), 'metadata', 'commits', fail)
                check_content(git(root, 'for-each-ref', '--format=%(refname)'), 'metadata', 'refs', fail)
    return errors


def check_content(data, location, name, fail):
    if data.startswith((b'%PDF', b'PK\x03\x04')) or b'\0' in data:
        fail(location + '-binary', name)
        return
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        fail(location + '-encoding', name)
        return
    if SECRET.search(text):
        fail(location + '-secret', name)
    if PRIVATE_PATH.search(text):
        fail(location + '-private-path', name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--public', action='store_true')
    args = parser.parse_args()
    try:
        errors = verify(args.root.resolve(), args.public)
    except (OSError, UnicodeError, subprocess.CalledProcessError, ValueError) as exc:
        print('FAIL: verification could not finish (' + type(exc).__name__ + ')')
        return 1
    for error in errors:
        print('FAIL:', error)
    if not errors:
        print('PASS: structural checks' + ('; index, worktree and reachable Git history checks' if args.public else ''))
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
