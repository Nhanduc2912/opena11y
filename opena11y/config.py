"""Configuration and ignore-pattern loading for OpenA11y."""

from __future__ import annotations

import fnmatch
import json
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath


CONFIG_FILENAME = ".opena11y.json"
IGNORE_FILENAME = ".opena11yignore"


@dataclass(frozen=True)
class OpenA11yConfig:
    """Resolved OpenA11y configuration."""

    disabled_rules: frozenset[str] = field(default_factory=frozenset)
    ignore_patterns: tuple[str, ...] = ()
    fail_on: str | None = None
    default_lang: str | None = None
    include_templates: bool = False
    min_score: int | None = None
    base_dir: Path | None = None


def _search_upwards(start: Path, filename: str) -> Path | None:
    current = start if start.is_dir() else start.parent
    current = current.resolve()
    while True:
        candidate = current / filename
        if candidate.is_file():
            return candidate
        if current.parent == current:
            return None
        current = current.parent


def load_ignore_patterns(ignore_file: Path) -> list[str]:
    """Parse patterns from a .opena11yignore file."""
    patterns: list[str] = []
    for raw_line in ignore_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append(line.rstrip("/"))
    return patterns


def load_config(target: Path, config_path: Path | None = None) -> OpenA11yConfig:
    """Load .opena11y.json and .opena11yignore relative to target."""
    cfg_file = config_path if config_path is not None else _search_upwards(target, CONFIG_FILENAME)
    if config_path is not None and not cfg_file.is_file():
        raise FileNotFoundError(f"Config file not found: {cfg_file}")

    disabled: set[str] = set()
    ignores: list[str] = []
    fail_on: str | None = None
    default_lang: str | None = None
    include_templates = False
    min_score: int | None = None
    base_dir = target.resolve() if target.is_dir() else target.resolve().parent

    if cfg_file is not None:
        base_dir = cfg_file.resolve().parent
        raw = json.loads(cfg_file.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"Invalid {CONFIG_FILENAME}: root JSON value must be an object.")

        rules_cfg = raw.get("rules")
        if isinstance(rules_cfg, dict):
            for rule_id, setting in rules_cfg.items():
                if setting is False or (isinstance(setting, str) and setting.strip().lower() in {"off", "disable", "disabled"}):
                    disabled.add(str(rule_id))

        disable_list = raw.get("disable")
        if isinstance(disable_list, list):
            disabled.update(str(item) for item in disable_list)

        ignore_list = raw.get("ignore")
        if isinstance(ignore_list, list):
            ignores.extend(str(item).strip().rstrip("/") for item in ignore_list if str(item).strip())

        if isinstance(raw.get("failOn"), str):
            fail_on = raw["failOn"].strip().lower()
        if isinstance(raw.get("defaultLang"), str):
            default_lang = raw["defaultLang"].strip()
        if isinstance(raw.get("includeTemplates"), bool):
            include_templates = raw["includeTemplates"]
        if isinstance(raw.get("minScore"), int) and not isinstance(raw.get("minScore"), bool):
            val = raw["minScore"]
            if 0 <= val <= 100:
                min_score = val

    ignore_file = _search_upwards(target, IGNORE_FILENAME)
    if ignore_file is not None:
        ignores.extend(load_ignore_patterns(ignore_file))

    return OpenA11yConfig(
        disabled_rules=frozenset(disabled),
        ignore_patterns=tuple(ignores),
        fail_on=fail_on,
        default_lang=default_lang,
        include_templates=include_templates,
        min_score=min_score,
        base_dir=base_dir,
    )


def should_ignore(path: Path, base_dir: Path, patterns: tuple[str, ...]) -> bool:
    """Return True if path matches any ignore glob pattern."""
    if not patterns:
        return False
    resolved_path = path.resolve()
    resolved_base = base_dir.resolve()
    try:
        rel_posix = resolved_path.relative_to(resolved_base).as_posix()
    except ValueError:
        rel_posix = PurePosixPath(path.as_posix()).as_posix()

    parts = PurePosixPath(rel_posix).parts
    name = path.name

    for raw_pattern in patterns:
        pat = raw_pattern.replace("\\", "/").lstrip("./").rstrip("/")
        if not pat:
            continue
        if fnmatch.fnmatch(rel_posix, pat) or fnmatch.fnmatch(name, pat):
            return True
        if pat.endswith("/**"):
            prefix = pat[:-3]
            if rel_posix == prefix or rel_posix.startswith(prefix + "/"):
                return True
        if "/" not in pat and any(fnmatch.fnmatch(part, pat) for part in parts):
            return True
    return False
