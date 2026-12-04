"""Monthly fact collection against a temporary repository, not a personal vault."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import collect_monthly_facts


ROOT = Path(__file__).resolve().parents[1]
REGISTRY = """# 등록부

| ID | 유형 | 볼트 경로 | 상태 | 설명 |
| --- | --- | --- | --- | --- |
| sample | project | `../projects/sample` | active | 예제 |
| waiting | project | `../projects/waiting` | candidate | 대기 |
| shelf | archive | `../archives/shelf` | active | 보관 |
| outside | project | `../../outside` | active | 경계 밖 |
"""


class CollectMonthlyFactsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.hub = self.root / "central-vault"
        (self.hub / "Ark" / "기록-인사이트" / "Daily").mkdir(parents=True)
        (self.hub / "Ark" / "기록-인사이트" / "Reviews").mkdir(parents=True)
        (self.hub / "Outputs").mkdir(parents=True)
        (self.hub / "Archive").mkdir()
        (self.root / "projects" / "sample" / "Calendar" / "Daily").mkdir(parents=True)
        (self.root / "projects" / "sample" / "Calendar" / "Weekly").mkdir(parents=True)
        (self.root / "projects" / "sample" / "Calendar" / "Monthly").mkdir(parents=True)
        (self.root / "projects" / "sample" / "outputs").mkdir(parents=True)
        (self.hub / "VAULT_REGISTRY.md").write_text(REGISTRY, encoding="utf-8")

    def test_empty_month_mentions_missing_records(self):
        facts = collect_monthly_facts.collect_monthly_facts(self.root, self.hub, month="2026-11", now="2026-12-04")
        self.assertEqual(facts["daily_coverage"]["recorded_days"], 0)
        self.assertEqual(facts["archive_log"]["total"], 0)
        text = collect_monthly_facts.render_markdown(facts)
        self.assertIn("기록 없음", text)
        self.assertIn("0/30", text)

    def test_november_2026_boundary_days(self):
        weeks, boundary = collect_monthly_facts.compute_month_weeks(2026, 11)
        self.assertEqual([week["iso_week"] for week in weeks], ["2026-W45", "2026-W46", "2026-W47", "2026-W48"])
        by_date = {item["date"]: item["iso_week"] for item in boundary}
        self.assertEqual(by_date["2026-11-01"], "2026-W44")
        self.assertEqual(by_date["2026-11-30"], "2026-W49")
        self.assertNotIn("2026-11-28", by_date)

    def test_only_active_project_inside_projects_is_scanned(self):
        (self.root / "projects" / "sample" / "Calendar" / "Daily" / "2026-11-02.md").write_text("# day\n", encoding="utf-8")
        (self.root / "projects" / "sample" / "Calendar" / "Weekly" / "2026-W45.md").write_text("# week\n", encoding="utf-8")
        (self.root / "projects" / "sample" / "outputs" / "2026-11-02-note.md").write_text("note\n", encoding="utf-8")
        (self.root / "outside").mkdir()
        facts = collect_monthly_facts.collect_monthly_facts(self.root, self.hub, month="2026-11", now="2026-12-04")
        self.assertEqual([project["id"] for project in facts["projects"]], ["sample"])
        project = facts["projects"][0]
        self.assertEqual(len(project["daily_files"]), 1)
        self.assertEqual(project["weekly_files"], ["projects/sample/Calendar/Weekly/2026-W45.md"])
        self.assertEqual(project["outputs"][0]["rel_path"], "projects/sample/outputs/2026-11-02-note.md")
        self.assertNotIn("outside", json.dumps(facts))

    def test_output_paths_dedupe_by_case(self):
        items = collect_monthly_facts._dedupe_outputs(
            [
                {"rel_path": "projects/sample/outputs/Note.md", "date": "2026-11-02", "date_source": "filename"},
                {"rel_path": "projects/sample/Outputs/note.md", "date": "2026-11-02", "date_source": "filename"},
            ]
        )
        self.assertEqual(len(items), 1)

    def test_daily_sections_stay_separate_and_fenced_log_is_ignored(self):
        daily = self.hub / "Ark" / "기록-인사이트" / "Daily" / "2026-11-02.md"
        daily.write_text(
            "## 다음 한 걸음\n\n- 색인 확인\n\n## 짧은 회고\n\n- 범위만 적음\n",
            encoding="utf-8",
        )
        (self.hub / "Archive" / "log.md").write_text(
            "```\n## [2026-11-02] lint | fenced\n```\n\n## [2026-11-02] ingest | visible\n",
            encoding="utf-8",
        )
        facts = collect_monthly_facts.collect_monthly_facts(self.root, self.hub, month="2026-11", now="2026-12-04")
        self.assertEqual(facts["next_steps"][0]["lines"], ["색인 확인"])
        self.assertEqual(facts["reflections"][0]["lines"], ["범위만 적음"])
        self.assertEqual(facts["archive_log"]["counts_by_action"], {"ingest": 1})
        self.assertEqual(facts["boundary_days"][0]["daily_exists"], False)

    def test_cli_rejects_bad_month_and_reads_empty_framework(self):
        script = Path(collect_monthly_facts.__file__)
        bad = subprocess.run(
            [sys.executable, str(script), "--month", "2026-13", "--root", str(self.root)],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(bad.returncode, 1)
        live = subprocess.run(
            [sys.executable, "-m", "tools.collect_monthly_facts", "--month", "2026-11", "--format", "markdown", "--now", "2026-12-04"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(live.returncode, 0, live.stderr)
        self.assertIn("기록 없음", live.stdout)
        self.assertNotIn("Users", live.stdout)

    def test_script_entrypoint_matches_module(self):
        script = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "collect_monthly_facts.py"), "--month", "2026-11", "--format", "json", "--now", "2026-12-04"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        module = subprocess.run(
            [sys.executable, "-m", "tools.collect_monthly_facts", "--month", "2026-11", "--format", "json", "--now", "2026-12-04"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(script.returncode, 0, script.stderr)
        self.assertEqual(module.returncode, 0, module.stderr)
        self.assertEqual(json.loads(script.stdout)["month"], json.loads(module.stdout)["month"])
