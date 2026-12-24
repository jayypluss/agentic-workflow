#!/usr/bin/env python3
"""Manager watch control and snapshot gatherer.

Subcommands
-----------
start   Create (or resume) the one Manager watch cron job for a project/repo.
next    Resume a paused watch and make sure the next check is ~30 minutes ahead.
block   Pause the watch (something is blocked on the user).
close   Pause the watch (work for the project/repo is done for the time being).
status  Show Manager watch jobs in the Manager profile.
gather  Read-only snapshot of live work: kanban, cron, sessions/token spend, worktrees.

The watch is ONE cron job per project/repo in the `manager` Hermes profile:
schedule `every 30m`, continuity on (its own previous report is injected as
context each fire), workdir set to the repo, deliver `inbox`, skill
`manager-watch` attached. Re-running `start` never creates a duplicate.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

WATCH_PREFIX = "manager-"
DEFAULT_PROFILE = "manager"
DEFAULT_INTERVAL = "30m"
STALE_HEARTBEAT_MIN = 10
OVERDUE_CRON_MIN = 10
STALE_RUN_MIN = 20
BIG_TOKENS = 300_000
BIG_CALLS = 80
MAX_ROWS = 12


# ── Paths and time helpers ───────────────────────────────────────────────────

def norm_path(p) -> str:
    if not p:
        return ""
    try:
        return str(Path(str(p)).expanduser().resolve()).replace("\\", "/").rstrip("/").lower()
    except Exception:
        return str(p).replace("\\", "/").rstrip("/").lower()


def resolve_root(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("HERMES_HOME")
    if env:
        p = Path(env).expanduser()
        if p.parent.name.lower() == "profiles":
            candidates.append(p.parent.parent)
        candidates.append(p)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "hermes")
    candidates.append(Path.home() / ".hermes")
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "skills":
            candidates.append(parent.parent)
            break

    def looks_like_root(p: Path) -> bool:
        if not p.is_dir():
            return False
        return (p / "profiles").is_dir() or (p / "kanban.db").is_file()

    for c in candidates:
        try:
            c = c.expanduser()
            if looks_like_root(c):
                return c.resolve()
        except Exception:
            continue
    raise SystemExit("manager_watch: cannot locate Hermes home (pass --root)")


def profile_homes(root: Path) -> list[tuple[str, Path]]:
    homes: list[tuple[str, Path]] = [("default", root)]
    pdir = root / "profiles"
    if pdir.is_dir():
        for d in sorted(pdir.iterdir(), key=lambda x: x.name.lower()):
            if d.is_dir():
                homes.append((d.name, d))
    return homes


def profile_home(root: Path, profile: str) -> Path:
    if profile in ("", "default", None):
        return root
    return root / "profiles" / profile


def parse_ts(value) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc).astimezone()
        except Exception:
            return None
    s = str(value).strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.now().astimezone().tzinfo)
        return dt.astimezone()
    except Exception:
        return None


def ago(dt: datetime | None, now: datetime) -> str:
    if dt is None:
        return "n/a"
    secs = (now - dt).total_seconds()
    if secs < 0:
        return f"in {abs(secs)/60:.0f}m"
    if secs < 90:
        return f"{secs:.0f}s ago"
    if secs < 5400:
        return f"{secs/60:.0f}m ago"
    if secs < 172800:
        return f"{secs/3600:.1f}h ago"
    return f"{secs/86400:.1f}d ago"


def short_dt(dt: datetime | None) -> str:
    if dt is None:
        return "n/a"
    return dt.astimezone().strftime("%Y-%m-%d %H:%M")


def parse_interval_min(text: str) -> int:
    s = (text or "").strip().lower()
    if s.startswith("every "):
        s = s[6:].strip()
    if s.startswith("in "):
        s = s[3:].strip()
    m = re.fullmatch(r"(\d+)\s*([smhd]?)", s)
    if not m:
        raise ValueError(f"cannot parse interval {text!r} (use 30m, 2h, 90s)")
    val, unit = int(m.group(1)), m.group(2) or "m"
    mult = {"s": 1 / 60, "m": 1, "h": 60, "d": 1440}[unit]
    minutes = int(round(val * mult))
    return max(1, minutes)


def interval_text(minutes: int) -> str:
    if minutes % 60 == 0 and minutes >= 60:
        return f"{minutes // 60}h"
    return f"{minutes}m"


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (s or "project")[:40].strip("-") or "project"


def base_repo_path(path_str: str) -> str:
    """Repo root for a path inside `<repo>/.worktrees/<name>` (or the path itself otherwise)."""
    if not path_str:
        return ""
    p = Path(str(path_str).replace("\\", "/"))
    parts = list(p.parts)
    low = [x.lower() for x in parts]
    if ".worktrees" in low:
        idx = low.index(".worktrees")
        if idx > 0:
            return str(Path(*parts[:idx])).replace("\\", "/")
    return str(p).replace("\\", "/").rstrip("/")


# ── Hermes CLI calls ─────────────────────────────────────────────────────────

def run_hermes(args: list[str], *, timeout: int = 150) -> subprocess.CompletedProcess:
    exe = shutil.which("hermes") or "hermes"
    if os.name == "nt" and (exe.lower().endswith((".cmd", ".bat")) or exe == "hermes"):
        cmd = ["cmd", "/c", exe, *args]
    else:
        cmd = [exe, *args]
    env = os.environ.copy()
    for key in ("HERMES_HOME", "HERMES_DELEGATED_CHILD_CONTEXT", "HERMES_SUPERVISED_CHILD", "HERMES_KANBAN_DB"):
        env.pop(key, None)
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, env=env)
    except FileNotFoundError:
        raise SystemExit("manager_watch: `hermes` CLI not found on PATH")


def hermes_out(res: subprocess.CompletedProcess) -> str:
    return ((res.stdout or "") + ("\n" + res.stderr if res.stderr else "")).strip()


def load_jobs(home: Path) -> list[dict]:
    path = home / "cron" / "jobs.json"
    for _ in range(3):
        try:
            if not path.is_file():
                return []
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data = data.get("jobs", [])
            return [j for j in data if isinstance(j, dict)]
        except Exception:
            continue
    return []


def find_watch_job(root: Path, profile: str, repo: Path | None = None, job_ref: str | None = None) -> dict | None:
    jobs = load_jobs(profile_home(root, profile))
    if job_ref:
        ref = job_ref.strip()
        for j in jobs:
            if j.get("id") == ref:
                return j
        named = [j for j in jobs if (j.get("name") or "").lower() == ref.lower()]
        if named:
            return named[0]
        return None
    repo_norm = norm_path(repo)
    watches = [j for j in jobs if (j.get("name") or "").lower().startswith(WATCH_PREFIX)]
    for j in watches:
        if norm_path(j.get("workdir")) == repo_norm:
            return j
    return None


def watch_name_for(root: Path, profile: str, repo: Path) -> str:
    slug = slugify(repo.name)
    name = f"{WATCH_PREFIX}{slug}"
    repo_norm = norm_path(repo)
    for j in load_jobs(profile_home(root, profile)):
        jname = (j.get("name") or "")
        if jname.lower() == name.lower() and norm_path(j.get("workdir")) != repo_norm:
            suffix = format(abs(hash(repo_norm)), "x")[:4]
            name = f"{WATCH_PREFIX}{slug}-{suffix}"
            break
    return name


def watch_prompt(project: str, repo: Path, job_name: str) -> str:
    repo_s = str(repo)
    return (
        f"Manager watch check for project \"{project}\" (repo: `{repo_s}`, watch job: `{job_name}`).\n\n"
        "This is the recurring Manager chat for this project/repo: the job's own previous report, when present, "
        "is included above for continuity — continue from it, do not repeat what was already reported, and call "
        "out what changed since the last check.\n\n"
        "Load and follow the `manager-watch` skill for this check. Gather the live snapshot for this repo, "
        "verify anything suspicious against real evidence before flagging it, then deliver your report.\n\n"
        "End-of-check scheduling (per the skill):\n"
        "- Work is still ongoing and nothing blocks the user: leave the watch running (do NOT pause it); your "
        "report states the next check time.\n"
        "- Something is blocked on the user: report exactly what you need from them, then pause this watch with "
        "`manager_watch.py block --repo \"<repo>\"`. Do not re-arm it — when the user answers in this thread, "
        "resume it 30 minutes later with `manager_watch.py next --repo \"<repo>\"`.\n"
        "- Everything for this project/repo is done for the time being: report the summary and what is left for "
        "the user to do or check, then close the watch with `manager_watch.py close --repo \"<repo>\"` — no "
        "further check is scheduled."
    ).replace("<repo>", repo_s)


# ── Watch commands ───────────────────────────────────────────────────────────

def summarize_job(j: dict) -> str:
    return (f"{j.get('name')} [{j.get('id')}] state={j.get('state')} enabled={j.get('enabled')} "
            f"schedule={j.get('schedule_display') or (j.get('schedule') or {}).get('display')} "
            f"next={j.get('next_run_at')} last={j.get('last_run_at')} last_status={j.get('last_status')} "
            f"workdir={j.get('workdir')} deliver={j.get('deliver')}")


def cmd_start(args) -> int:
    root = resolve_root(args.root)
    repo = Path(args.repo).expanduser().resolve()
    if not repo.is_dir():
        print(f"error: repo directory does not exist: {repo}", file=sys.stderr)
        return 2
    project = args.project or repo.name
    profile = args.profile
    name = watch_name_for(root, profile, repo)
    minutes = parse_interval_min(args.interval)
    schedule = f"every {interval_text(minutes)}"

    existing = find_watch_job(root, profile, repo=repo)
    if existing:
        state = (existing.get("state") or "").lower()
        enabled = bool(existing.get("enabled"))
        if enabled and state not in ("paused", "completed", "error"):
            print("Watch already active:")
            print("  " + summarize_job(existing))
            return 0
        if state == "paused" or not enabled:
            print(f"Watch exists ({existing.get('name')}) in state={state}; resuming it for {interval_text(minutes)} from now.")
            return _resume_watch(root, profile, existing, minutes)
        print(f"error: watch '{existing.get('name')}' is terminal (state={state}); remove it or use another project name.",
              file=sys.stderr)
        return 2

    home = profile_home(root, profile)
    if not home.is_dir():
        print(f"error: profile '{profile}' not found at {home}", file=sys.stderr)
        return 2

    prompt = watch_prompt(project, repo, name)
    res = run_hermes([
        "-p", profile, "cron", "create", schedule, prompt,
        "--name", name,
        "--continuity",
        "--workdir", str(repo),
        "--deliver", "inbox",
        "--skill", "manager-watch",
    ])
    if res.returncode != 0:
        print(f"error: cron create failed (rc={res.returncode}):\n{hermes_out(res)}", file=sys.stderr)
        return 1
    job = find_watch_job(root, profile, repo=repo) or find_watch_job(root, profile, job_ref=name)
    if not job:
        print("error: cron create reported success but the job was not found in jobs.json", file=sys.stderr)
        print(hermes_out(res))
        return 1
    print("Watch started:")
    print("  " + summarize_job(job))
    return 0


def _verify_future_next(root: Path, profile: str, job_name: str, minutes: int) -> None:
    """If a resumed watch became due immediately, re-anchor its interval from now."""
    job = find_watch_job(root, profile, job_ref=job_name)
    if not job:
        return
    nxt = parse_ts(job.get("next_run_at"))
    now = datetime.now().astimezone()
    if nxt is None or nxt <= now + timedelta(minutes=max(2, minutes // 3)):
        res = run_hermes(["-p", profile, "cron", "edit", job_name, "--schedule", f"every {interval_text(minutes)}"])
        if res.returncode != 0:
            print(f"warning: could not re-anchor next check: {hermes_out(res)}", file=sys.stderr)


def _resume_watch(root: Path, profile: str, job: dict, minutes: int) -> int:
    name = job.get("name") or job.get("id")
    if (job.get("state") or "").lower() != "paused" and job.get("enabled"):
        print("Watch already active:")
        print("  " + summarize_job(job))
        return 0
    res = run_hermes(["-p", profile, "cron", "resume", name])
    if res.returncode != 0:
        print(f"error: cron resume failed (rc={res.returncode}):\n{hermes_out(res)}", file=sys.stderr)
        return 1
    _verify_future_next(root, profile, name, minutes)
    after = find_watch_job(root, profile, job_ref=name)
    print("Watch resumed:")
    print("  " + (summarize_job(after) if after else hermes_out(res)))
    return 0


def cmd_next(args) -> int:
    root = resolve_root(args.root)
    repo = Path(args.repo).expanduser().resolve() if args.repo else None
    minutes = parse_interval_min(args.interval)
    job = find_watch_job(root, args.profile, repo=repo, job_ref=args.job)
    if not job:
        print("error: no Manager watch found for that repo/job", file=sys.stderr)
        return 2
    return _resume_watch(root, args.profile, job, minutes)


def cmd_stop(args, action: str) -> int:
    root = resolve_root(args.root)
    repo = Path(args.repo).expanduser().resolve() if args.repo else None
    job = find_watch_job(root, args.profile, repo=repo, job_ref=args.job)
    if not job:
        print("error: no Manager watch found for that repo/job", file=sys.stderr)
        return 2
    name = job.get("name") or job.get("id")
    if not job.get("enabled") or (job.get("state") or "").lower() == "paused":
        print(f"Watch already inactive ({action}):")
        print("  " + summarize_job(job))
        return 0
    res = run_hermes(["-p", args.profile, "cron", "pause", name])
    if res.returncode != 0:
        print(f"error: cron pause failed (rc={res.returncode}):\n{hermes_out(res)}", file=sys.stderr)
        return 1
    after = find_watch_job(root, args.profile, job_ref=name)
    verb = "paused (blocked on the user — resume with `next` when they answer)" if action == "block" \
        else "closed (no further check scheduled)"
    print(f"Watch {verb}:")
    print("  " + (summarize_job(after) if after else hermes_out(res)))
    return 0


def cmd_status(args) -> int:
    root = resolve_root(args.root)
    jobs = load_jobs(profile_home(root, args.profile))
    watches = [j for j in jobs if (j.get("name") or "").lower().startswith(WATCH_PREFIX)]
    if args.repo:
        repo_norm = norm_path(Path(args.repo).expanduser().resolve())
        watches = [j for j in watches if norm_path(j.get("workdir")) == repo_norm]
    if not watches:
        print(f"No Manager watch jobs in profile '{args.profile}'.")
        return 0
    for j in watches:
        print(summarize_job(j))
    return 0


# ── Gather ───────────────────────────────────────────────────────────────────

def connect_ro(path: Path) -> sqlite3.Connection | None:
    if not path.is_file():
        return None
    try:
        conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=3)
        conn.row_factory = sqlite3.Row
        return conn
    except Exception:
        return None


def gather_cron(root: Path, now: datetime, window_min: int, repo_base: str = "") -> dict:
    cutoff = now - timedelta(minutes=window_min)
    active_jobs: list[dict] = []
    overdue: list[str] = []
    errors: list[str] = []
    run_anomalies: list[str] = []
    overlapped: dict[str, list[str]] = {}
    run_counts = {"running": 0, "recent_failed": 0}
    paused_count = 0
    for pname, home in profile_homes(root):
        jobs = load_jobs(home)
        kept_ids: set[str] = set()
        for j in jobs:
            state = (j.get("state") or "").lower()
            enabled = bool(j.get("enabled"))
            if not enabled and state != "paused":
                continue
            wd_base = norm_path(base_repo_path(j.get("workdir"))) if j.get("workdir") else ""
            if repo_base and wd_base != repo_base:
                continue
            if j.get("id"):
                kept_ids.add(str(j.get("id")))
            rec = {
                "profile": pname,
                "id": j.get("id"),
                "name": j.get("name"),
                "state": state,
                "enabled": enabled,
                "schedule": j.get("schedule_display") or (j.get("schedule") or {}).get("display"),
                "next": parse_ts(j.get("next_run_at")),
                "last": parse_ts(j.get("last_run_at")),
                "last_status": j.get("last_status"),
                "last_error": (j.get("last_error") or "")[:160],
                "workdir": j.get("workdir"),
                "deliver": j.get("deliver"),
                "paused_reason": j.get("paused_reason"),
            }
            if state == "paused":
                paused_count += 1
                active_jobs.append(rec)
                continue
            active_jobs.append(rec)
            if enabled and rec["next"] and rec["next"] < now - timedelta(minutes=OVERDUE_CRON_MIN):
                overdue.append(f"{pname}/{j.get('name')} next_run_at {short_dt(rec['next'])} ({ago(rec['next'], now)})")
            if (j.get("last_status") in ("error", "delivery_failed", "blocked_config")
                    or state == "error" or (j.get("failure_streak") or 0) > 0):
                errors.append(f"{pname}/{j.get('name')} state={state} last_status={j.get('last_status')} "
                              f"err={rec['last_error'] or 'n/a'}")
            wd = norm_path(j.get("workdir")) if j.get("workdir") else ""
            if enabled and wd and state != "paused":
                overlapped.setdefault(wd, []).append(f"{pname}/{j.get('name')}")

        if repo_base:
            kept_profiles_jobs = kept_ids
        else:
            kept_profiles_jobs = None
        ex = connect_ro(home / "cron" / "executions.db")
        if ex is not None:
            try:
                cols = {r[1] for r in ex.execute("PRAGMA table_info(executions)")}
                if {"id", "job_id", "status"} <= cols:
                    if "finished_at" in cols:
                        running_rows = list(ex.execute(
                            "SELECT id, job_id, status, started_at, progress_at FROM executions "
                            "WHERE finished_at IS NULL AND status NOT IN ('completed','skipped','cancelled','failed','error')"))
                        for r in running_rows:
                            if kept_profiles_jobs is not None and str(r["job_id"]) not in kept_profiles_jobs:
                                continue
                            run_counts["running"] += 1
                            started = parse_ts(r["started_at"])
                            prog = parse_ts(r["progress_at"]) if "progress_at" in r.keys() else None
                            last = prog or started
                            if last and (now - last) > timedelta(minutes=STALE_RUN_MIN):
                                run_anomalies.append(f"{pname} cron run {r['job_id']} status={r['status']} "
                                                     f"started {ago(started, now)}, last progress {ago(prog, now)}")
                        fail_rows = list(ex.execute(
                            "SELECT id, job_id, status, finished_at, error FROM executions "
                            "WHERE finished_at IS NOT NULL AND (error IS NOT NULL OR status IN ('failed','error'))"))
                        for r in fail_rows:
                            if kept_profiles_jobs is not None and str(r["job_id"]) not in kept_profiles_jobs:
                                continue
                            fin = parse_ts(r["finished_at"])
                            if fin and fin >= cutoff:
                                run_counts["recent_failed"] += 1
                                run_anomalies.append(f"{pname} cron run {r['job_id']} {r['status']} at "
                                                     f"{short_dt(fin)}: {(r['error'] or '')[:120]}")
            except Exception:
                pass
            finally:
                ex.close()

    overlap_groups = {k: v for k, v in overlapped.items() if len(v) > 1}
    return {
        "active_jobs": active_jobs,
        "overdue": overdue,
        "errors": errors,
        "run_anomalies": run_anomalies,
        "run_counts": run_counts,
        "paused_count": paused_count,
        "overlap_groups": overlap_groups,
    }


def gather_kanban(root: Path, now: datetime, window_min: int, repo_base: str = "") -> dict:
    cutoff = now - timedelta(minutes=window_min)
    out = {"available": False, "counts": {}, "running": [], "blocked": [], "recent_failures": [],
           "ready_titles": [], "stuck": [], "overlaps": [], "worktree_conflicts": []}
    conn = connect_ro(root / "kanban.db")
    if conn is None:
        return out
    out["available"] = True

    def matches(ws) -> bool:
        if not repo_base:
            return True
        if not ws:
            return False
        return norm_path(base_repo_path(str(ws))) == repo_base

    try:
        tasks = [dict(r) for r in conn.execute(
            "SELECT id, title, assignee, status, priority, created_at, started_at, completed_at, "
            "workspace_path, branch_name, project_id, last_heartbeat_at, max_runtime_seconds, "
            "current_run_id, block_kind, scheduled_until, last_failure_error, worker_pid FROM tasks")]
        links = [dict(r) for r in conn.execute("SELECT parent_id, child_id FROM task_links")]
        parent_map: dict[str, str] = {str(x["id"]): str(x["id"]) for x in tasks}

        def find(x: str) -> str:
            while parent_map.get(x, x) != x:
                parent_map[x] = parent_map.get(parent_map.get(x, x), parent_map.get(x, x))
                x = parent_map[x]
            return x

        for ln in links:
            a, b = str(ln["parent_id"]), str(ln["child_id"])
            if a in parent_map and b in parent_map:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent_map[rb] = ra
        matched_roots: set[str] = set()
        if repo_base:
            for t in tasks:
                if matches(t.get("workspace_path")):
                    matched_roots.add(find(t["id"]))
            scoped = [t for t in tasks if find(t["id"]) in matched_roots]
            out["unscoped_count"] = sum(
                1 for t in tasks
                if t["status"] not in ("done", "completed") and find(t["id"]) not in matched_roots)
        else:
            scoped = tasks
        counts: dict[str, int] = {}
        for t in scoped:
            counts[t["status"]] = counts.get(t["status"], 0) + 1
        out["counts"] = counts

        for d in scoped:
            if d["status"] != "running":
                continue
            hb = parse_ts(d.pop("last_heartbeat_at", None))
            started = parse_ts(d.pop("started_at", None))
            d["heartbeat"] = hb
            d["started"] = started
            out["running"].append(d)
            max_rt = d.get("max_runtime_seconds")
            if started:
                elapsed = (now - started).total_seconds()
                if hb and (now - hb) > timedelta(minutes=STALE_HEARTBEAT_MIN):
                    out["stuck"].append(f"card {d['id']} ({d.get('assignee')}) heartbeat {ago(hb, now)} — {d.get('title','')[:70]}")
                elif max_rt and elapsed > float(max_rt):
                    out["stuck"].append(f"card {d['id']} running {ago(started, now)} over max_runtime {int(max_rt)}s — {d.get('title','')[:70]}")

        scoped_ids = {t["id"] for t in scoped}
        try:
            for r in conn.execute(
                    "SELECT tr.id AS run_id, tr.task_id, tr.profile, tr.status, tr.started_at, tr.last_heartbeat_at, "
                    "t.title, t.workspace_path, t.branch_name, t.block_kind "
                    "FROM task_runs tr JOIN tasks t ON t.id = tr.task_id "
                    "WHERE tr.status='blocked' AND tr.ended_at IS NULL ORDER BY tr.started_at DESC LIMIT 20"):
                d = dict(r)
                if d.get("task_id") not in scoped_ids:
                    continue
                d["started"] = parse_ts(d.pop("started_at", None))
                d["heartbeat"] = parse_ts(d.pop("last_heartbeat_at", None))
                out["blocked"].append(d)
        except Exception:
            pass
        for t in scoped:
            if t["status"] == "blocked":
                out["blocked"].append({"task_id": t["id"], "title": t["title"], "profile": t["assignee"], "status": "blocked"})
        for t in scoped:
            if t["status"] == "ready":
                out["ready_titles"].append(f"{t['id']} [{t['assignee']}] {t['title'][:90]}")
        out["ready_titles"] = out["ready_titles"][:10]
        try:
            for r in conn.execute(
                    "SELECT tr.id AS run_id, tr.task_id, tr.profile, tr.status, tr.ended_at, tr.error, tr.outcome, t.title, t.workspace_path "
                    "FROM task_runs tr JOIN tasks t ON t.id = tr.task_id "
                    "WHERE tr.ended_at IS NOT NULL AND tr.status NOT IN ('done','completed') ORDER BY tr.ended_at DESC LIMIT 80"):
                if r["task_id"] not in scoped_ids:
                    continue
                fin = parse_ts(r["ended_at"])
                if fin and fin >= cutoff:
                    out["recent_failures"].append({
                        "task_id": r["task_id"], "profile": r["profile"], "status": r["status"],
                        "title": r["title"], "error": (r["error"] or r["outcome"] or "")[:140],
                        "ended": fin,
                    })
        except Exception:
            pass
    except Exception:
        pass
    finally:
        conn.close()

    # overlap heuristics for running cards
    by_ws: dict[str, list[str]] = {}
    by_branch: dict[str, list[str]] = {}
    by_repo: dict[str, list[str]] = {}
    for d in out["running"]:
        ws = norm_path(d.get("workspace_path")) if d.get("workspace_path") else ""
        br = (d.get("branch_name") or "").strip().lower()
        if ws:
            by_ws.setdefault(ws, []).append(d["id"])
        if br:
            by_branch.setdefault(br, []).append(d["id"])
        base = norm_path(base_repo_path(d.get("workspace_path") or ""))
        if base:
            by_repo.setdefault(base, []).append(d["id"])
    for ws, ids in by_ws.items():
        if len(ids) > 1:
            out["overlaps"].append(f"running cards share the same workspace path: {', '.join(ids)} ({ws})")
    for br, ids in by_branch.items():
        if len(ids) > 1 and not br.startswith(("wt/", "worktree")):
            out["overlaps"].append(f"running cards share branch '{br}': {', '.join(ids)}")
        elif len(ids) > 1 and br:
            out["overlaps"].append(f"running cards share branch '{br}': {', '.join(ids)}")
    out["running_by_repo"] = by_repo
    return out


def repo_key_for_session(cwd: str, git_root: str) -> str:
    raw = git_root or cwd or ""
    if not raw:
        return "(unknown)"
    return base_repo_path(raw) or raw


def gather_sessions(root: Path, now: datetime, window_min: int, args_repo: Path | None = None) -> dict:
    cutoff = now - timedelta(minutes=window_min)
    rows: list[dict] = []
    for pname, home in profile_homes(root):
        conn = connect_ro(home / "state.db")
        if conn is None:
            continue
        try:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(sessions)")}
            if "id" not in cols:
                continue
            sql = ("SELECT id, title, display_name, source, started_at, last_activity_at, ended_at, "
                   "message_count, tool_call_count, input_tokens, output_tokens, reasoning_tokens, "
                   "cache_read_tokens, cache_write_tokens, api_call_count, estimated_cost_usd, cwd, git_repo_root "
                   "FROM sessions")
            for r in conn.execute(sql):
                d = dict(r)
                started = parse_ts(d.get("started_at"))
                la = parse_ts(d.get("last_activity_at"))
                if not (la and la >= cutoff) and not (started and started >= cutoff):
                    continue
                if (d.get("message_count") or 0) == 0:
                    continue
                d["profile"] = pname
                d["started_dt"] = started
                d["last_dt"] = la
                d["ended"] = d.get("ended_at") is not None
                d["tokens"] = int(d.get("input_tokens") or 0) + int(d.get("output_tokens") or 0) + int(d.get("reasoning_tokens") or 0)
                d["repo"] = repo_key_for_session(str(d.get("cwd") or ""), str(d.get("git_repo_root") or ""))
                rows.append(d)
        except Exception:
            pass
        finally:
            conn.close()

    rows_all = rows
    all_total_tokens = sum(r["tokens"] for r in rows_all)
    all_total_sessions = len(rows_all)
    if args_repo:
        watch_base = norm_path(base_repo_path(str(args_repo)))
        rows = [r for r in rows if norm_path(base_repo_path(r["repo"])) == watch_base]

    by_repo: dict[str, dict] = {}
    for r in rows:
        agg = by_repo.setdefault(r["repo"], {"tokens": 0, "api_calls": 0, "sessions": 0, "profiles": set()})
        agg["tokens"] += r["tokens"]
        agg["api_calls"] += int(r.get("api_call_count") or 0)
        agg["sessions"] += 1
        agg["profiles"].add(r["profile"])

    active_kanban_sessions = [r for r in rows if not r["ended"] and (r.get("source") or "") == "kanban"]
    stalled_sessions = []
    for r in active_kanban_sessions:
        la = r["last_dt"] or r["started_dt"]
        if la and (now - la) > timedelta(minutes=STALE_HEARTBEAT_MIN):
            stalled_sessions.append(
                f"{r['profile']} · {r['title'] or r['id'][:18]} · last activity {ago(la, now)} · "
                f"{r['tokens']} tokens, {r.get('api_call_count') or 0} calls")

    open_by_cwd: dict[str, list[dict]] = {}
    for r in rows:
        if r["ended"]:
            continue
        la = r["last_dt"]
        if la and la >= cutoff and (r.get("message_count") or 0) > 0:
            cwd = norm_path(r.get("cwd") or "")
            if cwd:
                open_by_cwd.setdefault(cwd, []).append(r)
    overlap_sessions = []
    watch_base = norm_path(base_repo_path(str(args_repo))) if args_repo else ""
    for cwd, rs in open_by_cwd.items():
        if len(rs) < 2:
            continue
        relevant = any((x.get("source") or "") == "kanban" for x in rs) or (
            watch_base and (cwd == watch_base or cwd.startswith(watch_base + "/")))
        if not relevant:
            continue
        labels = ", ".join(f"{x['profile']}:{(x['title'] or x['id'][:10])[:40]}" for x in rs)
        overlap_sessions.append(f"{len(rs)} open sessions in the same cwd ({cwd}): {labels}")

    big_spend = [r for r in rows if r["tokens"] >= BIG_TOKENS or int(r.get("api_call_count") or 0) >= BIG_CALLS]

    rows_sorted = sorted(rows, key=lambda r: r["tokens"], reverse=True)
    return {
        "window_min": window_min,
        "total_tokens": sum(r["tokens"] for r in rows),
        "total_sessions": len(rows),
        "total_api_calls": sum(int(r.get("api_call_count") or 0) for r in rows),
        "all_projects_tokens": all_total_tokens,
        "all_projects_sessions": all_total_sessions,
        "by_repo": by_repo,
        "top_sessions": rows_sorted[:MAX_ROWS],
        "stalled_sessions": stalled_sessions,
        "overlap_sessions": overlap_sessions,
        "big_spend": big_spend[:MAX_ROWS],
    }


def parse_worktrees(text: str) -> list[dict]:
    entries: list[dict] = []
    cur: dict | None = None
    for line in text.splitlines():
        if line.startswith("worktree "):
            if cur:
                entries.append(cur)
            cur = {"path": line[len("worktree "):].strip(), "head": "", "branch": ""}
        elif cur is not None:
            if line.startswith("HEAD "):
                cur["head"] = line[5:].strip()
            elif line.startswith("branch "):
                ref = line[7:].strip()
                cur["branch"] = ref.replace("refs/heads/", "")
            elif line.strip() == "detached":
                cur["branch"] = "(detached)"
    if cur:
        entries.append(cur)
    return entries


def gather_worktrees(repo_paths: list[str], running: list[dict], now: datetime) -> tuple[list[dict], list[str]]:
    results: list[dict] = []
    conflicts: list[str] = []
    seen: set[str] = set()
    running_ws = {norm_path(d.get("workspace_path")) for d in running if d.get("workspace_path")}
    for rp in repo_paths:
        if not rp:
            continue
        p = Path(rp)
        if not p.exists():
            continue
        try:
            top_res = subprocess.run(["git", "-C", str(p), "rev-parse", "--show-toplevel"],
                                     capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace")
            if top_res.returncode != 0:
                continue
            top = top_res.stdout.strip()
            key = norm_path(top)
            if key in seen:
                continue
            seen.add(key)
            wt_res = subprocess.run(["git", "-C", top, "worktree", "list", "--porcelain"],
                                    capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace")
            if wt_res.returncode != 0:
                continue
            entries = parse_worktrees(wt_res.stdout)
            by_branch: dict[str, list[str]] = {}
            for e in entries:
                b = e.get("branch") or ""
                if b and b != "(detached)":
                    by_branch.setdefault(b, []).append(e["path"])
                e["active"] = norm_path(e["path"]) in running_ws
            for b, paths in by_branch.items():
                if len(paths) > 1:
                    conflicts.append(f"branch '{b}' checked out in {len(paths)} worktrees of {top}: {', '.join(paths)}")
            results.append({"repo": top, "count": len(entries), "worktrees": entries})
        except Exception:
            continue
    return results, conflicts


def cmd_gather(args) -> int:
    root = resolve_root(args.root)
    now = datetime.now().astimezone()
    window_min = int(args.window or 45)
    repo = Path(args.repo).expanduser().resolve() if args.repo else None
    repo_norm = norm_path(repo) if repo else ""
    repo_base = norm_path(base_repo_path(str(repo))) if repo else ""

    cron = gather_cron(root, now, window_min, repo_base)
    kanban = gather_kanban(root, now, window_min, repo_base)
    sessions = gather_sessions(root, now, window_min, repo)

    # repos to inspect for worktrees: watched repo + running/blocked card repos + active cron workdirs
    repo_paths: list[str] = []
    if repo:
        repo_paths.append(base_repo_path(str(repo)))
    for d in kanban.get("running", []):
        if d.get("workspace_path"):
            repo_paths.append(base_repo_path(d["workspace_path"]))
    for d in kanban.get("blocked", []):
        if d.get("workspace_path"):
            repo_paths.append(base_repo_path(d["workspace_path"]))
    # dedupe preserving order
    seen_rp: set[str] = set()
    repo_paths = [x for x in repo_paths if not (norm_path(x) in seen_rp or seen_rp.add(norm_path(x)))]

    worktrees, wt_conflicts = gather_worktrees(repo_paths, kanban.get("running", []), now)

    watch_jobs = []
    for j in load_jobs(profile_home(root, args.profile)):
        if (j.get("name") or "").lower().startswith(WATCH_PREFIX):
            watch_jobs.append(j)

    data = {
        "now": now,
        "repo": str(repo) if repo else None,
        "window_min": window_min,
        "cron": cron,
        "kanban": kanban,
        "sessions": sessions,
        "worktrees": worktrees,
        "worktree_conflicts": wt_conflicts,
        "watch_jobs": watch_jobs,
    }
    if args.json:
        print(json.dumps(data, default=str, indent=2, ensure_ascii=False))
        return 0

    L: list[str] = []
    L.append(f"# Manager watch snapshot — {repo.name if repo else '(no repo)'}")
    if repo:
        L.append(f"Repo: `{repo}`")
    L.append(f"Checked: {now.strftime('%Y-%m-%d %H:%M:%S %Z')} · window: last {window_min} min")

    # signals summary
    signals: list[str] = []
    for s in kanban.get("stuck", []):
        signals.append(f"STUCK CARD: {s}")
    for s in sessions.get("stalled_sessions", []):
        signals.append(f"STALLED SESSION: {s}")
    for s in cron.get("overdue", []):
        signals.append(f"OVERDUE CRON: {s}")
    for s in cron.get("errors", []):
        signals.append(f"CRON ERROR: {s}")
    for s in cron.get("run_anomalies", []):
        signals.append(f"CRON RUN: {s}")
    for s in kanban.get("overlaps", []):
        signals.append(f"OVERLAP: {s}")
    for wd, names in cron.get("overlap_groups", {}).items():
        signals.append(f"CRON OVERLAP: {len(names)} active jobs share workdir {wd}: {', '.join(names)}")
    for s in sessions.get("overlap_sessions", []):
        signals.append(f"SESSION OVERLAP: {s}")
    for s in wt_conflicts:
        signals.append(f"WORKTREE BRANCH CONFLICT: {s}")
    L.append("")
    L.append("## Auto-flagged signals")
    if signals:
        L.extend(f"- {s}" for s in signals)
    else:
        L.append("- None flagged automatically in this window (verify the live state before reporting all-clear).")

    L.append("")
    L.append("## Kanban board")
    if not kanban.get("available"):
        L.append("- kanban.db not found")
    else:
        counts = kanban.get("counts", {})
        L.append("Counts: " + (", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"))
        if kanban.get("unscoped_count"):
            L.append(f"(Other/unscoped board cards not attributed to this repo: {kanban['unscoped_count']})")
        running = kanban.get("running", [])
        if running:
            L.append("")
            L.append("| Card | Assignee | Started | Last heartbeat | Workspace | Title |")
            L.append("| --- | --- | --- | --- | --- | --- |")
            for d in running[:MAX_ROWS]:
                ws_name = Path(str(d.get("workspace_path") or "")).name if d.get("workspace_path") else "—"
                L.append(f"| {d['id']} | {d.get('assignee') or '?'} | {ago(d.get('started'), now)} | "
                         f"{ago(d.get('heartbeat'), now)} | {ws_name} | {(d.get('title') or '')[:70].replace('|', '/')} |")
        else:
            L.append("- No running cards.")
        blocked = kanban.get("blocked", [])
        if blocked:
            L.append("")
            L.append(f"Blocked ({len(blocked)}):")
            for b in blocked[:MAX_ROWS]:
                L.append(f"- {b.get('task_id') or b.get('id')} [{b.get('profile') or b.get('assignee')}] "
                         f"{(b.get('title') or '')[:80]}"
                         + (f" · started {ago(b.get('started'), now)}" if b.get("started") else "")
                         + (f" · hb {ago(b.get('heartbeat'), now)}" if b.get("heartbeat") else ""))
        failures = kanban.get("recent_failures", [])
        if failures:
            L.append("")
            L.append(f"Recent non-done runs in window ({len(failures)}):")
            for f in failures[:MAX_ROWS]:
                L.append(f"- {f['task_id']} [{f['profile']}] {f['status']} {ago(f['ended'], now)} "
                         f"{(f['title'] or '')[:60]}" + (f" — {f['error']}" if f.get("error") else ""))
        if kanban.get("ready_titles"):
            L.append("")
            L.append("Ready queue:")
            L.extend(f"- {t}" for t in kanban["ready_titles"][:6])

    L.append("")
    L.append("## Cron jobs (this repo's workdirs, all profiles)")
    jobs = cron.get("active_jobs", [])
    if jobs:
        L.append("| Profile | Job | State | Schedule | Next | Last run | Workdir |")
        L.append("| --- | --- | --- | --- | --- | --- | --- |")
        for j in jobs[:MAX_ROWS * 2]:
            wd = Path(str(j["workdir"])).name if j.get("workdir") else "—"
            last = f"{j.get('last_status') or '—'} {ago(j.get('last'), now)}" if j.get("last") else "never"
            nxt = short_dt(j.get("next")) if j.get("next") else "—"
            L.append(f"| {j['profile']} | {j.get('name')} | {j['state']} | {j.get('schedule') or '—'} | {nxt} | {last} | {wd} |")
    else:
        L.append("- No enabled or paused cron jobs found.")
    rc = cron.get("run_counts", {})
    L.append("")
    L.append(f"Cron runs: running={rc.get('running', 0)}, recent_failed={rc.get('recent_failed', 0)}, "
             f"paused_jobs={cron.get('paused_count', 0)}")
    wj = data["watch_jobs"]
    if wj:
        L.append("")
        L.append("Manager watch jobs (manager profile):")
        for j in wj:
            L.append(f"- {summarize_job(j)}")

    L.append("")
    L.append("## Sessions & token spend (last %d min)%s" % (window_min, f" — {repo.name}" if repo else ""))
    s = sessions
    L.append(f"Total: {s['total_tokens']:,} tokens · {s['total_api_calls']} API calls · {s['total_sessions']} sessions")
    if repo:
        L.append(f"(All projects in window: {s.get('all_projects_tokens', s['total_tokens']):,} tokens · "
                 f"{s.get('all_projects_sessions', s['total_sessions'])} sessions)")
    if s.get("by_repo"):
        L.append("")
        L.append("| Repo / cwd | Tokens | API calls | Sessions | Profiles |")
        L.append("| --- | --- | --- | --- | --- |")
        for repo_k, agg in sorted(s["by_repo"].items(), key=lambda kv: kv[1]["tokens"], reverse=True)[:MAX_ROWS]:
            short = Path(repo_k).name if len(repo_k) < 3 and False else repo_k
            if len(short) > 70:
                short = "…" + short[-69:]
            L.append(f"| {short.replace('|', '/')} | {agg['tokens']:,} | {agg['api_calls']} | {agg['sessions']} | "
                     f"{', '.join(sorted(agg['profiles']))} |")
    if s.get("top_sessions"):
        L.append("")
        L.append("Top sessions by tokens:")
        for r in s["top_sessions"]:
            title = (r.get("title") or r.get("display_name") or r["id"][:16]).replace("|", "/")[:60]
            L.append(f"- {r['profile']} · {r['tokens']:,} tok · {r.get('api_call_count') or 0} calls · "
                     f"{ago(r.get('last_dt') or r.get('started_dt'), now)} · src={r.get('source')} · {title}")
    if s.get("big_spend"):
        L.append("")
        L.append(f"High-spend sessions (>= {BIG_TOKENS:,} tokens or >= {BIG_CALLS} calls):")
        for r in s["big_spend"][:8]:
            title = (r.get("title") or r.get("display_name") or r["id"][:16]).replace("|", "/")[:60]
            L.append(f"- {r['profile']} · {r['tokens']:,} tok · {r.get('api_call_count') or 0} calls · {title}")

    L.append("")
    L.append("## Worktrees")
    if not worktrees:
        L.append("- No git worktrees inspected.")
    for w in worktrees:
        L.append(f"- `{w['repo']}` — {w['count']} worktrees")
        for e in w["worktrees"][:MAX_ROWS]:
            mark = " [running card]" if e.get("active") else ""
            L.append(f"  - {Path(e['path']).name} · branch {e.get('branch') or '?'}{mark}")

    print("\n".join(L))
    return 0


# ── CLI ──────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Manager watch control and snapshot gatherer")
    p.add_argument("--root", help="Hermes home override")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common_watch(sp):
        sp.add_argument("--profile", default=DEFAULT_PROFILE)
        sp.add_argument("--root", default=argparse.SUPPRESS)

    sp = sub.add_parser("start", help="start (or resume) the watch for a repo")
    common_watch(sp)
    sp.add_argument("--repo", required=True)
    sp.add_argument("--project", default=None)
    sp.add_argument("--interval", default=DEFAULT_INTERVAL)
    sp.set_defaults(func=cmd_start)

    sp = sub.add_parser("next", help="resume a paused watch ~30m from now")
    common_watch(sp)
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("--repo")
    g.add_argument("--job")
    sp.add_argument("--interval", default=DEFAULT_INTERVAL)
    sp.set_defaults(func=cmd_next)

    sp = sub.add_parser("block", help="pause the watch because something is blocked on the user")
    common_watch(sp)
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("--repo")
    g.add_argument("--job")
    sp.add_argument("--reason", default="")
    sp.set_defaults(func=lambda a: cmd_stop(a, "block"))

    sp = sub.add_parser("close", help="pause the watch because the work is done")
    common_watch(sp)
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("--repo")
    g.add_argument("--job")
    sp.add_argument("--reason", default="")
    sp.set_defaults(func=lambda a: cmd_stop(a, "close"))

    sp = sub.add_parser("status", help="show Manager watch jobs")
    common_watch(sp)
    sp.add_argument("--repo", default=None)
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("gather", help="read-only snapshot of live work")
    sp.add_argument("--repo", default=None)
    sp.add_argument("--window", type=int, default=45)
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--profile", default=DEFAULT_PROFILE)
    sp.add_argument("--root", default=argparse.SUPPRESS)
    sp.set_defaults(func=cmd_gather)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
