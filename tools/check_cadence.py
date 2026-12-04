"""Read-only cadence check for the public framework hub.

The default clock is a fixed UTC offset from tools/cadence.json so the tool
runs on Python 3.12 without tzdata. Paths are relative to the repository.
A routine with no start_date stays inactive until its first evidence file.
"""
from __future__ import annotations

import argparse
import calendar
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
HUB = REPO_ROOT / "central-vault"
DEFAULT_CONFIG = Path(__file__).resolve().parent / "cadence.json"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

STATUS_RANK = {"ok": 0, "due_soon": 1, "due_today": 2, "overdue": 3}
FENCE_RE = re.compile(
    r"^ {0,3}(?:```|~~~)[^\n]*\n.*?(?:^ {0,3}(?:```|~~~)[ \t]*$|\Z)",
    re.MULTILINE | re.DOTALL,
)
ARCHIVE_LOG_HEADING_RE = re.compile(
    r"^## \[(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?\]\s+([a-z0-9-]+)\s*\|",
    re.MULTILINE | re.IGNORECASE,
)


@dataclass(frozen=True)
class RoutineResult:
    id: str
    label: str
    status: str
    cadence_type: str
    target_period: str
    due_date: str
    days_delta: int
    last_done: str | None
    template: str
    target_hint: str
    detail: str
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def configure_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def mask_fenced_code(text: str) -> str:
    chars = list(text)
    for match in FENCE_RE.finditer(text):
        for idx in range(match.start(), match.end()):
            if chars[idx] not in "\n\r":
                chars[idx] = " "
    return "".join(chars)


def make_tz(config: dict[str, Any]) -> timezone:
    offset_hours = config.get("utc_offset_hours", 9)
    if not isinstance(offset_hours, (int, float)):
        raise ValueError(f"Invalid utc_offset_hours: {offset_hours!r}")
    name = "KST" if offset_hours == 9 else f"UTC{offset_hours:+g}"
    return timezone(timedelta(hours=float(offset_hours)), name=name)


def parse_now(now_value: str | date | datetime | None, tz: timezone) -> datetime:
    if now_value is None:
        return datetime.now(tz)
    if isinstance(now_value, datetime):
        return now_value.astimezone(tz) if now_value.tzinfo else now_value.replace(tzinfo=tz)
    if isinstance(now_value, date):
        return datetime(now_value.year, now_value.month, now_value.day, tzinfo=tz)
    raw = now_value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        day = date.fromisoformat(raw)
        return datetime(day.year, day.month, day.day, tzinfo=tz)
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    parsed = datetime.fromisoformat(raw)
    return parsed.astimezone(tz) if parsed.tzinfo else parsed.replace(tzinfo=tz)


def load_config(config_path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    if not config_path.is_file():
        raise FileNotFoundError(f"Cadence config not found: {config_path}")
    data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("routines"), list):
        raise ValueError(f"Invalid cadence config structure: {config_path.name}")
    return data


def _iter_markdown_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    files = []
    for entry in sorted(directory.iterdir(), key=lambda path: path.name):
        if entry.is_symlink() or not entry.is_file() or entry.suffix.lower() != ".md":
            continue
        files.append(entry)
    return files


def _strict_md_pattern(pattern: str) -> re.Pattern[str]:
    if not pattern.endswith(r"\.md$"):
        raise ValueError("Detector pattern must end with '\\.md$'")
    return re.compile(pattern)


def _format_iso_week(year: int, week: int) -> str:
    return f"{year:04d}-W{week:02d}"


def _format_year_month(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def _prev_month(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def _next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def _due_for_month(year: int, month: int, due_day: int) -> date:
    next_year, next_month = _next_month(year, month)
    last_day = calendar.monthrange(next_year, next_month)[1]
    return date(next_year, next_month, min(max(1, due_day), last_day))


def classify_due(today: date, due_date: date, completed: bool, lead_days: int, grace_days: int) -> str:
    if completed:
        return "ok"
    if today < due_date - timedelta(days=lead_days):
        return "ok"
    if today < due_date:
        return "due_soon"
    if today <= due_date + timedelta(days=grace_days):
        return "due_today"
    return "overdue"


def detect_evidence(hub: Path, detector: dict[str, Any]) -> dict[str, Any]:
    kind = detector["kind"]
    if kind == "iso_week_file":
        regex = _strict_md_pattern(detector["pattern"])
        weeks: set[tuple[int, int]] = set()
        for path in _iter_markdown_files(hub / detector["dir"]):
            match = regex.match(path.name)
            if not match:
                continue
            year, week = int(match.group("year")), int(match.group("week"))
            try:
                date.fromisocalendar(year, week, 1)
            except ValueError:
                continue
            weeks.add((year, week))
        last_done = _format_iso_week(*max(weeks)) if weeks else None
        return {"completed_weeks": weeks, "last_done": last_done, "metadata": {}}

    if kind == "year_month_file":
        regex = _strict_md_pattern(detector["pattern"])
        months: set[tuple[int, int]] = set()
        for path in _iter_markdown_files(hub / detector["dir"]):
            match = regex.match(path.name)
            if not match:
                continue
            year, month = int(match.group("year")), int(match.group("month"))
            if 1 <= month <= 12:
                months.add((year, month))
        last_done = _format_year_month(*max(months)) if months else None
        return {"completed_months": months, "last_done": last_done, "metadata": {}}

    if kind == "archive_log_action":
        log_path = hub / detector["file"]
        target_action = str(detector["action"]).lower()
        weeks = set()
        action_dates: list[date] = []
        entries: list[tuple[date, str, int, str]] = []
        if log_path.is_file() and not log_path.is_symlink():
            masked = mask_fenced_code(log_path.read_text(encoding="utf-8-sig"))
            for index, match in enumerate(ARCHIVE_LOG_HEADING_RE.finditer(masked)):
                try:
                    entry_date = date.fromisoformat(match.group(1))
                except ValueError:
                    continue
                action = match.group(3).lower()
                entries.append((entry_date, match.group(2) or "00:00", index, action))
                if action == target_action:
                    iso = entry_date.isocalendar()
                    weeks.add((iso[0], iso[1]))
                    action_dates.append(entry_date)
        last_action = None
        for entry in entries:
            if entry[3] == target_action and (last_action is None or entry[:3] > last_action[:3]):
                last_action = entry
        unlinted = 0
        for entry in entries:
            if entry[3] in {"ingest", "brain-wiki-sync"} and (last_action is None or entry[:3] > last_action[:3]):
                unlinted += 1
        last_date = max(action_dates) if action_dates else None
        return {
            "completed_weeks": weeks,
            "last_done": last_date.isoformat() if last_date else None,
            "metadata": {"unlinted_ingests": unlinted},
        }

    raise ValueError(f"Unsupported detector kind: {kind!r}")


def _derived_start(cadence_type: str, evidence: dict[str, Any]) -> date | None:
    if cadence_type == "weekly_weekday":
        weeks = evidence.get("completed_weeks") or set()
        if not weeks:
            return None
        year, week = min(weeks)
        return date.fromisocalendar(year, week, 1)
    if cadence_type == "monthly_after_end":
        months = evidence.get("completed_months") or set()
        if not months:
            return None
        year, month = min(months)
        return date(year, month, 1)
    return None


def _activation_start(routine: dict[str, Any], cadence_type: str, evidence: dict[str, Any]) -> date | None:
    raw = routine.get("start_date")
    if raw:
        return date.fromisoformat(raw)
    return _derived_start(cadence_type, evidence)


def _render_target_hint(template_hint: str, period: str, today: date, due_date: date) -> str:
    return template_hint.format(period=period, today=today.isoformat(), due_date=due_date.isoformat())


def _finish(
    routine: dict[str, Any],
    cadence_type: str,
    status: str,
    target_period: str,
    due_date: date,
    today: date,
    last_done: str | None,
    metadata: dict[str, Any],
) -> RoutineResult:
    days_delta = (today - due_date).days
    if days_delta < 0:
        when = f"D{days_delta}"
    elif days_delta == 0:
        when = "D-Day"
    else:
        when = f"D+{days_delta}"
    parts = [when, f"마지막 {last_done}" if last_done else "기록 없음"]
    if metadata.get("unlinted_ingests", 0) > 0:
        parts.append(f"미점검 ingest {metadata['unlinted_ingests']}건")
    return RoutineResult(
        id=routine["id"],
        label=routine["label"],
        status=status,
        cadence_type=cadence_type,
        target_period=target_period,
        due_date=due_date.isoformat(),
        days_delta=days_delta,
        last_done=last_done,
        template=routine.get("template", ""),
        target_hint=_render_target_hint(routine.get("target_hint", ""), target_period, today, due_date),
        detail=" · ".join(parts),
        metadata=metadata,
    )


def evaluate_routine(hub: Path, routine: dict[str, Any], today: date) -> RoutineResult:
    cadence_type = routine["cadence_type"]
    lead_days = int(routine.get("lead_days", 0))
    grace_days = int(routine.get("grace_days", 0))
    evidence = detect_evidence(hub, routine["detector"])
    metadata = dict(evidence.get("metadata", {}))
    last_done = evidence.get("last_done")
    start_date = _activation_start(routine, cadence_type, evidence)

    if start_date is None:
        metadata["activation"] = "inactive"
        if cadence_type == "weekly_weekday":
            weekday = int(routine["weekday"])
            year, week, _ = today.isocalendar()
            due_date = date.fromisocalendar(year, week, weekday)
            if due_date < today:
                nxt = date.fromisocalendar(year, week, 1) + timedelta(days=7)
                year, week, _ = nxt.isocalendar()
                due_date = date.fromisocalendar(year, week, weekday)
            period = _format_iso_week(year, week)
        elif cadence_type == "monthly_after_end":
            period = _format_year_month(today.year, today.month)
            due_date = _due_for_month(today.year, today.month, int(routine.get("due_day", 1)))
        else:
            raise ValueError(f"Unsupported cadence_type: {cadence_type!r}")
        result = _finish(routine, cadence_type, "ok", period, due_date, today, None, metadata)
        return RoutineResult(**{**result.to_dict(), "detail": "첫 기록 전"})

    if cadence_type == "weekly_weekday":
        weekday = int(routine["weekday"])
        if not 1 <= weekday <= 7:
            raise ValueError(f"Invalid ISO weekday for {routine['id']}: {weekday}")
        completed = evidence["completed_weeks"]
        year, week, _ = today.isocalendar()
        current_monday = date.fromisocalendar(year, week, 1)
        current_due = date.fromisocalendar(year, week, weekday)
        prev_monday = current_monday - timedelta(days=7)
        prev_year, prev_week, _ = prev_monday.isocalendar()
        prev_due = date.fromisocalendar(prev_year, prev_week, weekday)
        next_monday = current_monday + timedelta(days=7)
        next_year, next_week, _ = next_monday.isocalendar()
        next_due = date.fromisocalendar(next_year, next_week, weekday)
        if current_due < start_date:
            start_year, start_week, _ = start_date.isocalendar()
            first_due = date.fromisocalendar(start_year, start_week, weekday)
            if first_due < start_date:
                moved = date.fromisocalendar(start_year, start_week, 1) + timedelta(days=7)
                start_year, start_week, _ = moved.isocalendar()
                first_due = date.fromisocalendar(start_year, start_week, weekday)
            period = _format_iso_week(start_year, start_week)
            status = classify_due(today, first_due, (start_year, start_week) in completed, lead_days, grace_days)
            due_date = first_due
        elif (year, week) in completed:
            period = _format_iso_week(next_year, next_week)
            due_date = next_due
            status = "ok"
            if prev_due >= start_date and (prev_year, prev_week) not in completed:
                metadata["prior_missed_period"] = _format_iso_week(prev_year, prev_week)
        elif prev_due >= start_date and (prev_year, prev_week) not in completed:
            period = _format_iso_week(prev_year, prev_week)
            due_date = prev_due
            status = classify_due(today, due_date, False, lead_days, grace_days)
        else:
            period = _format_iso_week(year, week)
            due_date = current_due
            status = classify_due(today, due_date, False, lead_days, grace_days)
        return _finish(routine, cadence_type, status, period, due_date, today, last_done, metadata)

    if cadence_type == "monthly_after_end":
        due_day = int(routine.get("due_day", 1))
        completed = evidence["completed_months"]
        start_ym = (start_date.year, start_date.month)
        current_ym = (today.year, today.month)
        prev_ym = _prev_month(today.year, today.month)
        next_ym = _next_month(today.year, today.month)
        if current_ym < start_ym:
            target = start_ym
            due_date = _due_for_month(*target, due_day)
            status = classify_due(today, due_date, target in completed, lead_days, grace_days)
        elif prev_ym >= start_ym and prev_ym not in completed and current_ym not in completed:
            target = prev_ym
            due_date = _due_for_month(*target, due_day)
            status = classify_due(today, due_date, False, lead_days, grace_days)
        elif current_ym in completed:
            target = next_ym
            due_date = _due_for_month(*target, due_day)
            status = "ok"
            if prev_ym >= start_ym and prev_ym not in completed:
                metadata["prior_missed_period"] = _format_year_month(*prev_ym)
        else:
            target = current_ym
            due_date = _due_for_month(*target, due_day)
            status = classify_due(today, due_date, False, lead_days, grace_days)
        return _finish(
            routine, cadence_type, status, _format_year_month(*target), due_date, today, last_done, metadata
        )

    raise ValueError(f"Unsupported cadence_type: {cadence_type!r}")


def _hub_label(hub: Path) -> str:
    try:
        return hub.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return "hub"


def evaluate(
    hub: Path = HUB,
    config: dict[str, Any] | None = None,
    now: str | date | datetime | None = None,
    config_path: Path = DEFAULT_CONFIG,
) -> dict[str, Any]:
    cfg = config if config is not None else load_config(config_path)
    tz = make_tz(cfg)
    now_dt = parse_now(now, tz)
    today = now_dt.date()
    iso = today.isocalendar()
    items = [evaluate_routine(hub, routine, today) for routine in cfg["routines"]]
    counts = {name: 0 for name in ("overdue", "due_today", "due_soon", "ok")}
    for item in items:
        counts[item.status] += 1
    return {
        "schema_version": cfg.get("schema_version", 1),
        "timezone": cfg.get("timezone", "Asia/Seoul"),
        "timezone_label": tz.tzname(None) or "UTC",
        "checked_at": now_dt.isoformat(timespec="seconds"),
        "checked_date": today.isoformat(),
        "iso_week": _format_iso_week(iso[0], iso[1]),
        "hub": _hub_label(hub),
        "summary_counts": counts,
        "has_urgent": (counts["overdue"] + counts["due_today"]) > 0,
        "items": [item.to_dict() for item in items],
    }


def filter_items(items: list[dict[str, Any]], only_actionable: bool = False, min_status: str | None = None) -> list[dict[str, Any]]:
    threshold = STATUS_RANK["due_soon"] if only_actionable else 0
    if min_status:
        threshold = max(threshold, STATUS_RANK[min_status])
    return [item for item in items if STATUS_RANK[item["status"]] >= threshold]


def format_banner(report: dict[str, Any], items: list[dict[str, Any]]) -> str:
    counts = report["summary_counts"]
    header = (
        f"[Cadence {report['checked_date']} {report['timezone_label']} | {report['iso_week']}] "
        f"OVERDUE {counts['overdue']} · DUE_TODAY {counts['due_today']} · "
        f"DUE_SOON {counts['due_soon']} · OK {counts['ok']}"
    )
    actionable = [item for item in items if item["status"] != "ok"]
    actionable.sort(key=lambda item: (-STATUS_RANK[item["status"]], item["due_date"], item["id"]))
    if not actionable:
        return header + "\n- 모든 주기 루틴이 정상(OK) 상태입니다."
    lines = [header]
    for item in actionable:
        lines.append(
            f"- [{item['status'].upper()}] {item['label']} ({item['target_period']}, {item['detail']}) -> {item['target_hint']}"
        )
    return "\n".join(lines)


def format_table(report: dict[str, Any], items: list[dict[str, Any]]) -> str:
    lines = [
        f"# Cadence Status ({report['checked_date']} {report['timezone_label']} · {report['iso_week']})",
        "",
        "| 상태 | 루틴 | 대상 기간 | 마감일 | 상세 | 대상 경로 |",
        "|---|---|---|---|---|---|",
    ]
    ordered = sorted(items, key=lambda item: (-STATUS_RANK[item["status"]], item["due_date"], item["id"]))
    for item in ordered:
        lines.append(
            f"| `{item['status']}` | {item['label']} | `{item['target_period']}` | "
            f"`{item['due_date']}` | {item['detail']} | `{item['target_hint']}` |"
        )
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check central review and lint cadence from tools/cadence.json.")
    parser.add_argument("--format", choices=("banner", "json", "table"), default="banner")
    parser.add_argument("--only-actionable", action="store_true")
    parser.add_argument("--min-status", choices=("due_soon", "due_today", "overdue"), default=None)
    parser.add_argument("--now", default=None, help="Override the clock. YYYY-MM-DD or ISO datetime.")
    parser.add_argument("--hub", type=Path, default=HUB, help="Central vault directory. Default: central-vault.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--exit-code", action="store_true", help="Exit 2 when a routine is due today or overdue.")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_utf8_console()
    args = build_arg_parser().parse_args(argv)
    try:
        report = evaluate(hub=args.hub, now=args.now, config_path=args.config)
    except Exception as exc:
        print(f"[ERROR] check_cadence failed: {exc}", file=sys.stderr)
        return 1
    filtered = filter_items(report["items"], only_actionable=args.only_actionable, min_status=args.min_status)
    if args.format == "json":
        payload = dict(report)
        payload["items"] = filtered
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif args.format == "table":
        print(format_table(report, filtered))
    else:
        print(format_banner(report, filtered))
    if args.exit_code and report["has_urgent"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
