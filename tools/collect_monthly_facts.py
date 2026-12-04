"""Read-only monthly fact collector for the public framework.

Calendar days, outputs, and Archive/log.md belong to the calendar month.
A weekly review belongs to the month that contains its Saturday. Boundary
days stay on their own lines so they are not added twice. Registry rows come
from tools.verify_vault.registry_entries.
"""
from __future__ import annotations

import argparse
import calendar
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
HUB = REPO_ROOT / "central-vault"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.verify_vault import registry_entries  # noqa: E402

MONTH_ARG_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
DAILY_FILENAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
WEEK_FILENAME_RE = re.compile(r"^(\d{4})-W(\d{2})\.md$")
FILENAME_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
BACKUP_FILE_RE = re.compile(r"\.bak(?:-|\.)", re.IGNORECASE)
FENCE_RE = re.compile(
    r"^ {0,3}(?:```|~~~)[^\n]*\n.*?(?:^ {0,3}(?:```|~~~)[ \t]*$|\Z)",
    re.MULTILINE | re.DOTALL,
)
HEADING_RE = re.compile(r"^(#{2,4})[ \t]+(.+?)\s*$")
LIST_ITEM_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+(.*)$")
ARCHIVE_LOG_HEADING_RE = re.compile(
    r"^## \[(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?\]\s+([a-z0-9-]+)\s*\|",
    re.MULTILINE | re.IGNORECASE,
)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def configure_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def make_tz(offset_hours: float = 9) -> timezone:
    name = "KST" if offset_hours == 9 else f"UTC{offset_hours:+g}"
    return timezone(timedelta(hours=offset_hours), name=name)


def mask_fenced_code(text: str) -> str:
    chars = list(text)
    for match in FENCE_RE.finditer(text):
        for idx in range(match.start(), match.end()):
            if chars[idx] not in "\n\r":
                chars[idx] = " "
    return "".join(chars)


def parse_now(now_value: str | date | datetime | None, tz: timezone) -> datetime:
    if now_value is None:
        return datetime.now(tz)
    if isinstance(now_value, datetime):
        return now_value.astimezone(tz) if now_value.tzinfo else now_value.replace(tzinfo=tz)
    if isinstance(now_value, date):
        return datetime(now_value.year, now_value.month, now_value.day, tzinfo=tz)
    raw = now_value.strip()
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        day = date.fromisoformat(raw)
        return datetime(day.year, day.month, day.day, tzinfo=tz)
    parsed = datetime.fromisoformat(raw)
    return parsed.astimezone(tz) if parsed.tzinfo else parsed.replace(tzinfo=tz)


def resolve_target_month(month_arg: str | None, now_value: datetime) -> tuple[int, int]:
    if month_arg is None:
        current = now_value.date()
        if current.month == 1:
            return current.year - 1, 12
        return current.year, current.month - 1
    if not isinstance(month_arg, str) or not MONTH_ARG_RE.fullmatch(month_arg):
        raise ValueError(f"Invalid month format (expected YYYY-MM): {month_arg!r}")
    year_text, month_text = month_arg.split("-")
    return int(year_text), int(month_text)


def _format_iso_week(year: int, week: int) -> str:
    return f"{year:04d}-W{week:02d}"


def compute_month_weeks(year: int, month: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    last_day = calendar.monthrange(year, month)[1]
    attributed_weeks = []
    attributed_keys = set()
    for day in range(1, last_day + 1):
        current = date(year, month, day)
        if current.weekday() != 5:
            continue
        iso_year, iso_week, _ = current.isocalendar()
        monday = date.fromisocalendar(iso_year, iso_week, 1)
        sunday = date.fromisocalendar(iso_year, iso_week, 7)
        attributed_keys.add((iso_year, iso_week))
        attributed_weeks.append(
            {
                "iso_week": _format_iso_week(iso_year, iso_week),
                "start_date": monday.isoformat(),
                "end_date": sunday.isoformat(),
                "saturday": current.isoformat(),
            }
        )
    boundary_days = []
    for day in range(1, last_day + 1):
        current = date(year, month, day)
        iso_year, iso_week, _ = current.isocalendar()
        if (iso_year, iso_week) in attributed_keys:
            continue
        saturday = date.fromisocalendar(iso_year, iso_week, 6)
        boundary_days.append(
            {
                "date": current.isoformat(),
                "iso_week": _format_iso_week(iso_year, iso_week),
                "week_saturday": saturday.isoformat(),
            }
        )
    return attributed_weeks, boundary_days


def _section_lines(text: str, titles: tuple[str, ...]) -> list[str]:
    cleaned = HTML_COMMENT_RE.sub("", mask_fenced_code(text))
    active = False
    level = 0
    lines = []
    for line in cleaned.splitlines():
        heading = HEADING_RE.match(line)
        if heading:
            current_level = len(heading.group(1))
            title = heading.group(2).strip()
            if any(name in title for name in titles):
                active = True
                level = current_level
            elif active and current_level <= level:
                active = False
            continue
        if not active:
            continue
        item = LIST_ITEM_RE.match(line.strip())
        if item and item.group(1).strip():
            lines.append(item.group(1).strip())
    return lines


def scan_central_dailies(hub: Path, year: int, month: int) -> dict[str, Any]:
    total_days = calendar.monthrange(year, month)[1]
    daily_dir = hub / "Ark" / "기록-인사이트" / "Daily"
    matched = []
    if daily_dir.is_dir():
        for entry in daily_dir.iterdir():
            if entry.is_symlink() or not entry.is_file():
                continue
            match = DAILY_FILENAME_RE.match(entry.name)
            if not match:
                continue
            try:
                current = date.fromisoformat(match.group(1))
            except ValueError:
                continue
            if (current.year, current.month) == (year, month):
                matched.append((current, entry))
    matched.sort(key=lambda pair: pair[0])
    recorded = {current for current, _ in matched}
    reflections = []
    next_steps = []
    for current, path in matched:
        text = path.read_text(encoding="utf-8-sig")
        human = _section_lines(text, ("짧은 회고",))
        steps = _section_lines(text, ("다음 한 걸음",))
        rel = path.relative_to(hub).as_posix()
        if human:
            reflections.append({"date": current.isoformat(), "rel_path": rel, "lines": human})
        if steps:
            next_steps.append({"date": current.isoformat(), "rel_path": rel, "lines": steps})
    return {
        "total_days_in_month": total_days,
        "recorded_days": len(recorded),
        "recorded_dates": [current.isoformat() for current, _ in matched],
        "missing_dates": [
            date(year, month, day).isoformat()
            for day in range(1, total_days + 1)
            if date(year, month, day) not in recorded
        ],
        "reflections": reflections,
        "next_steps": next_steps,
    }


def scan_weekly_reviews(hub: Path, weeks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    reviews = hub / "Ark" / "기록-인사이트" / "Reviews"
    rows = []
    for week in weeks:
        item = dict(week)
        path = reviews / f"{week['iso_week']}.md"
        item["exists"] = path.is_file() and not path.is_symlink()
        item["rel_path"] = path.relative_to(hub).as_posix() if item["exists"] else None
        rows.append(item)
    return rows


def _extract_filename_date(filename: str) -> date | None:
    for match in FILENAME_DATE_RE.finditer(filename):
        try:
            return date.fromisoformat(match.group(1))
        except ValueError:
            continue
    return None


def scan_outputs_dir(base_dir: Path, root: Path, year: int, month: int, tz: timezone) -> list[dict[str, Any]]:
    if not base_dir.is_dir():
        return []
    items = []
    for entry in base_dir.rglob("*"):
        if entry.is_symlink() or not entry.is_file():
            continue
        if entry.name == ".gitkeep" or entry.name.lower() == "readme.md" or BACKUP_FILE_RE.search(entry.name):
            continue
        parsed = _extract_filename_date(entry.name)
        if parsed is not None:
            file_date = parsed
            source = "filename"
        else:
            file_date = datetime.fromtimestamp(entry.stat().st_mtime, tz=tz).date()
            source = "mtime"
        if (file_date.year, file_date.month) != (year, month):
            continue
        try:
            rel_path = entry.relative_to(root).as_posix()
        except ValueError:
            continue
        items.append({"rel_path": rel_path, "date": file_date.isoformat(), "date_source": source})
    return _dedupe_outputs(items)


def _dedupe_outputs(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    result = []
    for item in sorted(items, key=lambda row: (row["date"], row["rel_path"].casefold())):
        key = item["rel_path"].casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def scan_archive_log(hub: Path, year: int, month: int) -> dict[str, Any]:
    log_path = hub / "Archive" / "log.md"
    if not log_path.is_file() or log_path.is_symlink():
        return {"total": 0, "counts_by_action": {}, "entries": []}
    masked = mask_fenced_code(log_path.read_text(encoding="utf-8-sig"))
    counts: dict[str, int] = {}
    entries = []
    for match in ARCHIVE_LOG_HEADING_RE.finditer(masked):
        try:
            entry_date = date.fromisoformat(match.group(1))
        except ValueError:
            continue
        if (entry_date.year, entry_date.month) != (year, month):
            continue
        action = match.group(3).lower()
        line_end = masked.find("\n", match.end())
        title = (masked[match.end():] if line_end == -1 else masked[match.end():line_end]).strip()
        counts[action] = counts.get(action, 0) + 1
        entries.append({"date": entry_date.isoformat(), "action": action, "title": title})
    return {"total": len(entries), "counts_by_action": dict(sorted(counts.items())), "entries": entries}


def _active_projects(repo_root: Path, hub: Path) -> list[tuple[str, Path, bool]]:
    registry = hub / "VAULT_REGISTRY.md"
    if not registry.is_file() or registry.is_symlink():
        return []
    projects_root = (repo_root / "projects").resolve()
    found = []
    for cells in registry_entries(registry.read_text(encoding="utf-8-sig")):
        if len(cells) != 5:
            continue
        project_id, kind, relative, state, _description = cells
        if kind != "project" or state != "active":
            continue
        relative_path = Path(relative)
        if relative_path.is_absolute():
            continue
        target = (hub / relative_path).resolve()
        try:
            target.relative_to(projects_root)
        except ValueError:
            continue
        if target.parent != projects_root:
            continue
        found.append((project_id, target, target.is_dir()))
    return found


def _output_dirs(project: Path) -> list[Path]:
    found = []
    seen = set()
    for name in ("outputs", "Outputs"):
        path = project / name
        if not path.is_dir():
            continue
        key = str(path.resolve()).casefold()
        if key in seen:
            continue
        seen.add(key)
        found.append(path)
    return found


def scan_projects(
    repo_root: Path,
    hub: Path,
    year: int,
    month: int,
    weeks: list[dict[str, Any]],
    tz: timezone,
) -> list[dict[str, Any]]:
    month_tag = f"{year:04d}-{month:02d}"
    week_names = {week["iso_week"] for week in weeks}
    results = []
    for project_id, root, exists in _active_projects(repo_root, hub):
        if not exists:
            results.append(
                {
                    "id": project_id,
                    "missing_vault": True,
                    "daily_files": [],
                    "weekly_files": [],
                    "monthly_file": None,
                    "outputs": [],
                    "has_evidence": False,
                }
            )
            continue
        daily_files = []
        daily_dir = root / "Calendar" / "Daily"
        if daily_dir.is_dir():
            for entry in sorted(daily_dir.iterdir(), key=lambda path: path.name):
                if entry.is_symlink() or not entry.is_file():
                    continue
                match = DAILY_FILENAME_RE.match(entry.name)
                if not match:
                    continue
                try:
                    current = date.fromisoformat(match.group(1))
                except ValueError:
                    continue
                if (current.year, current.month) == (year, month):
                    daily_files.append(entry.relative_to(repo_root).as_posix())
        weekly_files = []
        weekly_dir = root / "Calendar" / "Weekly"
        if weekly_dir.is_dir():
            for entry in sorted(weekly_dir.iterdir(), key=lambda path: path.name):
                if entry.is_symlink() or not entry.is_file():
                    continue
                match = WEEK_FILENAME_RE.match(entry.name)
                if match and _format_iso_week(int(match.group(1)), int(match.group(2))) in week_names:
                    weekly_files.append(entry.relative_to(repo_root).as_posix())
        monthly = root / "Calendar" / "Monthly" / f"{month_tag}.md"
        monthly_file = monthly.relative_to(repo_root).as_posix() if monthly.is_file() and not monthly.is_symlink() else None
        outputs = []
        for directory in _output_dirs(root):
            outputs.extend(scan_outputs_dir(directory, repo_root, year, month, tz))
        outputs = _dedupe_outputs(outputs)
        results.append(
            {
                "id": project_id,
                "missing_vault": False,
                "daily_files": daily_files,
                "weekly_files": weekly_files,
                "monthly_file": monthly_file,
                "outputs": outputs,
                "has_evidence": bool(daily_files or weekly_files or monthly_file or outputs),
            }
        )
    return results


def collect_monthly_facts(
    repo_root: Path = REPO_ROOT,
    hub: Path | None = None,
    month: str | None = None,
    now: str | date | datetime | None = None,
    offset_hours: float = 9,
) -> dict[str, Any]:
    tz = make_tz(offset_hours)
    now_dt = parse_now(now, tz)
    year, month_number = resolve_target_month(month, now_dt)
    vault = hub if hub is not None else repo_root / "central-vault"
    weeks, boundary = compute_month_weeks(year, month_number)
    dailies = scan_central_dailies(vault, year, month_number)
    weekly = scan_weekly_reviews(vault, weeks)
    recorded = set(dailies["recorded_dates"])
    for item in boundary:
        item["daily_exists"] = item["date"] in recorded
    return {
        "schema_version": 1,
        "timezone": "Asia/Seoul" if offset_hours == 9 else f"UTC{offset_hours:+g}",
        "month": f"{year:04d}-{month_number:02d}",
        "generated_at": now_dt.isoformat(timespec="seconds"),
        "daily_coverage": {
            "total_days_in_month": dailies["total_days_in_month"],
            "recorded_days": dailies["recorded_days"],
            "recorded_dates": dailies["recorded_dates"],
            "missing_dates": dailies["missing_dates"],
        },
        "reflections": dailies["reflections"],
        "next_steps": dailies["next_steps"],
        "weekly_reviews": weekly,
        "boundary_days": boundary,
        "central_outputs": scan_outputs_dir(vault / "Outputs", repo_root, year, month_number, tz),
        "archive_log": scan_archive_log(vault, year, month_number),
        "projects": scan_projects(repo_root, vault, year, month_number, weeks, tz),
    }


def render_markdown(facts: dict[str, Any]) -> str:
    coverage = facts["daily_coverage"]
    lines = [
        f"# {facts['month']} 월간 사실",
        "",
        "일간·산출물·원장은 달력 월 기준입니다. 주간 리뷰는 토요일이 속한 달에 귀속합니다.",
        "",
        f"- 일간 기록: {coverage['recorded_days']}/{coverage['total_days_in_month']}",
    ]
    if coverage["recorded_days"] == 0:
        lines.append("- 중앙 일간: 기록 없음")
    lines.extend(["", "## 주간 리뷰"])
    for week in facts["weekly_reviews"]:
        state = week["rel_path"] if week["exists"] else "기록 없음"
        lines.append(f"- {week['iso_week']} ({week['saturday']}): {state}")
    lines.extend(["", "## 월 경계 일간"])
    if not facts["boundary_days"]:
        lines.append("- 해당 없음")
    for item in facts["boundary_days"]:
        presence = "일간 있음" if item["daily_exists"] else "일간 없음"
        lines.append(f"- {item['date']} → {item['iso_week']} ({presence})")
    lines.extend(["", "## 중앙 산출물"])
    if not facts["central_outputs"]:
        lines.append("- 기록 없음")
    for item in facts["central_outputs"]:
        lines.append(f"- {item['rel_path']} ({item['date']}, {item['date_source']})")
    log = facts["archive_log"]
    lines.extend(["", "## 원장", f"- 항목 {log['total']}건"])
    if log["total"] == 0:
        lines.append("- 기록 없음")
    for action, count in log["counts_by_action"].items():
        lines.append(f"- {action}: {count}")
    lines.extend(["", "## 프로젝트"])
    if not facts["projects"]:
        lines.append("- 기록 없음")
    for project in facts["projects"]:
        if project["missing_vault"] or not project["has_evidence"]:
            lines.append(f"- {project['id']}: 기록 없음")
            continue
        lines.append(
            f"- {project['id']}: 일간 {len(project['daily_files'])} · 주간 {len(project['weekly_files'])} · "
            f"월간 {'있음' if project['monthly_file'] else '없음'} · 산출물 {len(project['outputs'])}"
        )
    lines.extend(["", "## 짧은 회고와 다음 한 걸음"])
    if not facts["reflections"] and not facts["next_steps"]:
        lines.append("- 기록 없음")
    for item in facts["reflections"]:
        lines.append(f"- {item['date']} 짧은 회고: " + " / ".join(item["lines"]))
    for item in facts["next_steps"]:
        lines.append(f"- {item['date']} 다음 한 걸음: " + " / ".join(item["lines"]))
    lines.append("")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect read-only monthly facts from central-vault and active projects.")
    parser.add_argument("--month", default=None, help="YYYY-MM. Default: previous month in the fixed offset clock.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--now", default=None, help="Override the clock. YYYY-MM-DD or ISO datetime.")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="Repository root. Default: this repository.")
    parser.add_argument("--hub", type=Path, default=None, help="Central vault. Default: <root>/central-vault.")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_utf8_console()
    args = build_arg_parser().parse_args(argv)
    try:
        facts = collect_monthly_facts(repo_root=args.root, hub=args.hub, month=args.month, now=args.now)
    except Exception as exc:
        print(f"[ERROR] collect_monthly_facts failed: {exc}", file=sys.stderr)
        return 1
    if args.format == "json":
        print(json.dumps(facts, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(facts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
