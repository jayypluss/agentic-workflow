#!/usr/bin/env python3
"""Provision a Hermes install from the public agentic-workflow baseline plus an
optional personal setup file.

Public baseline: `<this skill>/assets/setup-defaults.json` (shared skills library
policy, the public skills to import, the key lists used by `--capture`).
Personal data:   `<personal-repo>/agents/personal-setup.json` (root preferences,
plugins, per-profile config, memory entries, extra profiles, cron jobs, env key
names). No secrets are ever stored: `env` only checks that names exist.

Usage:
  python setup_hermes.py --check [--only SECTION ...] [--hermes-home PATH]
  python setup_hermes.py --apply [--only SECTION ...] [--hermes-home PATH]
  python setup_hermes.py --capture [--personal-repo PATH] [--hermes-home PATH]
  common: [--config PATH] [--repo PATH] [--personal-repo PATH] [--var KEY=VALUE ...]

Sections: root, plugins, skills, roster, profiles, cron, env (`all` = every section).

Machine-local repo locations and clone URLs come from the same config file as the
roster sync (`--config`, `$AGENTIC_WORKFLOW_CONFIG`, or `<hermes-home>/agent-roster-sync.json`).

Exit codes: 0 ok / nothing to do, 1 error, 2 drift or planned changes (--check).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

SECTIONS = ("root", "plugins", "skills", "roster", "profiles", "cron", "env")
DEFAULTS_FILE = "setup-defaults.json"
PERSONAL_SETUP = Path("agents") / "personal-setup.json"
DELIMITER = "\n\u00a7\n"  # Hermes memory entry delimiter
IGNORE_NAMES = {"__pycache__"}
IGNORE_SUFFIXES = (".pyc", ".pyo")

# Session-scoped variables that must not leak into a `hermes` child process.
_CLEAR_PREFIXES = ("HERMES_SESSION_", "HERMES_TURN_", "HERMES_UPDATE_")
_CLEAR_NAMES = {
    "HERMES_AGENT", "HERMES_CRON_SESSION", "HERMES_EXEC_ASK", "HERMES_UI_SESSION_ID",
    "HERMES_GATEWAY_BUSY_INPUT_MODE", "HERMES_GATEWAY_DETACHED", "HERMES_QUIET",
    "HERMES_MAX_ITERATIONS", "HERMES_STARTUP_WATCHDOG_TIMEOUT_S",
}


# ── Sibling skill reuse (agent-roster-sync owns home/repo/config resolution) ──

def locate_sync_agents() -> Path | None:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "agent-roster-sync" / "scripts" / "sync_agents.py",
        here.parents[3] / "skills" / "agent-roster-sync" / "scripts" / "sync_agents.py",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ── Hermes CLI ───────────────────────────────────────────────────────────────

def hermes_env(home: Path) -> dict:
    env = dict(os.environ)
    for k in list(env):
        if k.startswith(_CLEAR_PREFIXES) or k in _CLEAR_NAMES:
            env.pop(k, None)
    env["HERMES_HOME"] = str(home)
    return env


def run_hermes(home: Path, args: list[str], profile: str | None = None,
               timeout: int = 600, input_text: str | None = None) -> subprocess.CompletedProcess:
    exe = shutil.which("hermes")
    if not exe:
        raise SystemExit("`hermes` CLI not found on PATH")
    cmd = ([os.environ.get("COMSPEC", "cmd"), "/c", exe] if os.name == "nt" else [exe])
    if profile:
        cmd += ["-p", profile]
    cmd += args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          env=hermes_env(home), input=input_text)


def cli_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False)


def hermes_set(home: Path, profile: str | None, key: str, value) -> str:
    r = run_hermes(home, ["config", "set", key, cli_value(value)], profile=profile, timeout=120)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "hermes config set failed").strip()[:300])
    return "set"


class _Unset:
    def __repr__(self) -> str:
        return "UNSET"


UNSET = _Unset()


# ── YAML subset reader (Hermes-written config files only) ────────────────────

def _strip_comment(s: str) -> str:
    out: list[str] = []
    quote: str | None = None
    for ch in s:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif ch == "#" and (not out or out[-1] in " \t"):
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _scalar(v: str):
    v = v.strip()
    if v in ("", "~", "null", "Null", "NULL"):
        return None
    if v in ("true", "True", "TRUE"):
        return True
    if v in ("false", "False", "FALSE"):
        return False
    if len(v) >= 2 and v[0] == v[-1] == '"':
        try:
            return json.loads(v)
        except Exception:
            return v[1:-1]
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    if v.startswith("[") or v.startswith("{"):
        try:
            return json.loads(v)
        except Exception:
            if v == "[]":
                return []
            if v == "{}":
                return {}
            return v
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def flatten_yaml(text: str) -> dict:
    """Flatten a simple YAML document (maps, scalar lists, scalar values) into
    dotted key paths. Returns {} for anything it cannot represent."""
    out: dict = {}
    stack: list[tuple[int, str]] = []
    lines = text.splitlines()
    i, n = 0, len(lines)
    while i < n:
        raw = lines[i]
        i += 1
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        ind = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if line.startswith("- "):
            while stack and stack[-1][0] > ind:
                stack.pop()
            if not stack:
                continue
            path = ".".join(k for _, k in stack)
            if not isinstance(out.get(path), list):
                out[path] = []
            out[path].append(_scalar(_strip_comment(line[2:].strip())))
            # skip deeper lines belonging to this list item
            while i < n and lines[i].strip() and (len(lines[i]) - len(lines[i].lstrip(" "))) > ind:
                i += 1
            continue
        while stack and stack[-1][0] >= ind:
            stack.pop()
        if ":" not in line:
            continue
        key, _, rest = line.partition(":")
        key = key.strip().strip("\"'")
        rest = _strip_comment(rest.strip())
        path = ".".join([k for _, k in stack] + [key])
        if rest in ("|", ">", "|-", ">-", "|+", ">+"):
            blk: list[str] = []
            while i < n and (not lines[i].strip() or (len(lines[i]) - len(lines[i].lstrip(" "))) > ind):
                blk.append(lines[i].strip())
                i += 1
            out[path] = ("\n" if rest.startswith("|") else " ").join(blk).strip()
            continue
        if rest == "":
            stack.append((ind, key))
            out[path] = None
        else:
            out[path] = _scalar(rest)
    # drop None placeholders that actually have children or a list
    cleaned = {}
    for k, v in out.items():
        if v is None and (any(o.startswith(k + ".") for o in out) or isinstance(v, list)):
            continue
        if v is None and k not in out:
            continue
        cleaned[k] = v
    return cleaned


def read_config_file(path: Path) -> dict:
    try:
        return flatten_yaml(path.read_text(encoding="utf-8"))
    except OSError:
        return {}


def _loose(v):
    if isinstance(v, str):
        s = v.strip()
        if s.lower() in ("true", "false"):
            return s.lower() == "true"
        try:
            return float(s)
        except ValueError:
            return s
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    return v


def values_equal(a, b) -> bool:
    if a is UNSET:
        return False
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(values_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(values_equal(a[k], b[k]) for k in a)
    if isinstance(a, bool) or isinstance(b, bool):
        return _loose(a) is _loose(b) and isinstance(_loose(a), bool) and isinstance(_loose(b), bool)
    la, lb = _loose(a), _loose(b)
    if isinstance(la, float) and isinstance(lb, float):
        return la == lb
    return la == lb


# ── Templating ───────────────────────────────────────────────────────────────

VAR_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")


def render_template(value, ctx: dict[str, str]):
    """Expand ${VAR} in strings (recursively). Returns (value, missing_vars)."""
    if isinstance(value, str):
        missing: list[str] = []

        def sub(m):
            name = m.group(1)
            if name in ctx:
                return str(ctx[name])
            missing.append(name)
            return m.group(0)

        out = VAR_RE.sub(sub, value)
        return out, sorted(set(missing))
    if isinstance(value, list):
        res, miss = [], []
        for v in value:
            rv, mv = render_template(v, ctx)
            res.append(rv)
            miss.extend(mv)
        return res, sorted(set(miss))
    if isinstance(value, dict):
        res, miss = {}, []
        for k, v in value.items():
            rv, mv = render_template(v, ctx)
            res[k] = rv
            miss.extend(mv)
        return res, sorted(set(miss))
    return value, []


def build_context(home: Path, personal: dict, cli_vars: dict[str, str]) -> dict[str, str]:
    ctx: dict[str, str] = {
        "HERMES_HOME": home.as_posix(),
        "HOME": Path.home().as_posix(),
    }
    for k, v in (personal.get("vars") or {}).items():
        ctx[k] = str(v)
    for _ in range(6):
        changed = False
        for k, v in list(ctx.items()):
            new, missing = render_template(v, ctx)
            if not missing and new != v:
                ctx[k] = new
                changed = True
        if not changed:
            break
    ctx.update({k: v for k, v in cli_vars.items()})
    return ctx


def templatize(s, home: Path):
    """Replace machine paths with ${HERMES_HOME} / ${HOME} placeholders (capture).
    A string that carried a replaced root is normalised to forward slashes so the
    captured data is OS-neutral."""
    if not isinstance(s, str):
        return s
    replaced = False
    for var, root in (("${HERMES_HOME}", home), ("${HOME}", Path.home())):
        for variant in {str(root), root.as_posix(), str(root).replace("\\", "/"), str(root).replace("/", "\\")}:
            if variant and variant in s:
                s = s.replace(variant, var)
                replaced = True
    return s.replace("\\", "/") if replaced else s


def templatize_deep(v, home: Path):
    if isinstance(v, str):
        return templatize(v, home)
    if isinstance(v, list):
        return [templatize_deep(x, home) for x in v]
    if isinstance(v, dict):
        return {k: templatize_deep(x, home) for k, x in v.items()}
    return v


# ── Plan items ───────────────────────────────────────────────────────────────

@dataclass
class Item:
    section: str
    subject: str
    status: str  # ok | change | create | skip | warn | error
    detail: str = ""
    action: Callable[[], str] | None = field(default=None, repr=False)

    def line(self) -> str:
        mark = {"ok": "=", "change": "~", "create": "+", "skip": "!", "warn": "?", "error": "x"}[self.status]
        verb = {"ok": "ok", "change": "change", "create": "create", "skip": "skip",
                "warn": "check", "error": "error"}[self.status]
        d = f"  ({self.detail})" if self.detail else ""
        return f"{mark} {verb:6} {self.subject}{d}"


def dir_signature(path: Path) -> list[tuple[str, str]]:
    if not path.is_dir():
        return []
    sig = []
    for f in sorted(path.rglob("*")):
        if f.is_file() and not any(part in IGNORE_NAMES for part in f.parts) and f.suffix not in IGNORE_SUFFIXES:
            sig.append((f.relative_to(path).as_posix(), hashlib.sha256(f.read_bytes()).hexdigest()))
    return sig


def copy_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))


def load_job_file(path: Path) -> list[dict]:
    """Jobs recorded in a Hermes `cron/jobs.json`."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if isinstance(data, list):
        return [j for j in data if isinstance(j, dict)]
    if isinstance(data, dict):
        jobs = data.get("jobs", [])
        if isinstance(jobs, dict):
            jobs = list(jobs.values())
        if isinstance(jobs, list):
            return [j for j in jobs if isinstance(j, dict)]
    return []


def norm_slash(s: str) -> str:
    """Compare path separators loosely (Windows writes `\\`, templated data uses `/`)."""
    return s.replace("\\", "/")


def memory_entries(text: str) -> list[str]:
    return [e.strip() for e in re.split(r"\n\s*\u00a7\s*\n", text.replace("\r\n", "\n")) if e.strip()]


def memory_text(entries: list[str]) -> str:
    return DELIMITER.join(e.strip() for e in entries) + "\n"


# ── Section builders ─────────────────────────────────────────────────────────

def plan_config_keys(home: Path, want: dict, cfg_path: Path, ctx, section: str,
                     subject: str, profile: str | None) -> list[Item]:
    current = read_config_file(cfg_path) if cfg_path.is_file() else {}
    changed, unresolved = [], []
    for key, raw in want.items():
        desired, missing = render_template(raw, ctx)
        if missing:
            unresolved.append(f"{key} ({','.join(missing)})")
            continue
        cur = current.get(key, UNSET)
        if not values_equal(cur, desired):
            changed.append((key, desired, cur))
    items: list[Item] = []
    if unresolved:
        items.append(Item(section, subject, "skip", "unresolved: " + "; ".join(unresolved)))
    if not changed and not unresolved:
        items.append(Item(section, subject, "ok", f"{len(want)} keys"))
    elif changed:
        detail = ", ".join(k for k, _, _ in changed)

        def _apply(changes=changed, prof=profile):
            for key, value, _cur in changes:
                hermes_set(home, prof, key, value)
            return f"set {len(changes)} key(s)"

        items.append(Item(section, subject, "change", detail, _apply))
    return items


def plan_root(home: Path, personal: dict, defaults: dict, ctx, only: set[str]) -> list[Item]:
    items: list[Item] = []
    root = personal.get("root") or {}
    cfg = root.get("config") or {}
    if cfg:
        items += plan_config_keys(home, cfg, home / "config.yaml", ctx, "root", "root.config", None)
    # shared user memory (default profile + every named profile)
    user_memory = personal.get("user_memory") or []
    if user_memory:
        entries, missing = render_template(user_memory, ctx)
        if missing:
            items.append(Item("root", "user_memory", "skip", f"unresolved {','.join(missing)}"))
        else:
            targets = [home / "memories" / "USER.md"]
            if (home / "profiles").is_dir():
                targets += [p / "memories" / "USER.md" for p in sorted((home / "profiles").iterdir())
                            if p.is_dir() and not p.name.startswith(".")]
            want = memory_text(entries)
            bad = []
            for t in targets:
                cur = t.read_text(encoding="utf-8") if t.is_file() else ""
                if [norm_slash(e) for e in memory_entries(cur)] != [norm_slash(e) for e in entries]:
                    bad.append(t)
            if not bad:
                items.append(Item("root", "user_memory", "ok", f"{len(entries)} entries x {len(targets)} files"))
            else:
                def _write(targets=bad, want=want):
                    for t in targets:
                        t.parent.mkdir(parents=True, exist_ok=True)
                        t.write_text(want, encoding="utf-8")
                    return f"wrote {len(targets)} USER.md file(s)"
                items.append(Item("root", "user_memory", "change", f"{len(bad)} file(s) differ", _write))
    return items


def plan_plugins(home: Path, personal: dict, ctx, only: set[str]) -> list[Item]:
    items: list[Item] = []
    want = personal.get("plugins") or {}
    enabled_want = [str(x) for x in want.get("enabled") or []]
    disabled_want = [str(x) for x in want.get("disabled") or []]
    if not enabled_want and not disabled_want:
        return items
    cur = read_config_file(home / "config.yaml")
    cur_ok = isinstance(cur.get("plugins.enabled"), list)
    if not cur_ok:
        cur = {}
    enabled_cur = [str(x) for x in cur.get("plugins.enabled") or []]
    disabled_cur = [str(x) for x in cur.get("plugins.disabled") or []]
    to_enable = [p for p in enabled_want if p not in enabled_cur or p in disabled_cur]
    to_disable = [p for p in disabled_want if p not in disabled_cur or p in enabled_cur]
    if not to_enable and not to_disable:
        items.append(Item("plugins", "plugins", "ok", f"{len(enabled_cur)} enabled, {len(disabled_cur)} disabled"))
        return items

    def _apply(to_enable=to_enable, to_disable=to_disable):
        out = []
        for p in to_enable:
            r = run_hermes(home, ["plugins", "enable", p], timeout=180)
            out.append(f"enable {p}{'' if r.returncode == 0 else ' (failed: ' + (r.stderr or r.stdout or '').strip()[:80] + ')'}")
        for p in to_disable:
            r = run_hermes(home, ["plugins", "disable", p], timeout=180)
            out.append(f"disable {p}{'' if r.returncode == 0 else ' (failed)'}")
        return "; ".join(out)

    detail = ", ".join([f"+{p}" for p in to_enable] + [f"-{p}" for p in to_disable])
    items.append(Item("plugins", "plugins", "change", detail, _apply))
    return items


def plan_skills(home: Path, personal: dict, defaults: dict, general_repo: Path,
                personal_repo: Path | None, ctx) -> list[Item]:
    items: list[Item] = []
    imports: list[dict] = []
    d_sk = (defaults.get("skills") or {})
    for name, spec in (d_sk.get("import") or {}).items():
        imports.append({"name": name, "root": "general", "source": spec.get("source", f"skills/{name}"),
                        "category": spec.get("category", "general")})
    p_sk = (personal.get("skills") or {})
    for name, spec in (p_sk.get("import") or {}).items():
        src = spec.get("source", f"skills/{name}") if isinstance(spec, dict) else f"skills/{name}"
        cat = spec.get("category", "general") if isinstance(spec, dict) else "general"
        imports.append({"name": name, "root": "personal", "source": src, "category": cat})

    lib = home / "skills"
    for imp in imports:
        base = general_repo if imp["root"] == "general" else personal_repo
        if base is None:
            items.append(Item("skills", f"skill:{imp['name']}", "skip", "personal repo not configured"))
            continue
        src = base / imp["source"]
        dst = lib / imp["category"] / imp["name"]
        if not src.is_dir():
            items.append(Item("skills", f"skill:{imp['name']}", "skip", f"source missing: {src}"))
            continue
        sig_src, sig_dst = dir_signature(src), dir_signature(dst)
        if sig_dst == sig_src and dst.is_dir():
            items.append(Item("skills", f"skill:{imp['name']}", "ok", f"{imp['category']}/{imp['name']}"))
            continue
        status = "create" if not dst.is_dir() else "change"
        detail = "not installed" if status == "create" else "differs from source"
        items.append(Item("skills", f"skill:{imp['name']}", status, f"{imp['category']}/{imp['name']} ({detail})",
                          lambda s=src, d=dst: (copy_tree(s, d), f"copied {d.parent.name}/{d.name}")[1]))

    # shared-library wiring on every named profile
    mode = d_sk.get("library", "shared")
    if mode == "shared":
        want_lib = lib
        profiles_dir = home / "profiles"
        if profiles_dir.is_dir():
            for pdir in sorted(p for p in profiles_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
                handle = pdir.name
                subj = f"profile:{handle} skills-library"
                problems = []
                cfg = read_config_file(pdir / "config.yaml")
                want = {"skills.create_dir": want_lib.as_posix(),
                        "skills.external_dirs": [want_lib.as_posix()]}
                for k, v in want.items():
                    if not values_equal(cfg.get(k, UNSET), v):
                        problems.append(k)
                if not (pdir / ".no-bundled-skills").is_file():
                    problems.append("bundled-skills opt-out")
                seeded = []
                pskills = pdir / "skills"
                if pskills.is_dir():
                    seeded = sorted(d.name for d in pskills.iterdir()
                                    if d.is_dir() and not d.name.startswith("."))
                if seeded:
                    problems.append("seeded copies: " + ", ".join(seeded[:4]) + ("..." if len(seeded) > 4 else ""))
                if not problems:
                    items.append(Item("skills", subj, "ok", f"create_dir={want_lib.as_posix()}"))
                    continue

                def _wire(h=handle, pdir=pdir, seed=seeded, probs=problems):
                    msgs = []
                    cfg_now = read_config_file(pdir / "config.yaml")
                    want2 = {"skills.create_dir": want_lib.as_posix(),
                             "skills.external_dirs": [want_lib.as_posix()]}
                    for k, v in want2.items():
                        if not values_equal(cfg_now.get(k, UNSET), v):
                            hermes_set(home, h, k, v)
                            msgs.append(k)
                    if not (pdir / ".no-bundled-skills").is_file():
                        r = run_hermes(home, ["skills", "opt-out", "--remove", "--yes"], profile=h, timeout=180)
                        if r.returncode != 0:
                            raise RuntimeError((r.stderr or r.stdout or "skills opt-out failed").strip()[:200])
                        msgs.append("opt-out")
                    sk = pdir / "skills"
                    if sk.is_dir():
                        for d in sorted(sk.iterdir()):
                            if d.is_dir() and not d.name.startswith(".") and not list(d.rglob("SKILL.md")):
                                shutil.rmtree(d, ignore_errors=True)
                                msgs.append(f"pruned {d.name}")
                    return ", ".join(msgs)

                items.append(Item("skills", subj, "change", ", ".join(problems), _wire))
    return items


def plan_roster(home: Path, general_repo: Path, personal_repo: Path | None,
                sync_path: Path | None, args, mode: str) -> list[Item]:
    if sync_path is None:
        return [Item("roster", "roster", "skip", "agent-roster-sync script not found")]
    cmd = [sys.executable, str(sync_path), "--hermes-home", str(home)]
    if args.config:
        cmd += ["--config", args.config]
    cmd += ["--repo", str(general_repo)]
    if personal_repo is not None:
        cmd += ["--personal-repo", str(personal_repo)]
    if mode == "check":
        cmd.append("--check")
    r = subprocess.run(cmd, capture_output=True, text=True)
    tail = "\n".join((r.stdout or "").strip().splitlines()[-4:])
    summary = next((l for l in reversed((r.stdout or "").splitlines()) if "created=" in l), "")
    if r.returncode == 1:
        items = [Item("roster", "roster", "error", (r.stderr or r.stdout or "").strip()[:200])]
    elif mode == "check":
        if r.returncode == 2:
            items = [Item("roster", "roster", "change", summary or "roster drift",
                          lambda: "run with --apply (or agent-roster-sync directly)")]
        else:
            items = [Item("roster", "roster", "ok", summary or "in sync")]
    else:
        items = [Item("roster", "roster", "ok" if "errors=0" in summary else "error", summary or tail)]
    return items


def plan_profiles(home: Path, personal: dict, ctx, sync_mod) -> list[Item]:
    items: list[Item] = []
    profiles_dir = home / "profiles"
    defaults_cfg = (personal.get("profile_defaults") or {}).get("config") or {}
    per_profile = personal.get("profiles") or {}
    extra = personal.get("extra_profiles") or {}

    handles = set()
    if profiles_dir.is_dir():
        handles |= {p.name for p in profiles_dir.iterdir() if p.is_dir() and not p.name.startswith(".")}
    handles |= set(per_profile.keys())
    handles |= set(extra.keys())
    handles.discard("default")

    # extra profiles that do not exist yet
    for handle in sorted(extra):
        pdir = profiles_dir / handle
        exists = (pdir / "config.yaml").is_file() or (pdir / "SOUL.md").is_file()
        spec = extra[handle]
        if exists:
            continue
        desc = spec.get("description") or ""

        def _create(h=handle, spec=spec):
            r = run_hermes(home, ["profile", "create", h, "--description", str(spec.get("description") or "")], timeout=900)
            if r.returncode != 0:
                raise RuntimeError((r.stderr or r.stdout or "profile create failed").strip()[:200])
            pdir2 = home / "profiles" / h
            soul = spec.get("soul")
            if soul:
                (pdir2 / "SOUL.md").write_text(str(soul), encoding="utf-8")
            if sync_mod is not None and (spec.get("title") or spec.get("section_id")):
                _write_bots_meta(sync_mod, pdir2, spec)
            want_cfg, _ = render_template((extra.get(h) or {}).get("config") or {}, ctx)
            for key, value in want_cfg.items():
                hermes_set(home, h, key, value)
            mem = (extra.get(h) or {}).get("memory") or []
            if mem:
                entries, _ = render_template(mem, ctx)
                mp = pdir2 / "memories" / "MEMORY.md"
                mp.parent.mkdir(parents=True, exist_ok=True)
                mp.write_text(memory_text(entries), encoding="utf-8")
            return "created"

        items.append(Item("profiles", f"profile:{handle}", "create", desc[:80], _create))

    for handle in sorted(handles):
        pdir = profiles_dir / handle
        if not pdir.is_dir():
            continue
        want = dict(defaults_cfg)
        want.update((per_profile.get(handle) or {}).get("config") or {})
        want.update((extra.get(handle) or {}).get("config") or {})
        if want:
            items += plan_config_keys(home, want, pdir / "config.yaml", ctx, "profiles",
                                      f"profile:{handle} config", handle)
        # extra profile soul + meta
        spec = extra.get(handle) or {}
        if spec.get("soul"):
            soul_path = pdir / "SOUL.md"
            want_soul, missing = render_template(spec["soul"], ctx)
            cur_soul = soul_path.read_text(encoding="utf-8") if soul_path.is_file() else ""
            if missing:
                items.append(Item("profiles", f"profile:{handle} soul", "skip", f"unresolved {','.join(missing)}"))
            elif cur_soul.replace("\r\n", "\n").strip() != str(want_soul).strip():
                items.append(Item("profiles", f"profile:{handle} soul", "change", "SOUL.md differs",
                                  lambda p=soul_path, t=str(want_soul): (p.write_text(t, encoding="utf-8"), "wrote SOUL.md")[1]))
            else:
                items.append(Item("profiles", f"profile:{handle} soul", "ok", "SOUL.md"))
        # memory
        mem = (per_profile.get(handle) or {}).get("memory") or []
        if mem:
            entries, missing = render_template(mem, ctx)
            if missing:
                items.append(Item("profiles", f"profile:{handle} memory", "skip", f"unresolved {','.join(missing)}"))
            else:
                mpath = pdir / "memories" / "MEMORY.md"
                cur = mpath.read_text(encoding="utf-8") if mpath.is_file() else ""
                if [norm_slash(e) for e in memory_entries(cur)] != [norm_slash(e) for e in entries]:
                    want_txt = memory_text(entries)
                    items.append(Item("profiles", f"profile:{handle} memory", "change", f"{len(entries)} entries",
                                      lambda p=mpath, t=want_txt: (p.parent.mkdir(parents=True, exist_ok=True),
                                                                    p.write_text(t, encoding="utf-8"), "wrote MEMORY.md")[2]))
                else:
                    items.append(Item("profiles", f"profile:{handle} memory", "ok", f"{len(entries)} entries"))
    return items


def _write_bots_meta(sync_mod, pdir: Path, spec: dict) -> None:
    py = pdir / "profile.yaml"
    meta = sync_mod.read_profile_yaml(py) if py.is_file() else {"ui_meta": {}, "_ui_meta_revisions": {}}
    bots = (meta.get("ui_meta") or {}).get("hermes-bots") or {}
    bots = dict(bots)
    bots.setdefault("shape", "blobatar")
    if spec.get("title"):
        bots["title"] = spec["title"]
    if spec.get("section_id"):
        bots["sectionId"] = spec["section_id"]
    if spec.get("section_name"):
        bots["sectionName"] = spec["section_name"]
    meta.setdefault("description", spec.get("description") or "")
    meta["description_auto"] = False
    sync_mod.write_profile_yaml(py, meta, bots)


def plan_cron(home: Path, personal: dict, ctx) -> list[Item]:
    items: list[Item] = []
    scripts = personal.get("scripts") or {}
    for rel, content in scripts.items():
        target = home / rel
        want, missing = render_template(content, ctx)
        if missing:
            items.append(Item("cron", f"script:{rel}", "skip", f"unresolved {','.join(missing)}"))
            continue
        cur = target.read_text(encoding="utf-8") if target.is_file() else None
        if cur == want:
            items.append(Item("cron", f"script:{rel}", "ok", rel))
        else:
            items.append(Item("cron", f"script:{rel}", "create" if cur is None else "change", rel,
                              lambda t=target, w=want: (t.parent.mkdir(parents=True, exist_ok=True),
                                                         t.write_text(w, encoding="utf-8"), "wrote")[2]))

    jobs_by_profile = personal.get("cron") or {}
    for profile, jobs in jobs_by_profile.items():
        pdir = home / "profiles" / profile
        jf = (pdir / "cron" / "jobs.json") if profile != "default" else (home / "cron" / "jobs.json")
        existing = load_job_file(jf) if jf.is_file() else []
        by_name = {str(j.get("name")): j for j in existing}
        for job in jobs:
            name = str(job.get("name") or "")
            sched = str(job.get("schedule") or "")
            want_prompt, miss1 = render_template(job.get("prompt") or "", ctx)
            want_workdir, miss2 = render_template(job.get("workdir") or "", ctx)
            if miss1 or miss2:
                items.append(Item("cron", f"cron:{profile}/{name}", "skip", f"unresolved {','.join(miss1 + miss2)}"))
                continue
            want_skills = list(job.get("skills") or [])
            want_script = job.get("script")
            want_no_agent = bool(job.get("no_agent"))
            want_deliver = str(job.get("deliver") or "local")
            want_tz = job.get("timezone")
            cur = by_name.get(name)
            if cur is not None:
                diffs = []
                if str((cur.get("schedule") or {}).get("display") or cur.get("schedule_display") or "") != sched:
                    diffs.append("schedule")
                if norm_slash(str(cur.get("prompt") or "")) != norm_slash(want_prompt):
                    diffs.append("prompt")
                if list(cur.get("skills") or []) != want_skills:
                    diffs.append("skills")
                if (cur.get("script") or None) != (want_script or None):
                    diffs.append("script")
                if bool(cur.get("no_agent")) != want_no_agent:
                    diffs.append("no_agent")
                if str(cur.get("deliver") or "") != want_deliver:
                    diffs.append("deliver")
                if norm_slash(cur.get("workdir") or "") != norm_slash(want_workdir or ""):
                    diffs.append("workdir")
                if (cur.get("timezone") or "") != (want_tz or ""):
                    diffs.append("timezone")
                if diffs:
                    items.append(Item("cron", f"cron:{profile}/{name}", "change",
                                      ", ".join(diffs) + " (edit with `hermes -p " + profile + " cron edit`)", None))
                else:
                    items.append(Item("cron", f"cron:{profile}/{name}", "ok", sched))
                continue

            def _create(profile=profile, name=name, sched=sched, prompt=want_prompt, skills=want_skills,
                        script=want_script, no_agent=want_no_agent, deliver=want_deliver,
                        workdir=want_workdir, tz=want_tz):
                args = ["cron", "create", sched]
                if prompt:
                    args.append(prompt)
                args += ["--name", name, "--deliver", deliver]
                for s in skills:
                    args += ["--skill", s]
                if script:
                    args += ["--script", str(script)]
                if no_agent:
                    args.append("--no-agent")
                if workdir:
                    args += ["--workdir", workdir]
                if tz:
                    args += ["--timezone", str(tz)]
                prof = None if profile == "default" else profile
                r = run_hermes(home, args, profile=prof, timeout=180)
                if r.returncode != 0:
                    raise RuntimeError((r.stderr or r.stdout or "cron create failed").strip()[:200])
                return "created"

            items.append(Item("cron", f"cron:{profile}/{name}", "create", sched, _create))
    return items


def plan_env(home: Path, personal: dict) -> list[Item]:
    keys = [str(k) for k in (personal.get("env_keys") or [])]
    if not keys:
        return []
    env_path = home / ".env"
    present = set()
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if v.strip():
                present.add(k.strip())
    missing = [k for k in keys if k not in present]
    if missing:
        return [Item("env", "env.keys", "warn", "missing (names only): " + ", ".join(missing))]
    return [Item("env", "env.keys", "ok", f"{len(keys)} key(s) present")]


# ── Capture ──────────────────────────────────────────────────────────────────

def capture(home: Path, personal_repo: Path, defaults: dict, sync_mod,
            roster_handles: set[str]) -> dict:
    """Read the live machine's explicit settings (config files, profile dirs,
    cron/jobs.json, .env key names) into the personal setup data. File-based on
    purpose: `hermes config get` costs several seconds per call."""
    root_tree = read_config_file(home / "config.yaml")
    root_keys = list(defaults.get("root_keys") or [])
    existing_path = personal_repo / PERSONAL_SETUP
    existing = json.loads(existing_path.read_text(encoding="utf-8")) if existing_path.is_file() else {}
    for k in (existing.get("root", {}) or {}).get("config", {}):
        if k not in root_keys:
            root_keys.append(k)
    root_cfg = {}
    for k in root_keys:
        v = root_tree.get(k, UNSET)
        if v is not UNSET and v is not None:
            root_cfg[k] = templatize_deep(v, home)

    # profiles: common defaults + deltas from explicit values in each profile config
    profiles_dir = home / "profiles"
    per_file: dict[str, dict] = {}
    if profiles_dir.is_dir():
        for pdir in sorted(p for p in profiles_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
            tree = read_config_file(pdir / "config.yaml")
            if not tree and not (pdir / "SOUL.md").is_file():
                continue
            per_file[pdir.name] = {k: v for k, v in tree.items()
                                   if not k.startswith("_") and v is not None}
    roster_files = {h: t for h, t in per_file.items() if h in roster_handles} or per_file
    counts: dict[str, list] = {}
    for handle, tree in roster_files.items():
        for k, v in tree.items():
            counts.setdefault(k, []).append((handle, v))
    common: dict = {}
    for k, vals in counts.items():
        if len(vals) < max(1, int(0.8 * len(roster_files))):
            continue
        first = vals[0][1]
        if all(values_equal(v, first) for _, v in vals):
            common[k] = templatize_deep(first, home)
    profile_defaults = {"config": dict(sorted(common.items()))}

    profiles: dict = {}
    extra_profiles: dict = {}
    for handle, tree in per_file.items():
        delta = {}
        for k, v in tree.items():
            tv = templatize_deep(v, home)
            if k in common and values_equal(tv, common[k]):
                continue
            delta[k] = tv
        mem_path = profiles_dir / handle / "memories" / "MEMORY.md"
        mem = memory_entries(mem_path.read_text(encoding="utf-8")) if mem_path.is_file() else []
        if roster_handles and handle not in roster_handles:
            # an agent that lives only in Hermes: keep its SOUL.md, roster meta, config and memory
            pdir = profiles_dir / handle
            meta = sync_mod.read_profile_yaml(pdir / "profile.yaml") if (pdir / "profile.yaml").is_file() else {}
            bots = (meta.get("ui_meta") or {}).get("hermes-bots") or {}
            spec: dict = {}
            if meta.get("description"):
                spec["description"] = meta.get("description")
            for key, src in (("title", "title"), ("section_id", "sectionId"), ("section_name", "sectionName")):
                if bots.get(src):
                    spec[key] = bots[src]
            soul_p = pdir / "SOUL.md"
            if soul_p.is_file():
                spec["soul"] = templatize(soul_p.read_text(encoding="utf-8"), home)
            if delta:
                spec["config"] = dict(sorted(delta.items()))
            if mem:
                spec["memory"] = [templatize(e, home) for e in mem]
            extra_profiles[handle] = spec
            continue
        entry = {}
        if delta:
            entry["config"] = dict(sorted(delta.items()))
        if mem:
            entry["memory"] = [templatize(e, home) for e in mem]
        if entry:
            profiles[handle] = entry

    user_mem_path = home / "memories" / "USER.md"
    user_memory = (memory_entries(user_mem_path.read_text(encoding="utf-8"))
                   if user_mem_path.is_file() else [])
    if not user_memory and per_file:
        first = sorted(profiles_dir.iterdir())[0]
        p = first / "memories" / "USER.md"
        if p.is_file():
            user_memory = memory_entries(p.read_text(encoding="utf-8"))
    user_memory = [templatize(e, home) for e in user_memory]

    # plugins
    plug_enabled = root_tree.get("plugins.enabled")
    plug_disabled = root_tree.get("plugins.disabled")
    plugins = {}
    if isinstance(plug_enabled, list) and plug_enabled:
        plugins["enabled"] = [str(x) for x in plug_enabled]
    if isinstance(plug_disabled, list) and plug_disabled:
        plugins["disabled"] = [str(x) for x in plug_disabled]

    # skills mirrored in the personal repo
    skills_import = {}
    pskills = personal_repo / "skills"
    lib = home / "skills"
    public_imports = set((defaults.get("skills") or {}).get("import") or {})
    if pskills.is_dir():
        for sdir in sorted(p for p in pskills.iterdir() if (p / "SKILL.md").is_file()):
            if sdir.name in public_imports:
                continue
            cat = "general"
            if lib.is_dir():
                for c in lib.iterdir():
                    if (c / sdir.name).is_dir():
                        cat = c.name
                        break
            skills_import[sdir.name] = {"source": f"skills/{sdir.name}", "category": cat}

    # cron jobs + their scripts
    cron: dict[str, list] = {}
    scripts: dict[str, str] = {}
    job_files = []
    if (home / "cron" / "jobs.json").is_file() and load_job_file(home / "cron" / "jobs.json"):
        job_files.append(("default", home / "cron" / "jobs.json"))
    if profiles_dir.is_dir():
        for pdir in sorted(p for p in profiles_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
            jf = pdir / "cron" / "jobs.json"
            if jf.is_file() and load_job_file(jf):
                job_files.append((pdir.name, jf))
    for profile, jf in job_files:
        out = []
        for j in load_job_file(jf):
            item = {
                "name": j.get("name"),
                "schedule": (j.get("schedule") or {}).get("display") or j.get("schedule_display") or "",
                "deliver": j.get("deliver") or "local",
            }
            if j.get("prompt"):
                item["prompt"] = templatize(j.get("prompt"), home)
            if j.get("skills"):
                item["skills"] = list(j.get("skills") or [])
            if j.get("script"):
                item["script"] = j.get("script")
                for cand in (home / "profiles" / profile / "scripts" / j["script"],
                             home / "scripts" / j["script"], home / "cron" / "scripts" / j["script"]):
                    if cand.is_file():
                        rel = cand.relative_to(home).as_posix()
                        scripts[rel] = templatize(cand.read_text(encoding="utf-8"), home)
                        break
            if j.get("no_agent"):
                item["no_agent"] = True
            if j.get("workdir"):
                item["workdir"] = templatize(str(j.get("workdir")), home)
            if j.get("timezone"):
                item["timezone"] = j.get("timezone")
            out.append(item)
        if out:
            cron[profile] = out

    # env key names only
    env_keys = []
    env_path = home / ".env"
    if env_path.is_file():
        seen = set()
        for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            k = k.strip()
            if v.strip() and k not in seen:
                seen.add(k)
                env_keys.append(k)

    data = {
        "version": 1,
        "vars": existing.get("vars") or {},
        "root": {"config": root_cfg},
        "user_memory": user_memory,
        "plugins": plugins,
        "skills": {"import": skills_import},
        "profile_defaults": profile_defaults,
        "profiles": profiles,
        "cron": cron,
    }
    if extra_profiles:
        data["extra_profiles"] = extra_profiles
    if scripts:
        data["scripts"] = scripts
    if env_keys:
        data["env_keys"] = sorted(env_keys)
    return data


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="report drift, write nothing")
    ap.add_argument("--apply", action="store_true", help="apply the plan through the hermes CLI")
    ap.add_argument("--capture", action="store_true", help="write agents/personal-setup.json from this machine")
    ap.add_argument("--only", action="append", default=[], help="limit to sections (repeatable): " + ", ".join(SECTIONS))
    ap.add_argument("--hermes-home", help="Hermes home dir (default $HERMES_HOME)")
    ap.add_argument("--config", help="roster-sync config file (default $AGENTIC_WORKFLOW_CONFIG or <hermes-home>/agent-roster-sync.json)")
    ap.add_argument("--repo", help="path to the general definitions repo")
    ap.add_argument("--personal-repo", help="path to the personal companion repo")
    ap.add_argument("--var", action="append", default=[], metavar="KEY=VALUE", help="override a template variable")
    args = ap.parse_args()

    if not (args.check or args.apply or args.capture):
        ap.error("pass one of --check, --apply or --capture")

    skill_dir = Path(__file__).resolve().parent.parent
    defaults_path = skill_dir / "assets" / DEFAULTS_FILE
    if not defaults_path.is_file():
        raise SystemExit(f"baseline not found: {defaults_path}")
    defaults = json.loads(defaults_path.read_text(encoding="utf-8"))

    sync_path = locate_sync_agents()
    sync_mod = load_module("agent_roster_sync", sync_path) if sync_path else None
    if sync_mod is None:
        raise SystemExit("agent-roster-sync skill not found next to hermes-setup (needed for home/repo resolution)")

    home = sync_mod.hermes_home(args.hermes_home)
    config, config_path = sync_mod.load_config(args.config, home)
    general_repo = Path(args.repo).expanduser() if args.repo else None
    personal_repo = Path(args.personal_repo).expanduser() if args.personal_repo else None
    if general_repo is None:
        try:
            general_repo = sync_mod.find_repo(None, config)
        except SystemExit:
            general_repo = None
    if personal_repo is None:
        personal_repo = sync_mod.find_personal_repo(None, general_repo, config)

    personal_path = (personal_repo / PERSONAL_SETUP) if personal_repo else None
    personal = {}
    if personal_path and personal_path.is_file():
        personal = json.loads(personal_path.read_text(encoding="utf-8"))

    cli_vars = {}
    for kv in args.var:
        if "=" not in kv:
            raise SystemExit(f"--var expects KEY=VALUE, got: {kv}")
        k, _, v = kv.partition("=")
        cli_vars[k.strip()] = v

    ctx = build_context(home, personal, cli_vars)

    print(f"home:          {home}")
    print(f"baseline:      {defaults_path}")
    print(f"config:        {config_path if config_path else '- (none)'}")
    print(f"general repo:  {general_repo if general_repo else '- (not resolved)'}")
    print(f"personal repo: {personal_repo if personal_repo else '- (none)'}")
    print(f"personal data: {personal_path if personal_path and personal_path.is_file() else '- (none)'}")

    if args.capture:
        if personal_repo is None:
            raise SystemExit("--capture needs a personal companion repo (--personal-repo or agent-roster-sync.json)")
        roster_handles: set[str] = set()
        if general_repo is not None:
            try:
                roster_handles = {d["handle"] for d in sync_mod.parse_definitions(general_repo, personal_repo)}
            except SystemExit:
                roster_handles = set()
        data = capture(home, personal_repo, defaults, sync_mod, roster_handles)
        out_path = personal_repo / PERSONAL_SETUP
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        home_s = str(Path.home())
        leak = [k for k, v in data.items() if home_s in json.dumps(v)]
        print(f"\ncaptured -> {out_path}")
        print(f"  root keys: {len(data['root']['config'])} | plugins: "
              f"{len(data.get('plugins', {}).get('enabled', []))} enabled | "
              f"skills: {len(data['skills']['import'])} | profiles: {len(data['profiles'])} | "
              f"cron: {sum(len(v) for v in data['cron'].values())} | env_keys: {len(data.get('env_keys', []))}")
        if leak:
            print(f"! absolute home path still appears in sections: {', '.join(leak)}")
        return 0

    only = {s for s in args.only} or set(SECTIONS)
    if "all" in only:
        only = set(SECTIONS)
    unknown = only - set(SECTIONS)
    if unknown:
        raise SystemExit(f"unknown section(s): {', '.join(sorted(unknown))}")

    items: list[Item] = []
    if "root" in only:
        items += plan_root(home, personal, defaults, ctx, only)
    if "plugins" in only:
        items += plan_plugins(home, personal, ctx, only)
    if "skills" in only:
        items += plan_skills(home, personal, defaults, general_repo if general_repo else Path("."),
                             personal_repo, ctx)
    if "roster" in only:
        items += plan_roster(home, general_repo if general_repo else Path("."), personal_repo,
                             sync_path, args, "check" if args.check else "apply")
    if "profiles" in only:
        items += plan_profiles(home, personal, ctx, sync_mod)
    if "cron" in only:
        items += plan_cron(home, personal, ctx)
    if "env" in only:
        items += plan_env(home, personal)

    if not personal:
        print("! no personal setup file found — only the public baseline applies")

    print()
    for it in items:
        print(it.line())

    counts = {k: sum(1 for i in items if i.status == k) for k in ("ok", "change", "create", "skip", "warn", "error")}
    pending = counts["change"] + counts["create"]

    if args.apply:
        applied = 0
        for it in items:
            if it.status in ("change", "create") and it.action is not None:
                try:
                    msg = it.action()
                    it.status = "ok"
                    it.detail = msg or "applied"
                    applied += 1
                except Exception as exc:  # noqa: BLE001
                    it.status = "error"
                    it.detail = str(exc)[:200]
        print()
        for it in items:
            if it.status == "error":
                print(it.line())
        counts = {k: sum(1 for i in items if i.status == k) for k in ("ok", "change", "create", "skip", "warn", "error")}
        print(f"\napplied={applied} ok={counts['ok']} change={counts['change']} create={counts['create']} "
              f"skip={counts['skip']} warn={counts['warn']} error={counts['error']}")
        return 1 if counts["error"] else 0

    print(f"\nok={counts['ok']} change={counts['change']} create={counts['create']} "
          f"skip={counts['skip']} warn={counts['warn']} error={counts['error']}")
    return 2 if pending else 0


if __name__ == "__main__":
    sys.exit(main())
