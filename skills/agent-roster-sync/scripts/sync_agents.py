#!/usr/bin/env python3
"""Two-way sync between Hermes agents and the agent definitions.

Forward (default): definitions -> Hermes profiles. Creates missing profiles (agents)
and updates existing ones from the general definitions repo
(`<general-repo>/agents/general-agents-definitions.md`) and, when a personal
definitions repo is configured, its `agents/personal-agents-definitions.md`.

Reverse (`--push`): Hermes profiles -> definitions. Adds a definition block for every
Hermes agent that is not defined yet, in the repo that owns its section (personal
section -> personal repo, anything else -> general repo), writing the matching
persona asset, the harness roster row and a log entry, and with `--update-existing`
also reflects drifted title/role/section/persona back into the definitions.

Usage:
  python sync_agents.py [--repo PATH] [--personal-repo PATH] [--config PATH]
                        [--hermes-home PATH] [--dry-run] [--check] [--only HANDLE ...]
  python sync_agents.py --push [--update-existing] [--dry-run] [--only HANDLE ...]

Machine-local repo locations and clone URLs come from the config file
(`--config`, `$AGENTIC_WORKFLOW_CONFIG`, or `<hermes-home>/agent-roster-sync.json`),
then from environment variables, then from local discovery — the script itself holds
no user paths or URLs. The shared SOUL.md blocks live in `assets/blocks.json`.

Exit codes: 0 ok, 1 error, 2 drift/changes detected with --check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

GENERAL_DEF_FILE = "general-agents-definitions.md"
PERSONAL_DEF_FILE = "personal-agents-definitions.md"
GENERAL_PERSONAS = Path("skills") / "agent-roster-sync" / "assets" / "personas.json"
PERSONAL_PERSONAS = Path("agents") / "personal-agents-personas.json"

# Machine-local configuration (paths, clone URLs) lives outside the repo.
CONFIG_FILE = "agent-roster-sync.json"
ENV_GENERAL_REPO = "AGENTIC_WORKFLOW_REPO"
ENV_PERSONAL_REPO = "AGENTIC_WORKFLOW_PERSONAL_REPO"
ENV_CONFIG = "AGENTIC_WORKFLOW_CONFIG"
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
BLOCKS_FILE = "blocks.json"

SECTION_BY_GROUP = {
    "generalists": ("generalists", "Generalists"),
    "specialists": ("specialists", "Specialists"),
    "dev loop": ("dev-loop", "Dev Loop"),
}
PERSONAL_SECTION = ("personal", "Personal")

# ── Prompt blocks (data) ─────────────────────────────────────────────────────

REQUIRED_BLOCKS = ("working_rules", "compact_rules", "dev_loop_team", "dev_standards_awareness")
RULES_ALIASES = {"personal": "compact"}


def load_blocks(path: Path | None = None) -> dict[str, str]:
    """Load the shared SOUL.md blocks from the skill's `assets/blocks.json`.

    The text is data so a fork can adjust the shared instructions (working rules, the
    compact rules profile, the Dev Loop team list and the standards map) without editing
    the sync logic. Edit the repo copy of the skill, then refresh the installed copy."""
    p = path or (ASSETS_DIR / BLOCKS_FILE)
    if not p.is_file():
        raise SystemExit(f"prompt blocks file not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"prompt blocks file {p} is not valid JSON: {exc}") from exc
    missing = [k for k in REQUIRED_BLOCKS if not str(data.get(k, "")).strip()]
    if missing:
        raise SystemExit(f"prompt blocks file {p} is missing: {', '.join(missing)}")
    return {k: str(data[k]) for k in REQUIRED_BLOCKS}


def norm_rules(value) -> str:
    """Canonical rules profile: `work` (default) or `compact` (`personal` is an alias)."""
    v = str(value or "work").strip().lower()
    v = RULES_ALIASES.get(v, v)
    return v if v in ("work", "compact") else "work"


BLOCKS = load_blocks()
WORKING_RULES = BLOCKS["working_rules"]
COMPACT_RULES = BLOCKS["compact_rules"]
DEV_LOOP_TEAM = BLOCKS["dev_loop_team"]
DEV_STANDARDS_AWARENESS = BLOCKS["dev_standards_awareness"]


# ── Locations ────────────────────────────────────────────────────────────────

def hermes_home(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("HERMES_HOME")
    if env:
        return Path(env)
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "hermes"
    return Path.home() / ".hermes"


def load_config(explicit: str | None = None, home: Path | None = None) -> tuple[dict, Path | None]:
    """Read the machine-local roster config: `general_repo`, `personal_repo` (paths) and
    `general_repo_url`, `personal_repo_url` (clone hints). Resolved from `--config PATH`,
    `$AGENTIC_WORKFLOW_CONFIG`, else `agent-roster-sync.json` in the Hermes home (or in the
    Hermes root above `profiles/` when the home is a profile directory). Returns
    (`{}`, None) when no config file exists; every key is optional."""
    candidates: list[Path] = []
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_file():
            raise SystemExit(f"config file not found: {p}")
        candidates.append(p)
    elif os.environ.get(ENV_CONFIG):
        candidates.append(Path(os.environ[ENV_CONFIG]).expanduser())
    else:
        if home is not None:
            candidates.append(home / CONFIG_FILE)
            if home.parent.name == "profiles":
                candidates.append(home.parent.parent / CONFIG_FILE)
        else:
            candidates.append(Path.home() / ".hermes" / CONFIG_FILE)
    for p in candidates:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"config file {p} is not valid JSON: {exc}") from exc
            if not isinstance(data, dict):
                raise SystemExit(f"config file {p} must hold a JSON object")
            return data, p
    return {}, None


def find_repo(explicit: str | None = None, config: dict | None = None) -> Path:
    """Resolve the general definitions repo: --repo, $AGENTIC_WORKFLOW_REPO, the config
    file's `general_repo`, the directory this skill lives in (scripts/ ->
    agent-roster-sync/ -> skills/ -> repo), the current directory or an ancestor, then
    `~/agentic-workflow`."""
    cfg = config or {}
    candidates: list[Path | None] = [Path(explicit).expanduser() if explicit else None]
    for value in (os.environ.get(ENV_GENERAL_REPO), cfg.get("general_repo")):
        if value:
            candidates.append(Path(str(value)).expanduser())
    skill_repo = Path(__file__).resolve().parent.parent.parent.parent
    candidates.append(skill_repo)
    cwd = Path.cwd().resolve()
    candidates.extend([cwd, *cwd.parents])
    candidates.append(Path.home() / "agentic-workflow")
    for c in candidates:
        if c and (c / "agents" / GENERAL_DEF_FILE).is_file():
            return c
    hint = ""
    if cfg.get("general_repo_url"):
        hint = f"Clone it with: git clone {cfg['general_repo_url']} <path>\n"
    raise SystemExit(
        "general definitions repo not found (no agents/general-agents-definitions.md).\n"
        f"Pass --repo PATH, set {ENV_GENERAL_REPO}, or add \"general_repo\" to "
        f"{CONFIG_FILE} in your Hermes home.\n{hint}"
    )


def find_personal_repo(explicit: str | None = None, general_repo: Path | None = None,
                       config: dict | None = None) -> Path | None:
    """Resolve the optional personal definitions repo: --personal-repo,
    $AGENTIC_WORKFLOW_PERSONAL_REPO, the config file's `personal_repo`, a sibling
    `personal-agentic-workflow` directory next to the general repo, then
    `~/personal-agentic-workflow`. Returns None when no personal repo exists (general
    definitions only)."""
    cfg = config or {}
    candidates: list[Path | None] = [Path(explicit).expanduser() if explicit else None]
    for value in (os.environ.get(ENV_PERSONAL_REPO), cfg.get("personal_repo")):
        if value:
            candidates.append(Path(str(value)).expanduser())
    if general_repo is not None:
        candidates.append(general_repo.parent / "personal-agentic-workflow")
    candidates.append(Path.home() / "personal-agentic-workflow")
    for c in candidates:
        if c and (c / "agents" / PERSONAL_DEF_FILE).is_file():
            return c
    return None


# ── Definitions parsing ──────────────────────────────────────────────────────

def is_heading(line: str) -> bool:
    return line.lstrip().startswith("#")


def parse_definition_file(path: Path, personal: bool, scope: str) -> list[dict]:
    """Parse one definitions file into agent dicts (scope is 'general' or 'personal')."""
    out: list[dict] = []
    group = ""
    cur: dict | None = None
    in_desc = False
    desc_lines: list[str] = []

    def flush(agent: dict | None, lines: list[str]) -> None:
        if not agent:
            return
        agent["role"] = re.sub(r"\n{3,}", "\n\n", "\n".join(lines).strip()).strip()
        if agent["title"].lower().endswith(" agent"):
            agent["title"] = re.sub(r"\s+Agent$", "", agent["title"])
        if personal:
            agent["section_id"], agent["section_name"] = PERSONAL_SECTION
        else:
            key = agent["group"].strip().lower()
            agent["section_id"], agent["section_name"] = SECTION_BY_GROUP.get(
                key, (re.sub(r"[^a-z0-9]+", "-", key).strip("-"), agent["group"]))
        out.append(agent)

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if re.match(r"^#{1,2}\s+", line):
            # a top-level/section heading (e.g. `## Related`) closes the current agent block
            if cur is not None:
                flush(cur, desc_lines)
            cur, desc_lines, in_desc = None, [], False
            continue
        if re.match(r"^###\s+", line):
            group = line[4:].strip()
            if cur is not None:
                flush(cur, desc_lines)
                cur, desc_lines, in_desc = None, [], False
            continue
        if re.match(r"^####\s+", line):
            if cur is not None:
                flush(cur, desc_lines)
            cur = {"title": line[5:].strip(), "handle": "", "role": "", "file": path.name,
                   "group": group, "scope": scope}
            desc_lines, in_desc = [], False
            continue
        if cur is None:
            continue
        m = re.match(r"^- \*\*Name:\*\*\s*(.+?)\s*$", line)
        if m:
            cur["title"] = m.group(1).strip()
            in_desc = False
            continue
        m = re.match(r"^- \*\*Handle:\*\*\s*`?@?([A-Za-z0-9_-]+)`?\s*$", line)
        if m:
            cur["handle"] = m.group(1).strip().lower()
            in_desc = False
            continue
        m = re.match(r"^- \*\*Description:?\*\*:?\s*(.*)$", line)
        if m:
            in_desc = True
            rest = m.group(1).strip()
            if rest:
                desc_lines.append(rest)
            continue
        if in_desc:
            desc_lines.append(line)
    if cur is not None:
        flush(cur, desc_lines)
    return out


def parse_definitions(general_repo: Path, personal_repo: Path | None = None) -> list[dict]:
    """Parse the general definitions repo and, when given, the personal definitions repo."""
    out: list[dict] = []
    gp = general_repo / "agents" / GENERAL_DEF_FILE
    if gp.is_file():
        out += parse_definition_file(gp, False, "general")
    else:
        print(f"! missing definition file: {gp}")
    if personal_repo is not None:
        pp = personal_repo / "agents" / PERSONAL_DEF_FILE
        if pp.is_file():
            out += parse_definition_file(pp, True, "personal")
        else:
            print(f"! missing definition file: {pp}")
    missing = [a["title"] for a in out if not a["handle"] or not a["role"]]
    if missing:
        print(f"! definitions without handle/description: {', '.join(missing)}")
    return [a for a in out if a["handle"] and a["role"]]


# ── Persona assets ───────────────────────────────────────────────────────────

def persona_paths(general_repo: Path, personal_repo: Path | None) -> tuple[Path, Path | None]:
    gen = general_repo / GENERAL_PERSONAS
    per = (personal_repo / PERSONAL_PERSONAS) if personal_repo is not None else None
    return gen, per


def load_personas(gen_path: Path, per_path: Path | None, skill_dir: Path) -> dict:
    """Merge persona assets: general entries from the general repo's skill assets
    (falling back to the installed skill copy) and personal entries from the personal
    repo's `agents/personal-agents-personas.json` when present."""
    merged: dict = {}
    gp = gen_path if gen_path.is_file() else skill_dir / "assets" / "personas.json"
    if gp.is_file():
        merged.update(json.loads(gp.read_text(encoding="utf-8")))
        print(f"personas (general):  {gp}")
    else:
        print(f"! no general persona assets found (looked for {gen_path})")
    if per_path is not None and per_path.is_file():
        merged.update(json.loads(per_path.read_text(encoding="utf-8")))
        print(f"personas (personal): {per_path}")
    return merged


def write_persona_updates(gen_path: Path, per_path: Path | None, updates: list[tuple[str, dict, str]]) -> None:
    """Write pushed persona fields to the repo file that owns each handle and drop a
    stale copy of the handle from the other file."""
    files: dict[str, Path] = {"general": gen_path}
    if per_path is not None:
        files["personal"] = per_path
    data = {k: (json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}) for k, p in files.items()}
    for handle, fields, scope in updates:
        for k, d in data.items():
            if k == scope:
                d.setdefault(handle, {}).update(fields)
            else:
                d.pop(handle, None)
    for k, p in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data[k], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def default_summary(role: str) -> str:
    first = role.split("\n\n")[0].replace("\n", " ").strip()
    first = re.sub(r"^[-*]\s*", "", first)
    return first if len(first) <= 200 else first[:197].rstrip() + "..."


def render_soul(defn: dict, persona: dict) -> str:
    title, handle = defn["title"], defn["handle"]
    extras = (persona.get("extras") or "").strip()
    parts = [
        f"# {title}",
        f"You are **{title}** (`@{handle}`), the {title} agent in the user's agentic workflow.",
        "## Role",
        defn["role"],
    ]
    if extras:
        parts.append(extras)
    if defn.get("section_id") == "dev-loop":
        parts.append(DEV_LOOP_TEAM)
    if persona.get("dev_standards"):
        parts.append(DEV_STANDARDS_AWARENESS)
    parts.append(COMPACT_RULES if norm_rules(persona.get("rules")) == "compact" else WORKING_RULES)
    return "\n\n".join(p.rstrip() for p in parts) + "\n"


def desired_meta(defn: dict, persona: dict, existing_bots: dict, created_ts: int) -> dict:
    bots = {
        "title": defn["title"],
        "sectionId": defn["section_id"],
        "sectionName": defn["section_name"],
    }
    base = {"shape": "blobatar"}
    base.update({k: v for k, v in existing_bots.items() if k in {"shape", "color", "created", "hidden", "pinned", "screenAutoOpen", "imageKind"}})
    base.update(bots)
    base.setdefault("created", created_ts)
    return {
        "description": persona.get("summary") or default_summary(defn["role"]),
        "description_auto": False,
        "bots": base,
    }


# ── Minimal profile.yaml read/write (flat keys + ui_meta.hermes-bots map) ────

def _yaml_scalar(v: str):
    v = v.strip()
    if v == "":
        return ""
    if v in ("true", "false"):
        return v == "true"
    if v in ("null", "~"):
        return None
    if v.startswith('"') and v.endswith('"'):
        try:
            return json.loads(v)
        except Exception:
            return v.strip('"')
    if v.startswith("'") and v.endswith("'"):
        return v[1:-1].replace("''", "'")
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def read_profile_yaml(path: Path) -> dict:
    data: dict = {}
    bots: dict = {}
    section = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0 and ":" in line:
            k, _, v = line.partition(":")
            if k.strip() in ("ui_meta", "_ui_meta_revisions"):
                section = k.strip()
                if section == "ui_meta":
                    data.setdefault("ui_meta", {})
                else:
                    data.setdefault("_ui_meta_revisions", {})
                continue
            section = None
            data[k.strip()] = _yaml_scalar(v)
        elif indent == 2 and section in ("ui_meta", "_ui_meta_revisions"):
            k, _, v = line.partition(":")
            section2 = k.strip()
            if section == "ui_meta":
                data["ui_meta"].setdefault(section2, {})
            else:
                data.setdefault("_ui_meta_revisions", {})[section2] = _yaml_scalar(v)
        elif indent == 4 and section == "ui_meta":
            if ":" in line:
                k, _, v = line.partition(":")
                for ns, val in list(data.get("ui_meta", {}).items()):
                    if isinstance(val, dict):
                        val[k.strip()] = _yaml_scalar(v)
    data["ui_meta"] = data.get("ui_meta", {})
    data["_ui_meta_revisions"] = data.get("_ui_meta_revisions", {})
    return data


def _emit(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if v is None:
        return "null"
    return json.dumps(str(v), ensure_ascii=False)


def write_profile_yaml(path: Path, data: dict, bots_meta: dict) -> None:
    lines: list[str] = []
    skip = {"ui_meta", "_ui_meta_revisions"}
    for k, v in data.items():
        if k in skip or isinstance(v, (dict, list)):
            continue
        lines.append(f"{k}: {_emit(v)}")
    # ui_meta: keep other namespaces, replace hermes-bots
    ui = {k: v for k, v in (data.get("ui_meta") or {}).items() if k != "hermes-bots"}
    lines.append("ui_meta:")
    if ui:
        for ns, val in ui.items():
            if isinstance(val, dict):
                lines.append(f"  {ns}:")
                for k, v in val.items():
                    lines.append(f"    {k}: {_emit(v)}")
            else:
                lines.append(f"  {ns}: {_emit(val)}")
    lines.append("  hermes-bots:")
    for k, v in bots_meta.items():
        lines.append(f"    {k}: {_emit(v)}")
    revisions = dict(data.get("_ui_meta_revisions") or {})
    # bump the hermes-bots revision so desktop clients re-read the change
    try:
        revisions["hermes-bots"] = int(revisions.get("hermes-bots", 0)) + 1
    except Exception:
        revisions["hermes-bots"] = 1
    lines.append("_ui_meta_revisions:")
    for k, v in revisions.items():
        lines.append(f"  {k}: {_emit(v)}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ── Git history ──────────────────────────────────────────────────────────────

def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def repo_changes_since(repo: Path, last: str | None) -> dict:
    info = {"head": git(repo, "rev-parse", "HEAD"), "log": "", "stat": ""}
    if not info["head"]:
        return info
    rng = f"{last}..HEAD" if last else "HEAD"
    info["log"] = git(repo, "log", "--oneline", rng, "--", "agents/")
    info["stat"] = git(repo, "diff", "--stat", rng, "--", "agents/") if last else ""
    return info


# ── Reverse sync: Hermes agents -> repo definitions ──────────────────────────

def norm_text(s: str) -> str:
    """Trim trailing whitespace and collapse blank-line runs (for comparisons)."""
    lines = [l.rstrip() for l in (s or "").strip().splitlines()]
    out: list[str] = []
    blank = False
    for l in lines:
        if l == "":
            blank = True
            continue
        if blank and out:
            out.append("")
        blank = False
        out.append(l)
    return "\n".join(out).strip()


def section_body(block: str) -> str:
    """Body of a `## Heading` markdown block (text after the first line)."""
    parts = block.split("\n", 1)
    return parts[1].strip() if len(parts) > 1 else ""


WORKING_BODY = section_body(WORKING_RULES)
COMPACT_BODY = section_body(COMPACT_RULES)


def soul_sections(soul: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    cur: str | None = None
    buf: list[str] = []
    for line in soul.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if cur is not None:
                sections.append((cur, "\n".join(buf).strip()))
            cur, buf = m.group(1).strip(), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        sections.append((cur, "\n".join(buf).strip()))
    return sections


def extract_from_profile(pdir: Path, slug: str) -> dict:
    """Read a Hermes agent (profile dir) back into definition fields.

    Title comes from profile.yaml ui_meta.hermes-bots.title (fallback display_name,
    then the handle), summary from profile.yaml description, section from the
    ui_meta sectionId/sectionName, Role from SOUL.md `## Role`, and persona extras
    from the custom SOUL sections between Role and the standard blocks."""
    py = pdir / "profile.yaml"
    meta = read_profile_yaml(py) if py.is_file() else {}
    bots = (meta.get("ui_meta") or {}).get("hermes-bots") or {}
    soul = (pdir / "SOUL.md").read_text(encoding="utf-8") if (pdir / "SOUL.md").is_file() else ""

    title = str(bots.get("title") or meta.get("display_name") or "").strip() or slug.replace("-", " ").title()
    summary = str(meta.get("description") or "").strip()
    section_id = str(bots.get("sectionId") or "").strip()
    section_name = str(bots.get("sectionName") or "").strip()

    role = ""
    extras_parts: list[str] = []
    dev_standards = False
    dev_loop = False
    rules = "work"
    for name, body in soul_sections(soul):
        low = name.strip().lower()
        if low == "role" and not role:
            role = body.strip()
        elif low == "dev loop team":
            dev_loop = True
        elif low in ("dev loop standards awareness", "dev guru standards awareness"):
            dev_standards = True
        elif low == "working rules":
            body_norm = norm_text(body)
            if body_norm == norm_text(COMPACT_BODY):
                rules = "compact"
            elif body_norm == norm_text(WORKING_BODY):
                rules = "work"
            else:
                # custom working rules: keep them as extras, use the default rules profile
                extras_parts.append(f"## {name}\n\n{body.strip()}" if body.strip() else f"## {name}")
        else:
            extras_parts.append(f"## {name}\n\n{body.strip()}" if body.strip() else f"## {name}")

    if not role:
        role = norm_text(summary) or f"TODO: describe the role of {title}."

    if not section_id and not section_name:
        section_id, section_name = PERSONAL_SECTION if norm_rules(rules) == "compact" else ("generalists", "Generalists")
    elif not section_name:
        section_name = SECTION_BY_GROUP.get(section_id, (section_id, section_id.replace("-", " ").title()))[1]

    summary = summary or default_summary(role)
    return {
        "handle": slug,
        "title": title,
        "role": norm_text(role),
        "summary": summary,
        "extras": "\n\n".join(extras_parts).strip(),
        "rules": rules,
        "dev_standards": dev_standards,
        "dev_loop": dev_loop,
        "section_id": section_id,
        "section_name": section_name,
    }


def render_definition_block(agent: dict) -> list[str]:
    return [
        f"#### {agent['title']} Agent",
        "",
        f"- **Name:** {agent['title']}",
        f"- **Handle:** `@{agent['handle']}`",
        "- **Description:**",
        "",
        *agent["role"].splitlines(),
    ]


def target_location(agent: dict) -> tuple[str, str]:
    """Definitions scope ('general' or 'personal') and `###` group for an agent's section."""
    if agent["section_id"] == "personal" or agent["section_name"].strip().lower() == "personal":
        return "personal", agent["section_name"] or "Personal"
    for _key, (sid, sname) in SECTION_BY_GROUP.items():
        if sid == agent["section_id"] or sname.lower() == agent["section_name"].strip().lower():
            return "general", sname
    return "general", agent["section_name"] or "Generalists"


def tidy(text: str) -> str:
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip("\n") + "\n"


class DefinitionDoc:
    """Line-based editor for a definitions file: replaces/adds/removes whole
    `#### <Agent> Agent` blocks at the end of a `### <group>` section."""

    def __init__(self, path: Path):
        self.path = path

    def text(self) -> str:
        return self.path.read_text(encoding="utf-8")

    def set_text(self, text: str) -> None:
        self.path.write_text(tidy(text), encoding="utf-8")

    def blocks(self, text: str | None = None) -> list[dict]:
        text = self.text() if text is None else text
        lines = text.splitlines()
        heads = [i for i, l in enumerate(lines) if re.match(r"^####\s+", l)]
        out: list[dict] = []
        for idx, hi in enumerate(heads):
            nxt = heads[idx + 1] if idx + 1 < len(heads) else len(lines)
            end = nxt
            for j in range(hi + 1, nxt):
                if re.match(r"^#{1,3}\s+", lines[j]):
                    end = j
                    break
            while end > hi + 1 and lines[end - 1].strip() == "":
                end -= 1
            block = lines[hi:end]
            handle = ""
            for l in block:
                m = re.match(r"^- \*\*Handle:\*\*\s*`?@?([A-Za-z0-9_-]+)`?\s*$", l)
                if m:
                    handle = m.group(1).strip().lower()
                    break
            group = ""
            for j in range(hi - 1, -1, -1):
                m = re.match(r"^###\s+(.+?)\s*$", lines[j])
                if m:
                    group = m.group(1).strip()
                    break
                if re.match(r"^##\s+", lines[j]):
                    break
            out.append({"handle": handle, "start": hi, "end": end, "group": group})
        return out

    def replace_block(self, handle: str, new_block: list[str]) -> bool:
        text = self.text()
        lines = text.splitlines()
        for b in self.blocks(text):
            if b["handle"] == handle:
                lines = lines[: b["start"]] + new_block + lines[b["end"]:]
                self.set_text("\n".join(lines))
                return True
        return False

    def remove_block(self, handle: str) -> bool:
        text = self.text()
        lines = text.splitlines()
        for b in self.blocks(text):
            if b["handle"] == handle:
                lines = lines[: b["start"]] + lines[b["end"]:]
                self.set_text("\n".join(lines))
                return True
        return False

    def insert_agent(self, group: str, new_block: list[str]) -> None:
        lines = self.text().splitlines()
        gi = None
        for i, l in enumerate(lines):
            if re.match(r"^###\s+", l) and l[4:].strip().lower() == group.strip().lower():
                gi = i
                break
        if gi is not None:
            end = len(lines)
            for j in range(gi + 1, len(lines)):
                if re.match(r"^#{1,3}\s+", lines[j]):
                    end = j
                    break
            ins = end
            while ins > gi + 1 and lines[ins - 1].strip() == "":
                ins -= 1
            lines = lines[:ins] + ["", *new_block, ""] + lines[ins:]
            self.set_text("\n".join(lines))
            return
        # group missing: add a new `### <group>` at the end of the `## Agents` section
        ai = next((i for i, l in enumerate(lines) if re.match(r"^##\s+Agents\s*$", l)), None)
        if ai is None:
            lines = lines + ["", f"### {group}", "", *new_block]
            self.set_text("\n".join(lines))
            return
        end = len(lines)
        for j in range(ai + 1, len(lines)):
            if re.match(r"^##\s+", lines[j]):
                end = j
                break
        ins = end
        while ins > ai + 1 and lines[ins - 1].strip() == "":
            ins -= 1
        lines = lines[:ins] + ["", f"### {group}", "", *new_block, ""] + lines[ins:]
        self.set_text("\n".join(lines))


def update_harness(repo: Path, agents: list[dict]) -> bool:
    """Add or refresh rows in the roster table of harness/hermes.md."""
    hp = repo / "harness" / "hermes.md"
    if not hp.is_file() or not agents:
        return False
    lines = hp.read_text(encoding="utf-8").splitlines()
    header_idx = next(
        (i for i, l in enumerate(lines) if l.strip().startswith("| Section") and "Handle" in l), None
    )
    if header_idx is None:
        return False
    last = header_idx
    while last + 1 < len(lines) and lines[last + 1].strip().startswith("|"):
        last += 1
    changed = False
    for ag in agents:
        own = re.sub(r"\s+", " ", ag["summary"]).replace("|", "/").strip()
        row = f"| {ag['section_name']} | {ag['title']} | `@{ag['handle']}` | {own} |"
        replaced = False
        for k in range(header_idx, last + 1):
            if f"`@{ag['handle']}`" in lines[k]:
                lines[k] = row
                replaced = True
                changed = True
                break
        if not replaced:
            last += 1
            lines.insert(last, row)
            changed = True
    if changed:
        hp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return changed


def append_log(repo: Path, message: str) -> bool:
    """Prepend a bullet to today's section of log.md (newest first)."""
    lp = repo / "log.md"
    if not lp.is_file():
        return False
    lines = lp.read_text(encoding="utf-8").splitlines()
    heading = "## " + time.strftime("%Y-%m-%d", time.gmtime())
    hi = next((i for i, l in enumerate(lines) if l.strip() == heading), None)
    if hi is None:
        idx = 0
        for i, l in enumerate(lines):
            if l.startswith("# "):
                idx = i + 1
                break
        lines[idx:idx] = ["", heading, "", f"* {message}"]
    else:
        ins = hi + 1
        while ins < len(lines) and lines[ins].strip() == "":
            ins += 1
        lines.insert(ins, f"* {message}")
    lp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


def reverse_audit(defs: list[dict], home: Path, personas: dict, only: set[str]) -> dict:
    """Compare Hermes profiles with the repo definitions/personas.

    missing: Hermes agents without a definition; different: agents whose title,
    role, section or persona fields drifted from the repo definition."""
    defs_by = {d["handle"]: d for d in defs}
    profiles = home / "profiles"
    missing: list[dict] = []
    different: list[dict] = []
    same: list[str] = []
    if not profiles.is_dir():
        return {"missing": missing, "different": different, "same": same}
    for pdir in sorted(p for p in profiles.iterdir() if p.is_dir()):
        slug = pdir.name
        if slug == "default" or (only and slug not in only):
            continue
        if not (pdir / "profile.yaml").is_file() and not (pdir / "SOUL.md").is_file():
            continue
        ag = extract_from_profile(pdir, slug)
        d = defs_by.get(slug)
        if not d:
            missing.append(ag)
            continue
        persona = personas.get(slug) or {}
        reasons = []
        if norm_text(d["title"]) != norm_text(ag["title"]):
            reasons.append("title")
        if norm_text(d["role"]) != norm_text(ag["role"]):
            reasons.append("role")
        if (d["section_id"], d["section_name"]) != (ag["section_id"], ag["section_name"]):
            reasons.append("section")
        if bool(ag.get("dev_loop")) != (d["section_id"] == "dev-loop"):
            reasons.append("dev_loop")
        if norm_text(str(persona.get("summary", ""))) != norm_text(ag["summary"]):
            reasons.append("summary")
        if norm_text(str(persona.get("extras", ""))) != norm_text(ag["extras"]):
            reasons.append("extras")
        if norm_rules(persona.get("rules")) != norm_rules(ag["rules"]):
            reasons.append("rules")
        if bool(persona.get("dev_standards", False)) != ag["dev_standards"]:
            reasons.append("dev_standards")
        if reasons:
            different.append({**ag, "reasons": reasons, "def": d})
        else:
            same.append(slug)
    return {"missing": missing, "different": different, "same": same}


def persona_fields(ag: dict) -> dict:
    return {
        "summary": ag["summary"],
        "rules": ag["rules"],
        "dev_standards": ag["dev_standards"],
        "extras": ag["extras"],
    }


# ── Hermes CLI ───────────────────────────────────────────────────────────────

def run_hermes(*args: str, timeout: int = 600) -> subprocess.CompletedProcess:
    exe = shutil.which("hermes")
    if not exe:
        raise SystemExit("`hermes` CLI not found on PATH")
    cmd = [os.environ.get("COMSPEC", "cmd"), "/c", exe, *args] if os.name == "nt" else [exe, *args]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", help="path to the general definitions repo (general-agents-definitions.md)")
    ap.add_argument("--personal-repo", help="path to the personal definitions repo (optional, personal-agents-definitions.md)")
    ap.add_argument("--config", help=f"path to the roster-sync config file (default $AGENTIC_WORKFLOW_CONFIG or <hermes-home>/{CONFIG_FILE})")
    ap.add_argument("--hermes-home", help="Hermes home dir (default $HERMES_HOME)")
    ap.add_argument("--dry-run", action="store_true", help="report what would change, write nothing")
    ap.add_argument("--check", action="store_true", help="report repo changes + drift, write nothing")
    ap.add_argument("--only", action="append", default=[], help="limit to these handles (repeatable)")
    ap.add_argument("--push", action="store_true", help="reverse sync: reflect Hermes agents into the repo definitions")
    ap.add_argument("--update-existing", action="store_true", help="with --push: also update definitions whose Hermes agent drifted")
    args = ap.parse_args()

    skill_dir = Path(__file__).resolve().parent.parent
    home = hermes_home(args.hermes_home)
    config, config_path = load_config(args.config, home)
    general_repo = find_repo(args.repo, config)
    personal_repo = find_personal_repo(args.personal_repo, general_repo, config)
    state_path = home / "state" / "agent-roster-sync.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    gen_personas_path, per_personas_path = persona_paths(general_repo, personal_repo)
    personas = load_personas(gen_personas_path, per_personas_path, skill_dir)

    print(f"config:        {config_path if config_path else '- (none)'}")
    print(f"general repo:  {general_repo}")
    print(f"personal repo: {personal_repo if personal_repo else '- (none: general definitions only)'}")
    print(f"home:          {home}")

    # last synced commit per repo (state v2 `repos` map, falling back to v1 fields)
    old_repos = state.get("repos") or {}

    def last_commit(kind: str, repo: Path | None) -> str | None:
        if repo is None:
            return None
        entry = old_repos.get(kind) or {}
        if entry.get("path") and Path(entry["path"]).resolve() == repo.resolve() and entry.get("last_commit"):
            return entry["last_commit"]
        if state.get("repo") and Path(state["repo"]).resolve() == repo.resolve() and state.get("last_commit"):
            return state["last_commit"]
        if state.get(f"{kind}_last_commit"):
            return state[f"{kind}_last_commit"]
        return None

    heads = {
        "general": git(general_repo, "rev-parse", "HEAD"),
        "personal": git(personal_repo, "rev-parse", "HEAD") if personal_repo else "",
    }
    for kind, repo in (("general", general_repo), ("personal", personal_repo)):
        if repo is None:
            continue
        print(f"== {kind} repo HEAD: {heads[kind][:12] or 'n/a'}")
        last = last_commit(kind, repo)
        hist = repo_changes_since(repo, last)
        if not hist["head"]:
            continue
        if last:
            if hist["log"]:
                print("Repo changes to agents/ since last sync:")
                print("\n".join("  " + l for l in hist["log"].splitlines()))
                if hist["stat"]:
                    print("\n".join("  " + l for l in hist["stat"].splitlines()))
            else:
                print("Repo changes to agents/ since last sync: none")
        else:
            print("No previous sync recorded for this repo (first sync).")

    all_defs = parse_definitions(general_repo, personal_repo)
    defs = all_defs
    only = {h.lower().lstrip("@") for h in args.only}
    if only:
        defs = [d for d in defs if d["handle"] in only]
    print(f"Definitions: {len(defs)}")

    profiles = home / "profiles"
    created_ts = int(time.time() * 1000)

    def write_state() -> None:
        fresh = parse_definitions(general_repo, personal_repo)
        new_state = {
            "repo": str(general_repo),
            "last_commit": heads["general"] or last_commit("general", general_repo),
            "personal_repo": str(personal_repo) if personal_repo else None,
            "personal_last_commit": heads["personal"] or last_commit("personal", personal_repo),
            "repos": {
                "general": {"path": str(general_repo), "last_commit": heads["general"] or last_commit("general", general_repo)},
                **({"personal": {"path": str(personal_repo), "last_commit": heads["personal"] or last_commit("personal", personal_repo)}} if personal_repo else {}),
            },
            "synced_at": int(time.time()),
            "agents": {d["handle"]: d["title"] for d in fresh},
        }
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(new_state, indent=2), encoding="utf-8")
        print(f"\nstate: {state_path}")

    # ── Reverse sync: Hermes agents -> repo definitions ──────────────────────
    if args.push:
        audit = reverse_audit(all_defs, home, personas, only)
        docs = {"general": DefinitionDoc(general_repo / "agents" / GENERAL_DEF_FILE)}
        if personal_repo is not None:
            docs["personal"] = DefinitionDoc(personal_repo / "agents" / PERSONAL_DEF_FILE)
        repo_by_scope = {"general": general_repo, "personal": personal_repo}
        added: list[dict] = []
        updated: list[dict] = []
        entries: list[dict] = []
        persona_updates: list[tuple[str, dict, str]] = []
        log_bits: dict[str, list[str]] = {"general": [], "personal": []}
        write = not (args.check or args.dry_run)

        def place_definition(ag: dict, scope: str, group: str) -> None:
            doc = docs[scope]
            d = ag.get("def")
            if d is not None and d.get("file") == doc.path.name and d.get("group", "").strip().lower() == group.strip().lower():
                doc.replace_block(ag["handle"], render_definition_block(ag))
                return
            if d is not None:
                old_scope = d.get("scope") or ("personal" if d["file"] == PERSONAL_DEF_FILE else "general")
                if old_scope in docs:
                    docs[old_scope].remove_block(ag["handle"])
            doc.insert_agent(group, render_definition_block(ag))

        for ag in audit["missing"]:
            scope, group = target_location(ag)
            if scope not in docs:
                print(f"! no personal definitions repo configured: skipped @{ag['handle']} ({ag['title']}) — "
                      "pass --personal-repo PATH or set AGENTIC_WORKFLOW_PERSONAL_REPO")
                continue
            if write:
                place_definition(ag, scope, group)
                persona_updates.append((ag["handle"], persona_fields(ag), scope))
                entries.append(ag)
                log_bits[scope].append(f"added [{ag['title']}](agents/{docs[scope].path.name})")
            added.append(ag)
            verb = "added" if write else "would add"
            print(f"+ {verb} definition for @{ag['handle']} ({ag['title']}) -> {scope} agents/{docs[scope].path.name} (### {group})")
        if args.update_existing:
            for ag in audit["different"]:
                scope, group = target_location(ag)
                if scope not in docs:
                    print(f"! no personal definitions repo configured: skipped @{ag['handle']} ({', '.join(ag['reasons'])})")
                    continue
                if write:
                    place_definition(ag, scope, group)
                    persona_updates.append((ag["handle"], persona_fields(ag), scope))
                    entries.append(ag)
                    log_bits[scope].append(f"updated [{ag['title']}](agents/{docs[scope].path.name})")
                updated.append(ag)
                verb = "updated" if write else "would update"
                print(f"~ {verb} definition for @{ag['handle']} ({', '.join(ag['reasons'])}) -> {scope}")
        if write:
            if added or updated:
                write_persona_updates(gen_personas_path, per_personas_path, persona_updates)
                general_entries = [a for a in entries if target_location(a)[0] == "general"]
                update_harness(general_repo, general_entries)
                if personal_repo is not None:
                    update_harness(personal_repo, entries)
                for scope in ("general", "personal"):
                    if log_bits[scope]:
                        append_log(repo_by_scope[scope],
                                   f"**Reverse sync**: Reflected Hermes agents into the {scope} definitions — "
                                   + "; ".join(log_bits[scope]) + ".")
            write_state()
        print(f"\nadded={len(added)} updated={len(updated)} unchanged={len(audit['same'])}")
        if audit["different"] and not args.update_existing:
            print("drifted Hermes agents (use --push --update-existing to reflect): "
                  + ", ".join(f"@{a['handle']} ({', '.join(a['reasons'])})" for a in audit["different"]))
        if args.check and (added or updated or audit["different"]):
            return 2
        return 0

    report = {"created": [], "updated": [], "unchanged": [], "missing_persona": [], "errors": []}
    drift = False

    for d in defs:
        slug, title = d["handle"], d["title"]
        persona = personas.get(slug)
        if persona is None:
            report["missing_persona"].append(slug)
            persona = {}
        soul = render_soul(d, persona)
        pdir = profiles / slug
        exists = pdir.is_dir() and (pdir / "profile.yaml").is_file() and (pdir / "SOUL.md").is_file()

        if not exists:
            drift = True
            if args.dry_run or args.check:
                report["created"].append(slug)
                print(f"+ would create {slug} ({title})")
                continue
            r = run_hermes("profile", "create", slug, "--description", persona.get("summary") or default_summary(d["role"]))
            if r.returncode != 0:
                report["errors"].append(slug)
                print(f"! failed to create {slug}: {r.stderr.strip() or r.stdout.strip()}")
                continue
            report["created"].append(slug)
            print(f"+ created {slug} ({title})")

        py = pdir / "profile.yaml"
        existing_yaml = read_profile_yaml(py) if py.exists() else {}
        existing_bots = (existing_yaml.get("ui_meta") or {}).get("hermes-bots") or {}
        meta = desired_meta(d, persona, existing_bots, created_ts)

        # desired profile.yaml content
        merged_yaml = dict(existing_yaml)
        merged_yaml["description"] = meta["description"]
        merged_yaml["description_auto"] = False
        new_yaml_text = None
        tmp_bots = meta["bots"]
        # compare fields that matter for drift
        old_desc = existing_yaml.get("description")
        old_title = existing_bots.get("title")
        old_section = (existing_bots.get("sectionId"), existing_bots.get("sectionName"))
        yaml_drift = (
            old_desc != meta["description"]
            or old_title != title
            or old_section != (d["section_id"], d["section_name"])
            or not existing_bots
        )
        soul_old = (pdir / "SOUL.md").read_text(encoding="utf-8") if (pdir / "SOUL.md").is_file() else ""
        soul_drift = soul_old != soul

        if not yaml_drift and not soul_drift and slug not in report["created"]:
            report["unchanged"].append(slug)
            print(f"= unchanged {slug}")
        else:
            drift = True
            changed = []
            if soul_drift:
                changed.append("SOUL.md")
            if yaml_drift:
                changed.append("profile.yaml")
            if slug in report["created"]:
                changed = ["profile.yaml", "SOUL.md"]
            if args.dry_run or args.check:
                if slug not in report["created"]:
                    print(f"~ would update {slug} ({', '.join(changed)})")
                    report["updated"].append(slug)
                continue
            # When only one side drifted, only rewrite that side.
            if soul_drift or not (pdir / "SOUL.md").is_file():
                (pdir / "SOUL.md").write_text(soul, encoding="utf-8")
            if yaml_drift or not py.is_file():
                write_profile_yaml(py, merged_yaml, tmp_bots)
            print(f"~ updated {slug} ({', '.join(changed)})")
            report["updated"].append(slug)

    # Reverse view: Hermes agents missing from the definitions (or differing from them)
    rev = reverse_audit(all_defs, home, personas, only)
    rev_drift = bool(rev["missing"] or rev["different"])
    if rev["missing"]:
        print("\nHermes agents not in the definitions yet (run with --push to add): "
              + ", ".join(f"@{a['handle']} ({a['title']})" for a in rev["missing"]))
    if rev["different"]:
        print("Hermes agents differing from their definition (run --push --update-existing to reflect, or sync forward to overwrite): "
              + ", ".join(f"@{a['handle']} ({', '.join(a['reasons'])})" for a in rev["different"]))

    if not (args.dry_run or args.check):
        write_state()

    print(
        f"\ncreated={len(report['created'])} updated={len(report['updated'])} "
        f"unchanged={len(report['unchanged'])} errors={len(report['errors'])}"
    )
    if report["missing_persona"]:
        print("no persona asset (definition text only): " + ", ".join(report["missing_persona"]))
    if report["errors"]:
        print("errors: " + ", ".join(report["errors"]))
        return 1
    if args.check and (drift or rev_drift):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
