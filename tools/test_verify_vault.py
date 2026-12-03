"""Run with python -m unittest discover -s tools -v (standard library only)."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('verify_vault.py')


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=SCRIPT.parent.parent)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n| sample | project | `../projects/sample` | active | 예제 |\n')
        self.write('LLM-WIKI-LAB/FRAMEWORK.md', '# Operating framework\n')
        self.write('projects/sample/PROJECT.md', '- ID: `sample`\n- 상태: `active`\n')
        for p in ['Calendar/Daily', 'Calendar/Weekly', 'Calendar/Monthly', 'Action/Tasks', 'raw', 'wiki', 'outputs']:
            (self.root / 'projects/sample' / p).mkdir(parents=True)

    def write(self, path, text):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding='utf-8')

    def run_check(self, public=False):
        self.assertTrue(SCRIPT.is_file(), 'Verifier must exist before any fixture can pass')
        return subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root)] + (['--public'] if public else []), capture_output=True, text=True, encoding='utf-8')

    def test_valid_empty_vault(self):
        r = self.run_check()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_empty_registry_keeps_fixed_lab_checked(self):
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n')
        self.assertEqual(self.run_check().returncode, 0)
        self.write('LLM-WIKI-LAB/broken.md', '[missing](missing.md)')
        self.assertIn('broken-link', self.run_check().stdout)
        (self.root / 'LLM-WIKI-LAB/FRAMEWORK.md').unlink()
        self.assertIn('framework-missing', self.run_check().stdout)

    def test_archive_requires_no_project_calendar_or_tasks(self):
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n| collection | archive | `../archives/collection` | active | 예제 |\n')
        self.write('archives/collection/VAULT.md', '- ID: `collection`\n- 상태: `active`\n')
        for name in ['raw', 'wiki']:
            (self.root / 'archives/collection' / name).mkdir(parents=True)
        self.assertEqual(self.run_check().returncode, 0)

    def test_fixed_lab_cannot_be_registered_as_project(self):
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n| lab | project | `../LLM-WIKI-LAB` | active | wrong |\n')
        self.assertIn('registry-boundary', self.run_check().stdout)

    def test_missing_active_path_fails(self):
        shutil.rmtree(self.root / 'projects/sample')
        r = self.run_check()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('registry-path', r.stdout)

    def test_candidate_can_be_uncreated(self):
        path = self.root / 'central-vault/VAULT_REGISTRY.md'
        path.write_text(path.read_text(encoding='utf-8') + '| next | project | `../projects/next` | candidate | 예제 |\n', encoding='utf-8')
        self.assertEqual(self.run_check().returncode, 0)

    def test_registry_without_backticks_still_validates_missing_path(self):
        p = self.root / 'central-vault/VAULT_REGISTRY.md'
        p.write_text(p.read_text(encoding='utf-8').replace('`', ''), encoding='utf-8')
        shutil.rmtree(self.root / 'projects/sample')
        self.assertIn('registry-path', self.run_check().stdout)

    def test_registry_state_must_match_project(self):
        self.write('projects/sample/PROJECT.md', '- ID: `sample`\n- 상태: `archived`\n')
        self.assertIn('project-state-mismatch', self.run_check().stdout)

    def test_registry_escape_fails(self):
        path = self.root / 'central-vault/VAULT_REGISTRY.md'
        path.write_text(path.read_text(encoding='utf-8').replace('../projects/sample', '../../outside'), encoding='utf-8')
        self.assertIn('registry-boundary', self.run_check().stdout)

    def test_nested_project_path_rejected(self):
        p = self.root / 'central-vault/VAULT_REGISTRY.md'
        p.write_text(p.read_text(encoding='utf-8').replace('../projects/sample', '../projects/nested/sample'), encoding='utf-8')
        self.assertIn('registry-boundary', self.run_check().stdout)

    def test_linked_registry_is_rejected_before_read(self):
        p = self.root / 'central-vault/VAULT_REGISTRY.md'
        p.unlink()
        outside = self.root.parent / (self.root.name + '-outside.md')
        outside.write_text('not a registry', encoding='utf-8')
        self.addCleanup(outside.unlink)
        try:
            p.symlink_to(outside)
        except OSError:
            self.skipTest('File symlinks unavailable for this account')
        self.assertIn('registry-missing', self.run_check().stdout)

    def test_duplicate_diary_in_one_vault_fails(self):
        marker = '%%[diary:2026-01-01.md:sample]%%'
        self.write('projects/sample/Calendar/Daily/a.md', marker + '\n' + marker)
        self.assertIn('duplicate-marker', self.run_check().stdout)

    def test_matching_session_across_two_vaults_is_valid(self):
        marker = '%%[session:2026-01-01-1200-sample-work]%%'
        self.write('projects/sample/Calendar/Daily/a.md', marker + '\nbody\n%%[end]%%')
        self.write('central-vault/Ark/기록-인사이트/Daily/a.md', marker + '\nbody\n%%[end]%%')
        self.assertEqual(self.run_check().returncode, 0)

    def test_synced_session_requires_central_marker(self):
        marker = '%%[session:2026-01-01-1200-sample-work]%%'
        self.write('projects/sample/Calendar/Daily/a.md', marker + '\n[hub:synced]\nbody\n%%[end]%%')
        self.assertIn('hub-sync', self.run_check().stdout)
        self.write('central-vault/Ark/기록-인사이트/Daily/a.md', marker + '\nbody\n%%[end]%%')
        self.assertEqual(self.run_check().returncode, 0, self.run_check().stdout)

    def test_pending_session_can_omit_central_copy(self):
        marker = '%%[session:2026-01-01-1200-sample-work]%%'
        self.write('projects/sample/Calendar/Daily/a.md', marker + '\n[hub:pending]\nbody\n%%[end]%%')
        self.assertEqual(self.run_check().returncode, 0)

    def test_archived_and_archive_dailies_reject_markers(self):
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n| sample | project | `../projects/sample` | archived | 예제 |\n| shelf | archive | `../archives/shelf` | active | 예제 |\n')
        self.write('projects/sample/PROJECT.md', '- ID: `sample`\n- 상태: `archived`\n')
        self.write('archives/shelf/VAULT.md', '- ID: `shelf`\n- 상태: `active`\n')
        (self.root / 'archives/shelf/raw').mkdir(parents=True)
        (self.root / 'archives/shelf/wiki').mkdir(parents=True)
        marker = '%%[diary:2026-01-01.md:sample]%%\nnote\n%%[end]%%'
        self.write('projects/sample/Calendar/Daily/a.md', marker)
        self.assertIn('marker-route', self.run_check().stdout)
        self.write('projects/sample/Calendar/Daily/a.md', '')
        self.write('archives/shelf/Calendar/Daily/a.md', '%%[diary:2026-01-01.md:shelf]%%\nnote\n%%[end]%%')
        self.assertIn('marker-route', self.run_check().stdout)

    def test_marker_outside_daily_is_rejected(self):
        self.write('projects/sample/Calendar/Weekly/2026-W01.md', '%%[session:2026-01-01-1200-sample-work]%%\nnote\n%%[end]%%')
        self.assertIn('marker-route', self.run_check().stdout)

    def test_nested_or_incomplete_recording_block_fails(self):
        path = 'projects/sample/Calendar/Daily/a.md'
        self.write(path, '%%[diary:a.md:sample]%%\nold\n%%[session:other]%%\nother\n%%[end]%%')
        self.assertIn('marker-boundary', self.run_check().stdout)
        self.write(path, '%%[diary:a.md:sample]%%\npartial')
        self.assertIn('marker-boundary', self.run_check().stdout)

    def test_symlink_index_mode_rejected_without_following_target(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\nREADME.md\n')
        self.write('README.md', 'elsewhere.md\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        sha = subprocess.check_output(['git', 'rev-parse', ':README.md'], cwd=self.root).decode().strip()
        subprocess.run(['git', 'update-index', '--cacheinfo', '120000,' + sha + ',README.md'], cwd=self.root, check=True)
        self.assertIn('index-file-mode', self.run_check(True).stdout)

    def test_broken_link_fails(self):
        self.write('projects/sample/wiki/test.md', '[source](missing.md)')
        self.assertIn('broken-link', self.run_check().stdout)

    def test_valid_task_states_and_invalid_state(self):
        for state in ['todo', 'doing', 'done', 'paused']:
            self.write('projects/sample/Action/Tasks/task.md', '---\ntype: task\nstatus: ' + state + '\n---\n')
            self.assertEqual(self.run_check().returncode, 0)
        self.write('projects/sample/Action/Tasks/task.md', '---\ntype: task\nstatus: mystery\n---\n')
        self.assertIn('task-state', self.run_check().stdout)

    def test_public_gate_rejects_unreviewed_files(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\n')
        self.write('personal-code.py', 'print(1)\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        r = self.run_check(True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('unreviewed-file', r.stdout)

    def test_public_gate_rejects_secret_in_old_commit(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\nREADME.md\n')
        self.write('README.md', 'github_' + 'pat_' + 'x' * 40)
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@users.noreply.github.com', 'commit', '-qm', 'fixture'], cwd=self.root, check=True)
        self.write('README.md', '# Clean now\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        r = self.run_check(True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('history-secret', r.stdout)

    def test_public_gate_accepts_clean_text_and_rejects_home_path(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n')
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\nREADME.md\n')
        self.write('README.md', '# Clean starter\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        self.assertEqual(self.run_check(True).returncode, 0)
        self.write('README.md', '/' + 'home' + '/person/private.md')
        self.assertIn('worktree-private-path', self.run_check(True).stdout)

    def test_public_gate_rejects_personalized_registry(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        self.assertIn('public-registry-not-empty', self.run_check(True).stdout)

    def test_staged_personal_registry_cannot_hide_behind_clean_worktree(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n')
        self.assertIn('policy-drift', self.run_check(True).stdout)

    def test_annotated_tag_metadata_secret_rejected(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        identity = ['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@users.noreply.github.com']
        subprocess.run(identity + ['commit', '-qm', 'fixture'], cwd=self.root, check=True)
        subprocess.run(identity + ['tag', '-a', 'example', '-m', 'github_' + 'pat_' + 'x' * 40], cwd=self.root, check=True)
        self.assertIn('tag-secret', self.run_check(True).stdout)

    def test_historical_personal_registry_rejected_after_cleanup(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@users.noreply.github.com', 'commit', '-qm', 'fixture'], cwd=self.root, check=True)
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        self.assertIn('history-registry-not-empty', self.run_check(True).stdout)

    def test_legacy_sha_file_cannot_bypass_history_allowlist(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('central-vault/VAULT_REGISTRY.md', '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n')
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\ntools/LEGACY_COMMITS.txt\n')
        self.write('retired-private.md', 'Fictional old personal record')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@users.noreply.github.com', 'commit', '-qm', 'fixture'], cwd=self.root, check=True)
        sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=self.root).decode().strip()
        subprocess.run(['git', 'rm', '-q', 'retired-private.md'], cwd=self.root, check=True)
        self.write('tools/LEGACY_COMMITS.txt', sha + '\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        self.assertIn('history-unreviewed-file', self.run_check(True).stdout)

    def test_registry_at_another_path_is_checked_in_history(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        empty = '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n'
        self.write('central-vault/VAULT_REGISTRY.md', empty)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\nretired/VAULT_REGISTRY.md\n')
        self.write('retired/VAULT_REGISTRY.md', empty + '| personal | project | `../projects/personal` | active | fictional |\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@users.noreply.github.com', 'commit', '-qm', 'fixture'], cwd=self.root, check=True)
        self.write('retired/VAULT_REGISTRY.md', empty)
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        self.assertIn('history-registry-not-empty', self.run_check(True).stdout)

    def test_registry_at_another_path_is_checked_in_index(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        empty = '| ID | 유형 | 볼트 경로 | 상태 | 설명 |\n| --- | --- | --- | --- | --- |\n'
        self.write('central-vault/VAULT_REGISTRY.md', empty)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\nretired/VAULT_REGISTRY.md\n')
        self.write('retired/VAULT_REGISTRY.md', empty + '| personal | project | `../projects/personal` | active | fictional |\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        self.write('retired/VAULT_REGISTRY.md', empty)
        self.assertIn('index-registry-not-empty', self.run_check(True).stdout)

    def test_claude_search_and_git_visibility_are_separate(self):
        import json
        source = SCRIPT.parent.parent
        config = json.loads((source / '.claude/settings.json').read_text(encoding='utf-8'))
        self.assertFalse(config['respectGitignore'])
        deny = set(config['permissions']['deny'])
        for rule in ['Read(**/.env)', 'Read(**/.env.*)', 'Read(**/*.pem)', 'Read(**/*.key)', 'Read(**/.obsidian/**)', 'Read(**/.git/**)']:
            self.assertIn(rule, deny)
        self.assertFalse(any('projects/' in rule for rule in deny))

    def test_gemini_search_and_git_visibility_are_separate(self):
        import json
        source = SCRIPT.parent.parent
        config = json.loads((source / '.gemini/settings.json').read_text(encoding='utf-8'))
        self.assertFalse(config['context']['fileFiltering']['respectGitIgnore'])
        self.assertTrue(config['context']['fileFiltering']['respectGeminiIgnore'])
        self.assertNotIn('projects/', (source / '.geminiignore').read_text(encoding='utf-8'))

    def test_deleted_plain_private_file_in_history_is_rejected(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\n')
        self.write('private-diary.md', 'Fictional private ordinary text')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@users.noreply.github.com', 'commit', '-qm', 'fixture'], cwd=self.root, check=True)
        subprocess.run(['git', 'rm', '-q', 'private-diary.md'], cwd=self.root, check=True)
        self.assertIn('history-unreviewed-file', self.run_check(True).stdout)

    def test_public_gate_rejects_unquoted_credentials(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\nREADME.md\n')
        for value in ['api_' + 'key = ' + 'a' * 24, 'AK' + 'IA' + 'A' * 16, 'xo' + 'xb-' + '1' * 24, 'AI' + 'za' + 'a' * 35]:
            self.write('README.md', value)
            subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
            self.assertIn('index-secret', self.run_check(True).stdout)

    def test_public_gate_rejects_manifest_drift(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('tools/PUBLIC_FILES.txt', 'tools/PUBLIC_FILES.txt\nLLM-WIKI-LAB/FRAMEWORK.md\ncentral-vault/VAULT_REGISTRY.md\nprojects/sample/PROJECT.md\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        p = self.root / 'tools/PUBLIC_FILES.txt'
        p.write_text(p.read_text(encoding='utf-8') + 'extra.md\n', encoding='utf-8')
        self.assertIn('policy-drift', self.run_check(True).stdout)

    def test_default_ignore_blocks_new_private_files_including_second_project(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        shutil.copyfile(SCRIPT.parent.parent / '.gitignore', self.root / '.gitignore')
        paths = [
            'central-vault/Ark/기록-인사이트/일기-원본/2026-01-01.md',
            'central-vault/Ark/기록-인사이트/Daily/2026-01-01.md',
            'central-vault/Ark/기록-인사이트/Reviews/2026-W01.md',
            'central-vault/Archive/raw/아티클/private.md',
            'central-vault/Archive/wiki/private.md',
            'projects/sample/Calendar/Daily/private.md',
            'projects/sample/Calendar/Weekly/private.md',
            'projects/sample/Calendar/Monthly/private.md',
            'projects/sample/Action/Tasks/private.md',
            'projects/sample/Clippings/private.py',
            'reading/Calendar/Daily/private.md',
            'personal-code.py',
        ]
        for path in paths:
            self.write(path, 'fictional private content')
            result = subprocess.run(['git', 'check-ignore', '-q', '--', path], cwd=self.root)
            self.assertEqual(result.returncode, 0, path)
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        staged = subprocess.check_output(['git', 'ls-files', '-z'], cwd=self.root).decode('utf-8').split('\0')
        self.assertTrue(set(paths).isdisjoint(staged))


if __name__ == '__main__':
    unittest.main()
