"""Cadence checks for an empty public hub and injected clocks."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import check_cadence


ROOT = Path(__file__).resolve().parents[1]
WEEKLY = {
    "id": "weekly_review",
    "label": "주간 리뷰",
    "cadence_type": "weekly_weekday",
    "weekday": 6,
    "lead_days": 1,
    "grace_days": 0,
    "detector": {
        "kind": "iso_week_file",
        "dir": "Ark/기록-인사이트/Reviews",
        "pattern": r"^(?P<year>\d{4})-W(?P<week>\d{2})\.md$",
    },
    "template": "LLM-WIKI-LAB/_TEMPLATES_/notes/Weekly.md",
    "target_hint": "central-vault/Ark/기록-인사이트/Reviews/{period}.md",
}
MONTHLY = {
    "id": "monthly_review",
    "label": "월간 리뷰",
    "cadence_type": "monthly_after_end",
    "due_day": 1,
    "lead_days": 1,
    "grace_days": 2,
    "detector": {
        "kind": "year_month_file",
        "dir": "Ark/기록-인사이트/Reviews",
        "pattern": r"^(?P<year>\d{4})-(?P<month>\d{2})\.md$",
    },
    "template": "LLM-WIKI-LAB/_TEMPLATES_/notes/Monthly.md",
    "target_hint": "central-vault/Ark/기록-인사이트/Reviews/{period}.md",
}
LINT = {
    "id": "weekly_lint",
    "label": "주간 lint",
    "cadence_type": "weekly_weekday",
    "weekday": 6,
    "lead_days": 1,
    "grace_days": 0,
    "detector": {"kind": "archive_log_action", "file": "Archive/log.md", "action": "lint"},
    "template": "LLM-WIKI-LAB/.agents/skills/lint/SKILL.md",
    "target_hint": "central-vault/Archive/log.md",
}


def config(*routines):
    return {"schema_version": 1, "timezone": "Asia/Seoul", "utc_offset_hours": 9, "routines": list(routines)}


class CheckCadenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hub = Path(self.tmp.name)
        (self.hub / "Ark" / "기록-인사이트" / "Reviews").mkdir(parents=True)
        (self.hub / "Archive").mkdir()

    def write(self, relative, text):
        path = self.hub / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def item(self, report, routine_id):
        return next(item for item in report["items"] if item["id"] == routine_id)

    def test_empty_hub_stays_inactive_without_log(self):
        report = check_cadence.evaluate(self.hub, config(WEEKLY, MONTHLY, LINT), now="2026-12-04")
        self.assertEqual(report["summary_counts"], {"overdue": 0, "due_today": 0, "due_soon": 0, "ok": 3})
        self.assertEqual(self.item(report, "weekly_lint")["detail"], "첫 기록 전")
        self.assertEqual(report["hub"], "hub")

    def test_future_start_date_is_not_overdue(self):
        routine = dict(WEEKLY)
        routine["start_date"] = "2026-12-20"
        report = check_cadence.evaluate(self.hub, config(routine), now="2026-12-04")
        item = self.item(report, "weekly_review")
        self.assertEqual(item["status"], "ok")
        self.assertNotIn("activation", item["metadata"])

    def test_monday_still_shows_missed_previous_week(self):
        routine = dict(WEEKLY)
        routine["start_date"] = "2026-11-01"
        report = check_cadence.evaluate(self.hub, config(routine), now="2026-11-30")
        item = self.item(report, "weekly_review")
        self.assertEqual(item["status"], "overdue")
        self.assertEqual(item["target_period"], "2026-W48")

    def test_completed_current_week_keeps_prior_miss_visible(self):
        routine = dict(WEEKLY)
        routine["start_date"] = "2026-11-01"
        self.write("Ark/기록-인사이트/Reviews/2026-W49.md", "# week\n")
        report = check_cadence.evaluate(self.hub, config(routine), now="2026-11-30")
        item = self.item(report, "weekly_review")
        self.assertEqual(item["status"], "ok")
        self.assertEqual(item["metadata"]["prior_missed_period"], "2026-W48")

    def test_iso_week_53_file_counts(self):
        routine = dict(WEEKLY)
        routine["start_date"] = "2020-12-01"
        self.write("Ark/기록-인사이트/Reviews/2020-W53.md", "# week\n")
        report = check_cadence.evaluate(self.hub, config(routine), now="2021-01-02")
        item = self.item(report, "weekly_review")
        self.assertEqual(item["status"], "ok")
        self.assertEqual(item["last_done"], "2020-W53")

    def test_leap_february_due_date_and_grace(self):
        routine = dict(MONTHLY)
        routine["start_date"] = "2024-02-01"
        pending = check_cadence.evaluate(self.hub, config(routine), now="2024-02-29")
        self.assertEqual(self.item(pending, "monthly_review")["due_date"], "2024-03-01")
        self.assertEqual(self.item(pending, "monthly_review")["status"], "due_soon")
        overdue = check_cadence.evaluate(self.hub, config(routine), now="2024-03-04")
        self.assertEqual(self.item(overdue, "monthly_review")["status"], "overdue")
        self.assertEqual(self.item(overdue, "monthly_review")["target_period"], "2024-02")

    def test_code_fence_and_backup_names_are_ignored(self):
        routine = dict(LINT)
        routine["start_date"] = "2026-11-01"
        self.write(
            "Archive/log.md",
            "```\n## [2026-11-28] lint | example inside fence\n```\n\n## [2026-11-20] ingest | note\n",
        )
        self.write("Ark/기록-인사이트/Reviews/2026-W48.md.bak-aaaa", "# backup\n")
        report = check_cadence.evaluate(self.hub, config(routine, WEEKLY | {"start_date": "2026-11-01"}), now="2026-11-28")
        lint = self.item(report, "weekly_lint")
        self.assertEqual(lint["status"], "overdue")
        self.assertIsNone(lint["last_done"])
        self.assertEqual(lint["metadata"]["unlinted_ingests"], 1)
        weekly = dict(WEEKLY)
        weekly["start_date"] = "2026-11-01"
        weekly_report = check_cadence.evaluate(self.hub, config(weekly), now="2026-11-28")
        self.assertIsNone(self.item(weekly_report, "weekly_review")["last_done"])

    def test_cli_formats_now_and_exit_code(self):
        config_path = self.hub / "cadence.json"
        routine = dict(WEEKLY)
        routine["start_date"] = "2026-11-01"
        config_path.write_text(json.dumps(config(routine)), encoding="utf-8")
        script = Path(check_cadence.__file__)
        banner = subprocess.run(
            [sys.executable, str(script), "--hub", str(self.hub), "--config", str(config_path), "--now", "2026-11-30", "--format", "banner"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(banner.returncode, 0, banner.stderr)
        self.assertIn("OVERDUE 1", banner.stdout)
        urgent = subprocess.run(
            [sys.executable, str(script), "--hub", str(self.hub), "--config", str(config_path), "--now", "2026-11-30", "--exit-code"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(urgent.returncode, 2)
        table = subprocess.run(
            [sys.executable, str(script), "--hub", str(self.hub), "--config", str(config_path), "--now", "2026-11-30", "--format", "json"],
            capture_output=True, text=True, encoding="utf-8",
        )
        payload = json.loads(table.stdout)
        self.assertEqual(payload["items"][0]["target_period"], "2026-W48")
        self.assertNotIn("Users", table.stdout)

    def test_real_empty_framework_banner_exits_zero(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "check_cadence.py"), "--format", "banner", "--now", "2026-12-04"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("OVERDUE 0", proc.stdout)
        self.assertIn("OK 3", proc.stdout)
