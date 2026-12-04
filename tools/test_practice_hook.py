import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'reference-lab/automation/.claude/hooks/record-write.py'


class PracticeHookTest(unittest.TestCase):
    def test_records_only_the_demo_note_write(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            lab = Path(temp) / '한글 실습 볼트'
            hook = lab / '.claude/hooks/record-write.py'
            hook.parent.mkdir(parents=True)
            self.assertTrue(SCRIPT.is_file(), 'the practice hook must be shipped')
            shutil.copyfile(SCRIPT, hook)
            note = lab / 'demo-out/wiki-note.md'
            note.parent.mkdir()
            note.write_text('demo', encoding='utf-8')
            marker = note.with_name('last-write.txt')

            for event, tool, path, expected in [
                ('PostToolUse', 'Edit', lab / 'raw.md', False),
                ('PostToolUse', 'Bash', note, False),
                ('PreToolUse', 'Write', note, False),
                ('PostToolUse', 'Write', note, True),
                ('PostToolUse', 'Edit', note, True),
            ]:
                with self.subTest(event=event, tool=tool, path=path):
                    payload = json.dumps({
                        'hook_event_name': event,
                        'tool_name': tool,
                        'tool_input': {'file_path': str(path), 'content': 'sample text'},
                    }, ensure_ascii=False).encode('utf-8')
                    result = subprocess.run(
                        [sys.executable, str(hook)], input=payload,
                        cwd=temp, capture_output=True, check=True,
                        env=os.environ | {'PYTHONIOENCODING': 'cp949'},
                    )
                    self.assertEqual(result.stdout, b'')
                    self.assertEqual(marker.exists(), expected)
                    if expected:
                        self.assertEqual(
                            marker.read_text(encoding='utf-8'),
                            f'{tool} demo-out/wiki-note.md\n',
                        )
