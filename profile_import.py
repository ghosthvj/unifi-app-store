"""Importar una copia local de confianza. Nunca trasladar el acceso al sistema."""
from __future__ import annotations

import copy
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
    # El Mac incluye Ruby en muchas versiones. No instalamos dependencias.
    try:
        import yaml
    except ImportError:
        ruby = "/usr/bin/ruby" if Path("/usr/bin/ruby").is_file() else shutil.which("ruby")
        if not ruby:
            raise ValueError("Para importar YAML se necesita PyYAML o Ruby. También se admite JSON")
        try:
            proc = subprocess.run(
                [ruby, "-rjson", "-ryaml", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
                input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=15)
            return json.loads(proc.stdout)
        except (ValueError, subprocess.SubprocessError) as err:
            raise ValueError("No se pudo interpretar la copia YAML de AdGuard") from err
    try:
        return yaml.safe_load(raw)
    except yaml.YAMLError as err:
        raise ValueError("Copia YAML de AdGuard no válida") from err


def load_profile(path):
    if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Indica un archivo AdGuardHome.yaml de hasta 8 MiB")
    obj = decode(path.read_bytes())
    if not isinstance(obj, dict) or obj.get("schema_version") != 35:
        raise ValueError("Solo se admite el esquema 35 de AdGuard Home")
    for section in ("dns", "filtering", "clients", "statistics", "querylog"):
        if not isinstance(obj.get(section, {}), dict):
            raise ValueError(f"Sección de AdGuard incorrecta · {section}")
    if not isinstance(obj.get("filters"), list) or not isinstance(obj.get("whitelist_filters", []), list):
        raise ValueError("La copia debe incluir las listas de AdGuard")
    all_ids = set()
    for entry in obj["filters"] + obj.get("whitelist_filters", []):
        if not isinstance(entry, dict):
            raise ValueError("Formato de lista incorrecto")
        fid = entry.get("id")
        if type(fid) is not int or not 1 <= fid < 2**63 or fid in all_ids:
            raise ValueError("Identificador de lista duplicado o incorrecto")
        all_ids.add(fid)
        if type(entry.get("enabled")) is not bool or not isinstance(entry.get("url"), str):
            raise ValueError("Lista incompleta")
        link = urlsplit(entry["url"])
        if link.scheme != "https" or not link.hostname or link.username is not None or link.password is not None:
            raise ValueError("Solo se admiten listas HTTPS sin credenciales en la dirección")
    rules = obj.get("user_rules", [])
    if not isinstance(rules, list) or not all(isinstance(s, str) for s in rules):
        raise ValueError("Reglas personales incorrectas")
    if any("ucg-block.test" in r and r != "||ucg-block.test^" for r in rules):
        raise ValueError("Ya existe una regla para el dominio de comprobación")
    f = obj.get("filtering", {})
    if not f.get("protection_enabled", True) or not f.get("filtering_enabled", True) or f.get("blocking_mode","default") not in ("default","null_ip"):
        raise ValueError("Se necesita filtrado activo con respuesta de bloqueo predeterminada o IP nula")
    persistent = obj.get("clients", {}).get("persistent", [])
    if not isinstance(persistent, list) or any(not isinstance(c, dict) or c.get("upstreams") for c in persistent):
        raise ValueError("Los clientes con DNS de salida propio requieren revisión manual")
    return obj


def enabled_ids(profile):
    return [f["id"] for name in ("filters","whitelist_filters") for f in profile.get(name,[]) if f["enabled"]]


def merge(base, profile):
    """Preserve LAN, management, active port numbers, DNS upstreams and limits from the installer."""
    cfg = decode(base)
    for section, allowed in (
        ("dns", ("cache_size", "cache_ttl_min", "cache_ttl_max", "cache_optimistic","cache_enabled",
                  "cache_optimistic_answer_ttl","cache_optimistic_max_age","enable_dnssec","anonymize_client_ip",
                  "aaaa_disabled", "refuse_any", "ratelimit", "ratelimit_subnet_len_ipv4", "ratelimit_subnet_len_ipv6")),
        ("statistics", ("enabled","interval","ignored","ignored_enabled")),
        ("querylog", ("enabled","interval","ignored","ignored_enabled","file_enabled","size_memory","anonymize_client_ip")),
        ("filtering", ("rewrites","rewrites_enabled","blocked_services","filters_update_interval",
                       "safe_search","safebrowsing_enabled","parental_enabled","blocking_mode","blocked_response_ttl")),
        ("clients", ("persistent",)),
    ):
        for key in allowed:
            if key in profile.get(section, {}):
                cfg.setdefault(section, {})[key] = copy.deepcopy(profile[section][key])
    for key in ("filters","whitelist_filters"):
        cfg[key] = [{k: f[k] for k in ("enabled","url","name","id") if k in f} for f in profile.get(key, [])]
    rules = list(profile.get("user_rules", []))
    for rule in cfg["user_rules"]:
        if rule not in rules:
            rules.append(rule)
    cfg["user_rules"] = rules
    return json.dumps(cfg, ensure_ascii=False, allow_nan=False).encode()

