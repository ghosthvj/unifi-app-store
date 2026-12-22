"""Import a trusted local backup. Never transfer system access."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
from urllib.parse import urlsplit


def decode(raw):
    try:
        return json.loads(raw)
    except ValueError:
        pass
    # Many macOS versions include Ruby. No dependencies are installed.
    try:
        import yaml
    except ImportError:
        ruby = "/usr/bin/ruby" if Path("/usr/bin/ruby").is_file() else shutil.which("ruby")
        if not ruby:
            raise ValueError("YAML import requires PyYAML or Ruby. JSON is also supported")
        try:
            proc = subprocess.run(
                [ruby, "-rjson", "-ryaml", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
                input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=15)
            return json.loads(proc.stdout)
        except (ValueError, subprocess.SubprocessError) as err:
            raise ValueError("Could not parse the AdGuard YAML backup") from err
    try:
        return yaml.safe_load(raw)
    except yaml.YAMLError as err:
        raise ValueError("Invalid AdGuard YAML backup") from err


def load_profile(path):
    if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Provide an AdGuardHome.yaml file up to 8 MiB")
    obj = decode(path.read_bytes())
    if not isinstance(obj, dict) or obj.get("schema_version") != 35:
        raise ValueError("Only AdGuard Home schema 35 is supported")
    for section in ("filtering",):
        if not isinstance(obj.get(section, {}), dict):
            raise ValueError(f"Invalid AdGuard section · {section}")
    if not isinstance(obj.get("filters"), list) or not isinstance(obj.get("whitelist_filters", []), list):
        raise ValueError("The backup must include AdGuard filters")
    all_ids = set()
    for entry in obj["filters"] + obj.get("whitelist_filters", []):
        if not isinstance(entry, dict):
            raise ValueError("Invalid filter format")
        fid = entry.get("id")
        if type(fid) is not int or not 1 <= fid < 2**63 or fid in all_ids:
            raise ValueError("Duplicate or invalid filter ID")
        all_ids.add(fid)
        if type(entry.get("enabled")) is not bool or not isinstance(entry.get("url"), str):
            raise ValueError("Incomplete filter")
        if not isinstance(entry.get("name", ""), str):
            raise ValueError("Invalid filter name")
        link = urlsplit(entry["url"])
        if link.scheme != "https" or not link.hostname or link.username is not None or link.password is not None:
            raise ValueError("Use HTTPS filter URLs without embedded credentials")
    rules = obj.get("user_rules", [])
    if not isinstance(rules, list) or not all(isinstance(s, str) for s in rules):
        raise ValueError("Invalid custom rules")
    if any("dns-healthcheck.test" in r and r != "||dns-healthcheck.test^" for r in rules):
        raise ValueError("A rule already exists for the test domain")
    # Retain only the three categories requested by the administrator. Drop
    # credentials and network/client settings as soon as the source is read.
    return imported_values(obj)


def imported_values(obj):
    selected = {}
    for key in ("filters", "whitelist_filters"):
        selected[key] = [{k: f[k] for k in ("enabled", "url", "name", "id") if k in f}
                         for f in obj.get(key, [])]
    selected["user_rules"] = list(obj.get("user_rules", []))
    src = obj.get("filtering", {})
    rewrites = src.get("rewrites", [])
    if not isinstance(rewrites, list) or type(src.get("rewrites_enabled", True)) is not bool:
        raise ValueError("Invalid rewrites section")
    clean = []
    for rewrite in rewrites:
        if (not isinstance(rewrite, dict) or type(rewrite.get("enabled", True)) is not bool or
                not all(isinstance(rewrite.get(k), str) and rewrite[k].strip() and
                        not any(ord(ch) < 32 for ch in rewrite[k]) for k in ("domain", "answer"))):
            raise ValueError("Incomplete or invalid rewrite")
        if rewrite["domain"].lower().rstrip(".") == "dns-healthcheck.test":
            raise ValueError("A rewrite interferes with the blocking test")
        clean.append({k: rewrite[k] for k in ("domain", "answer", "enabled") if k in rewrite})
    selected["filtering"] = {"rewrites": clean}
    if "rewrites_enabled" in src:
        selected["filtering"]["rewrites_enabled"] = src["rewrites_enabled"]
    return selected


def enabled_ids(profile):
    return [f["id"] for name in ("filters","whitelist_filters") for f in profile.get(name,[]) if f["enabled"]]


def merge(base, profile):
    """Copy only lists, rewrites and custom rules into a fresh installation."""
    cfg = decode(base)
    profile = imported_values(profile)
    cfg.setdefault("filtering", {}).update(profile["filtering"])
    for key in ("filters","whitelist_filters"):
        cfg[key] = profile[key]
    rules = [r for r in profile.get("user_rules", []) if r != "||ucg-block.test^"]
    for rule in cfg["user_rules"]:
        if rule not in rules:
            rules.append(rule)
    cfg["user_rules"] = rules
    return json.dumps(cfg, ensure_ascii=False, allow_nan=False).encode()
