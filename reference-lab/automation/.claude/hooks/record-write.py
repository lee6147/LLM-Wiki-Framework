import json
from pathlib import Path
import sys


def main():
    event = json.load(sys.stdin.buffer)
    if event.get('hook_event_name') != 'PostToolUse':
        return
    tool = event.get('tool_name')
    if tool not in ('Write', 'Edit'):
        return

    root = Path(__file__).resolve().parents[2]
    note_path = Path('demo-out/wiki-note.md')
    note = root / note_path
    changed = event.get('tool_input', {}).get('file_path')
    if not changed or Path(changed).resolve() != note or not note.is_file():
        return

    marker = note.with_name('last-write.txt')
    if marker.resolve() == marker:
        marker.write_text(f'{tool} {note_path.as_posix()}\n', encoding='utf-8')


if __name__ == '__main__':
    main()
