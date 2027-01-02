#!/usr/bin/env python3
# Copyright 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司)
# SPDX-License-Identifier: Apache-2.0
"""Config page: read and write the single entry point timus-team.yaml."""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

try:  # modules this tree keeps out of git; see runtime/ext.py
    import overlay  # noqa: F401
except ImportError:
    pass
from build_cred import read_connector
from build_html import BuildError, render_html
import data_backend
from pack_lib import (
    FORM_KEY, LANGUAGES, WORKSPACE, PackError, default_pack_path, load_config, validate_config,
    write_config,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACK = default_pack_path()
ASSETS = HERE.parent / "assets" / "config"
TEMPLATE = ASSETS / "index.html.tpl"
TITLE = "Config"
REMOTE_SYNC_PATH = "/internal/lowcode/normal/app/remoteSync/systemName"
REMOTE_INFO_PATH = "/internal/lowcode/normal/app/info"
REMOTE_PAGE_PATH = "/internal/lowcode/normal/app/table/record/page"
REMOTE_ADD_PATH = "/internal/lowcode/normal/app/table/record/add"
REMOTE_EDIT_PATH = "/internal/lowcode/normal/app/table/record/edit"
REMOTE_DELETE_PATH = "/internal/lowcode/normal/app/table/record/delete"
REMOTE_PAGE_SIZE = 200
REMOTE_TIMEOUT = 60
REMOTE_LIMIT = 8 * 1024 * 1024
# Same as timus_api: call the gateway from the pack config directly, ignoring shell proxy env vars.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class ConflictError(Exception):
    """The config file was modified by another operation."""


class RemoteError(Exception):
    """Remote ontology or metadata API failure."""


def file_version(path: Path | None = None) -> str:
    target = Path(path) if path is not None else PACK
    info = target.stat()
    return "{}:{}".format(info.st_mtime_ns, info.st_size)


def display_path(path: Path | None = None) -> str:
    """How the pack path appears on the page: relative to the checkout when it lives inside it."""
    source = Path(path) if path is not None else PACK
    try:
        return str(source.resolve().relative_to(WORKSPACE))
    except ValueError:
        return str(source)


def state(path: Path | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else PACK
    if not source.is_file():
        raise PackError("configuration file not found: {}".format(source))
    return {
        "config": load_config(str(source)),
        "version": file_version(source),
        "file": display_path(source),
        "remote": remote_state(),
    }


PANEL_MARKERS = (("__TAB_METADATA__", "tab-metadata", "metadata"),
                 ("__TAB_DATABASE__", "tab-database", "database"),
                 ("__PANEL_METADATA__", "panel-metadata", "metadata"),
                 ("__PANEL_DATABASE__", "panel-database", "database"))


def capabilities() -> frozenset:
    """Which views this build may show; the public tree ships settings and members only."""
    try:
        from ext import capabilities as resolve
        return resolve()
    except ImportError:
        return frozenset({"settings", "members"})


def render(data: dict[str, Any]) -> str:
    shown = capabilities()
    payload = {
        "title": TITLE,
        "config": data["config"],
        "version": data["version"],
        "file": data.get("file") or display_path(),
        "remote": data.get("remote") or remote_state(),
        "capabilities": sorted(shown),
    }
    html = render_html(payload, str(TEMPLATE))
    try:
        from ext import asset
    except ImportError:
        def asset(name: str) -> str:
            return ""
    for marker, name, needed in PANEL_MARKERS:
        html = html.replace(marker, asset(name) if needed in shown else "")
    # The panel script is inlined into the page script, so it shares the same scope as app.js.
    panels_js = asset("config-panels", ".js")
    html = html.replace("__PANEL_SCRIPT__", "\n" + panels_js if panels_js else "")
    return html


def save(config: Any, version: Any, path: Path | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else PACK
    validate_config(config)
    if not isinstance(version, str) or version != file_version(source):
        raise ConflictError("configuration was changed by another operation; refresh the page before saving")
    write_config(str(source), config)
    return {"ok": True, "version": file_version(source)}


def _post_json(base: str, token: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        base.rstrip("/") + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + token},
        method="POST",
    )
    try:
        with OPENER.open(request, timeout=REMOTE_TIMEOUT) as response:
            body = response.read(REMOTE_LIMIT + 1)
    except urllib.error.HTTPError as error:
        detail = ""
        try:
            parsed = json.loads(error.read(2048).decode("utf-8"))
            if isinstance(parsed, dict):
                detail = str(parsed.get("errorMessage") or parsed.get("message") or "")
        except (UnicodeDecodeError, ValueError, OSError):
            pass
        raise RemoteError("remote API returned HTTP {}{}".format(error.code, ": " + detail[:200] if detail else ""))
    except (urllib.error.URLError, OSError) as error:
        reason = getattr(error, "reason", error)
        raise RemoteError("cannot reach the remote API: {}".format(reason))
    if len(body) > REMOTE_LIMIT:
        raise RemoteError("remote response too large")
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise RemoteError("remote API returned non-JSON content")
    if not isinstance(data, dict):
        raise RemoteError("unexpected remote API response format")
    return data


def _connector_settings() -> tuple[str, str]:
    """Remote gateway settings owned by this skill; a connector install is only a legacy fallback."""
    try:
        connector = read_connector()
    except SystemExit as error:
        raise RemoteError(str(error))
    base = str(connector.get("base") or "").strip()
    token = str(connector.get("token") or "").strip()
    if not base or not token:
        raise RemoteError("remote gateway is not configured; set base URL and token on the global config page")
    return base, token


def remote_state() -> dict[str, Any]:
    """Config page view of the remote settings: never returns the raw token."""
    import remote_config
    return remote_config.state()


def remote_save(base: str, token: str) -> dict[str, Any]:
    import remote_config
    try:
        remote_config.save(base, token)
    except ValueError as error:
        raise PackError(str(error))
    return remote_config.state()


def remote_token() -> dict[str, Any]:
    """Raw token on demand for the eye toggle; the page never embeds it in the HTML."""
    import remote_config
    try:
        return {"token": remote_config.reveal()}
    except SystemExit as error:
        raise RemoteError(str(error))


def remote_test() -> dict[str, Any]:
    """One cheap read against the gateway so a wrong domain/token fails on the config page, not mid-sync."""
    import remote_config
    base, token = _connector_settings()
    app = (load_config(str(PACK)).get("metadata") or {}).get("apps") or {}
    name = next(iter(app), "")
    tables = (app.get(name) or {}).get("tables") or {}
    sources = (app.get(name) or {}).get("sources") or {}
    table_key = next(iter(tables), "")
    if not table_key:
        raise PackError("configuration has no app table to test")
    table_source = str(sources.get(table_key) or "").strip()
    if not table_source:
        raise PackError("remote table {} has no source name".format(table_key))
    field_sources = [sources.get(field) for field in tables[table_key] if sources.get(field)][:1]
    path = REMOTE_PAGE_PATH + "?" + urllib.parse.urlencode({"pageNum": "1", "pageSize": "1"})
    _post_json(base, token, path, {
        "appName": (app.get(name) or {}).get("team_code") or "",
        "tableName": table_source,
        "record": {"payloadFieldList": [{"name": field} for field in field_sources],
                   "queryFieldList": []},
    })
    return {"ok": True, "base_url": base, "token": remote_config.mask(token)}


def fetch_remote(team_code: str) -> list[Any]:
    base, token = _connector_settings()
    _post_json(base, token, REMOTE_SYNC_PATH, {"teamCode": team_code})
    info = _post_json(base, token, REMOTE_INFO_PATH, {"teamCode": team_code})
    data = info.get("data")
    if not isinstance(data, dict):
        raise RemoteError("remote metadata response has no data")
    tables = data.get("tableConfigList")
    if not isinstance(tables, list) or not tables:
        raise RemoteError("remote metadata returned no tables")
    return tables


def fetch_remote_table_rows(team_code: str, app: dict[str, Any], table_key: str,
                            base: str, token: str) -> list[Any]:
    """Page through every remote record of one table using platform source names."""
    sources = app.get("sources") or {}
    table_source = str(sources.get(table_key) or "").strip()
    if not table_source:
        raise RemoteError("remote table {} has no source name".format(table_key))
    field_sources = [sources.get(field_key) for field_key in (app.get("tables") or {}).get(table_key) or []
                     if sources.get(field_key)]
    body = {
        "appName": team_code,
        "tableName": table_source,
        "record": {
            "queryFieldList": [],
            "payloadFieldList": [{"name": name} for name in field_sources],
        },
    }
    rows: list[Any] = []
    cursor = ""
    seen: set[str] = set()
    total = 0
    for page in range(1, 201):
        params = {"pageNum": str(page), "pageSize": str(REMOTE_PAGE_SIZE)}
        if cursor:
            params["pageToken"] = cursor
        path = REMOTE_PAGE_PATH + "?" + urllib.parse.urlencode(params)
        response = _post_json(base, token, path, body)
        data = response.get("data") if isinstance(response.get("data"), dict) else response
        batch = data.get("rows")
        if not isinstance(batch, list):
            break
        rows.extend(batch)
        total = int(data.get("total") or total)
        cursor = str(data.get("pageToken") or "")
        if (total and len(rows) >= total) or (not cursor and not total):
            return rows
        if not batch or (cursor and cursor in seen):
            break
        if cursor:
            seen.add(cursor)
    raise RemoteError("remote table {} data sync incomplete".format(table_source))


def convert_remote_records(app: dict[str, Any], table_key: str,
                           raw_rows: list[Any]) -> list[tuple[str, dict[str, Any]]]:
    """Translate platform records into (remote_id, sys-keyed payload) pairs."""
    sources = app.get("sources") or {}
    fields = (app.get("tables") or {}).get(table_key) or []
    key_by_source = {sources.get(field_key): field_key for field_key in fields if sources.get(field_key)}
    records: list[tuple[str, dict[str, Any]]] = []
    for raw in raw_rows:
        if not isinstance(raw, dict):
            continue
        remote_id = str(raw.get("id") or "").strip()
        if not remote_id:
            raise RemoteError("remote record in {} is missing its ID".format(sources.get(table_key) or table_key))
        payload: dict[str, Any] = {}
        items = raw.get("payloadFieldList")
        if isinstance(items, list):
            for item in items:
                if not isinstance(item, dict):
                    continue
                field_key = key_by_source.get(item.get("name"))
                if not field_key or "value" not in item:
                    continue
                value = item.get("value")
                if value is None or value == "" or value == []:
                    continue
                payload[field_key] = value
        records.append((remote_id, payload))
    return records


def fetch_remote_data(team_code: str, app: dict[str, Any],
                      tables: list[str] | None = None) -> tuple[dict[str, list[tuple[str, dict[str, Any]]]], int]:
    base, token = _connector_settings()
    data: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    row_count = 0
    known = app.get("tables") or {}
    wanted = [name for name in (tables if tables is not None else list(known)) if name in known]
    for table_key in wanted:
        raw_rows = fetch_remote_table_rows(team_code, app, table_key, base, token)
        records = convert_remote_records(app, table_key, raw_rows)
        data[table_key] = records
        row_count += len(records)
    return data, row_count


def _lang_map(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {lang: text for lang, text in value.items() if lang in LANGUAGES and isinstance(text, str)}


def _hash4(text: str) -> str:
    import hashlib
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:4]


def merge_remote(config: dict[str, Any], app_name: str, remote_tables: list[Any]) -> dict[str, Any]:
    """Merge remote Chinese schema into schema 2 config: keep the sys key when source matches, otherwise create an unknown_ placeholder marked pending."""
    metadata = config.get("metadata")
    apps = metadata.get("apps") if isinstance(metadata, dict) else None
    if not isinstance(apps, dict) or app_name not in apps:
        raise PackError("unknown app: {}".format(app_name))
    app = apps[app_name]
    old_sources = app.get("sources") if isinstance(app.get("sources"), dict) else {}
    old_tables = app.get("tables") if isinstance(app.get("tables"), dict) else {}
    old_types = app.get("field_types") if isinstance(app.get("field_types"), dict) else {}
    old_options = app.get("options") if isinstance(app.get("options"), dict) else {}
    old_i18n = app.get("i18n") if isinstance(app.get("i18n"), dict) else {}
    old_option_i18n = app.get("option_i18n") if isinstance(app.get("option_i18n"), dict) else {}
    old_roles = app.get("roles") if isinstance(app.get("roles"), dict) else {}
    old_relations = app.get("relations") if isinstance(app.get("relations"), dict) else {}
    old_formulas = app.get("formulas") if isinstance(app.get("formulas"), dict) else {}
    old_pending = set(app.get("pending") or [])
    old_table_by_source = {old_sources.get(key): key for key in old_tables if old_sources.get(key)}
    old_field_by_source: dict[str, dict[str, str]] = {}
    for table_key, fields in old_tables.items():
        old_field_by_source[table_key] = {old_sources.get(fk): fk for fk in fields if old_sources.get(fk)}

    tables: dict[str, list[str]] = {}
    table_ids: dict[str, str] = {}
    field_types: dict[str, dict[str, str]] = {}
    options: dict[str, list[str]] = {}
    sources: dict[str, str] = {}
    pending: list[str] = []
    table_key_by_id: dict[str, str] = {}
    field_key_by_id: dict[str, str] = {}
    remote_fields: list[tuple[str, str, dict[str, Any]]] = []
    for item in remote_tables:
        if not isinstance(item, dict):
            raise RemoteError("remote table metadata has an unexpected format")
        table_source = str(item.get("name") or "").strip()
        table_id = str(item.get("id") or "").strip()
        if not table_source or not table_id:
            raise RemoteError("remote table is missing its name or ID")
        if table_source in sources.values():
            raise RemoteError("duplicate remote table: {}".format(table_source))
        table_key = old_table_by_source.get(table_source)
        if not table_key:
            table_key = "sys.unknown_" + _hash4(table_source)
            if table_key in tables:
                raise RemoteError("remote table key conflict: {}".format(table_source))
        raw_fields = item.get("fieldConfigList")
        if not isinstance(raw_fields, list) or not raw_fields:
            raise RemoteError("remote table {} has no fields".format(table_source))
        fields: list[str] = []
        types: dict[str, str] = {}
        for field in raw_fields:
            if not isinstance(field, dict) or field.get("deleted") is True:
                continue
            name = str(field.get("name") or "").strip()
            kind = str(field.get("type") or "").strip()
            if not name or not kind:
                raise RemoteError("remote table {} has a field without name or type".format(table_source))
            if name in {sources.get(fk) for fk in fields}:
                raise RemoteError("remote table {} has a duplicate field: {}".format(table_source, name))
            field_key = old_field_by_source.get(table_key, {}).get(name)
            is_new = False
            if not field_key:
                field_key = table_key + ".unknown_" + _hash4(name)
                is_new = True
            fields.append(field_key)
            types[field_key] = kind
            sources[field_key] = name
            remote_fields.append((table_key, field_key, field))
            field_id = str(field.get("id") or "").strip()
            if field_id:
                field_key_by_id[field_id] = field_key
            if is_new or field_key in old_pending:
                pending.append(field_key)
            prop = field.get("property")
            raw_options = prop.get("options") if isinstance(prop, dict) else None
            if kind == "SingleSelect" and isinstance(raw_options, list):
                values: list[str] = []
                for option in raw_options:
                    value = str(option.get("name") or "").strip() if isinstance(option, dict) else str(option).strip()
                    if value and value not in values:
                        values.append(value)
                if values:
                    kept = [item for item in old_options.get(field_key, []) if item in values]
                    options[field_key] = kept + [item for item in values if item not in kept]
        if not fields:
            raise RemoteError("remote table {} has no usable fields".format(table_source))
        tables[table_key] = fields
        table_ids[table_key] = table_id
        table_key_by_id[table_id] = table_key
        field_types[table_key] = types
        sources[table_key] = table_source
    if not tables:
        raise RemoteError("remote metadata returned no tables")

    i18n: dict[str, dict[str, dict[str, str]]] = {}
    for table_key, field_map in old_i18n.items():
        if table_key not in tables or not isinstance(field_map, dict):
            continue
        kept_fields: dict[str, dict[str, str]] = {}
        for field_key, langs in field_map.items():
            if field_key != FORM_KEY and field_key not in tables[table_key]:
                continue
            names = _lang_map(langs)
            if names:
                kept_fields[field_key] = names
        if kept_fields:
            i18n[table_key] = kept_fields

    option_i18n: dict[str, dict[str, dict[str, str]]] = {}
    for key, option_map in old_option_i18n.items():
        if key not in options or not isinstance(option_map, dict):
            continue
        kept_options: dict[str, dict[str, str]] = {}
        for option, langs in option_map.items():
            if option not in options[key]:
                continue
            names = _lang_map(langs)
            if names:
                kept_options[option] = names
        if kept_options:
            option_i18n[key] = kept_options

    roles: dict[str, dict[str, str]] = {}
    for table_key, role_map in old_roles.items():
        if table_key not in tables or not isinstance(role_map, dict):
            continue
        kept_roles = {role: field for role, field in role_map.items()
                      if isinstance(field, str) and field in tables[table_key]}
        if kept_roles:
            roles[table_key] = kept_roles

    all_fields = {field for fields in tables.values() for field in fields}
    relations: dict[str, dict[str, str]] = {}
    for field_key, relation in old_relations.items():
        if field_key not in all_fields or not isinstance(relation, dict):
            continue
        target_table = relation.get("table")
        target_field = relation.get("field")
        if target_table not in tables or target_field not in tables[target_table]:
            continue
        kept = {"table": target_table, "field": target_field}
        owner_table = field_key.rsplit(".", 1)[0]
        local = relation.get("local")
        if isinstance(local, str) and local in tables.get(owner_table, []):
            kept["local"] = local
        target_key = relation.get("key")
        if isinstance(target_key, str) and target_key in tables[target_table]:
            kept["key"] = target_key
        relations[field_key] = kept

    def pick_display_field(target_table: str, base: str) -> str:
        target_fields = tables[target_table]
        for candidate in target_fields:
            if sources.get(candidate) == "S." + base:
                return candidate
        for candidate in target_fields:
            source = sources.get(candidate, "")
            if base and base in source and not source.endswith("ID"):
                return candidate
        for candidate in target_fields:
            if base and base in sources.get(candidate, ""):
                return candidate
        for candidate in target_fields:
            if field_types[target_table].get(candidate) == "Text":
                return candidate
        return target_fields[0]

    def pick_key_field(target_table: str, base: str) -> str:
        target_fields = tables[target_table]
        for candidate in target_fields:
            if sources.get(candidate) == "S." + base + "ID":
                return candidate
        for candidate in target_fields:
            if field_types[target_table].get(candidate) == "AutoNumber":
                return candidate
        return target_fields[0]

    for table_key, field_key, field in remote_fields:
        if field_key in relations:
            continue
        kind = field_types.get(table_key, {}).get(field_key)
        prop = field.get("property")
        if kind != "Lookup" or not isinstance(prop, dict):
            continue
        filter_info = prop.get("filterInfo")
        target_table = table_key_by_id.get(str((filter_info or {}).get("targetTable") or "").strip()) \
            if isinstance(filter_info, dict) else None
        if not target_table:
            continue
        name = sources.get(field_key, "")
        base = name[2:] if name.startswith("S.") else name
        relation = {"table": target_table,
                    "field": pick_display_field(target_table, base),
                    "key": pick_key_field(target_table, base)}
        local_source = "S." + base + "ID" if base else ""
        for candidate in tables.get(table_key, []):
            if local_source and sources.get(candidate) == local_source:
                relation["local"] = candidate
                break
        relations[field_key] = relation

    formulas: dict[str, str] = {}
    for field_key, expression in old_formulas.items():
        if field_key in all_fields and isinstance(expression, str) and expression.strip():
            formulas[field_key] = expression
    formula_ref = re.compile(r"bitable::\$table\[[^\]]*\]\.\$field\[([^\]]+)\]")

    def translate_formula(expression: str) -> str:
        def replace(match: Any) -> str:
            mapped = field_key_by_id.get(match.group(1).strip())
            if not mapped:
                raise KeyError(match.group(1))
            return mapped
        return formula_ref.sub(replace, expression)

    for table_key, field_key, field in remote_fields:
        if field_types.get(table_key, {}).get(field_key) != "Formula":
            continue
        prop = field.get("property")
        expression = prop.get("formulaExpression") if isinstance(prop, dict) else None
        if not isinstance(expression, str) or not expression.strip():
            continue
        try:
            translated = translate_formula(expression)
        except KeyError:
            continue
        if translated.strip():
            formulas[field_key] = translated

    app["tables"] = tables
    app["table_ids"] = table_ids
    app["field_types"] = field_types
    app["options"] = options
    app["i18n"] = i18n
    app["option_i18n"] = option_i18n
    app["roles"] = roles
    app["relations"] = relations
    app["formulas"] = formulas
    app["sources"] = sources
    app["pending"] = pending
    return config


def sync(version: Any, app_name: str = "", path: Path | None = None) -> dict[str, Any]:
    """Metadata sync only: refresh the semantic pack from the platform; data rows stay local."""
    source = Path(path) if path is not None else PACK
    if not isinstance(version, str) or version != file_version(source):
        raise ConflictError("configuration was changed by another operation; refresh the page before syncing")
    config = load_config(str(source))
    apps = config["metadata"]["apps"]
    target = app_name or next(iter(apps))
    if target not in apps:
        raise PackError("unknown app: {}".format(target))
    team_code = str(apps[target].get("team_code") or "").strip()
    if not team_code:
        raise PackError("app {} is missing team_code".format(target))
    remote_tables = fetch_remote(team_code)
    merge_remote(config, target, remote_tables)
    validate_config(config, allow_pending=True)
    app = config["metadata"]["apps"][target]
    db_path = data_backend.sqlite_path(config)
    if version != file_version(source):
        raise ConflictError("configuration was changed by another operation; refresh the page before syncing")
    data_backend.sqlite_backend(config, db_path).set_sync_status(
        "meta", json.dumps(config.get("metadata") or {}, ensure_ascii=False))
    write_config(str(source), config)
    return {
        "ok": True,
        "version": file_version(source),
        "config": config,
        "summary": {
            "tables": len(app["tables"]),
            "fields": sum(len(fields) for fields in app["tables"].values()),
            "options": len(app["options"]),
            "db": str(db_path),
        },
    }


def _remote_write(base: str, token: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
    response = _post_json(base, token, path, body)
    if isinstance(response, dict) and (response.get("errorCode") or response.get("success") is False):
        detail = response.get("errorMessage") or response.get("errorCode") or "remote write failed"
        raise RemoteError(str(detail))
    return response


def _remote_record_id(response: Any) -> str:
    def pick(node: Any) -> str:
        if isinstance(node, str):
            return node.strip()
        if isinstance(node, dict):
            for key in ("id", "recordId", "rowId"):
                value = node.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            for key in ("record", "row", "data"):
                found = pick(node.get(key))
                if found:
                    return found
        return ""

    data = response.get("data") if isinstance(response, dict) else response
    return pick(data) or pick(response)


# Remote write cannot bind these: computed fields and User fields come back as read shapes
# (it casts the JSON array straight to String[] and fails with HTTP 500), so they stay local-only.
PUSH_SKIP_TYPES = {"Formula", "AutoNumber", "User"}


def _write_fields(app: dict[str, Any], table_key: str, payload: dict[str, Any],
                  field_keys: set[str] | None = None) -> list[dict[str, Any]]:
    types = (app.get("field_types") or {}).get(table_key) or {}
    sources = app.get("sources") or {}
    items: list[dict[str, Any]] = []
    for field_key, value in (payload or {}).items():
        if field_keys is not None and field_key not in field_keys:
            continue
        if types.get(field_key) in PUSH_SKIP_TYPES:
            continue
        source = sources.get(field_key)
        if not source or value is None:
            continue
        items.append({"name": source, "value": value})
    return items


def _remote_add_record(base: str, token: str, team_code: str, app: dict[str, Any],
                       table_key: str, payload: dict[str, Any]) -> str:
    table_source = str((app.get("sources") or {}).get(table_key) or "")
    if not table_source:
        raise RemoteError("remote table {} has no source name".format(table_key))
    fields = _write_fields(app, table_key, payload)
    if not fields:
        raise RemoteError("local record for {} has no writable fields".format(table_source))
    response = _remote_write(base, token, REMOTE_ADD_PATH, {
        "appName": team_code, "tableName": table_source, "record": {"payloadFieldList": fields},
    })
    remote_id = _remote_record_id(response)
    if not remote_id:
        raise RemoteError("remote add returned no record ID for {}".format(table_source))
    return remote_id


def _remote_edit_record(base: str, token: str, team_code: str, app: dict[str, Any],
                        table_key: str, remote_id: str, fields: list[dict[str, Any]]) -> None:
    table_source = str((app.get("sources") or {}).get(table_key) or "")
    _remote_write(base, token, REMOTE_EDIT_PATH, {
        "appName": team_code, "tableName": table_source,
        "record": {"id": remote_id, "payloadFieldList": fields},
    })


def _remote_delete_record(base: str, token: str, team_code: str, app: dict[str, Any],
                          table_key: str, remote_id: str) -> None:
    table_source = str((app.get("sources") or {}).get(table_key) or "")
    _remote_write(base, token, REMOTE_DELETE_PATH, {
        "appName": team_code, "tableName": table_source, "record": {"id": remote_id},
    })


def database_tables(path: Path | None = None) -> dict[str, Any]:
    """Read-only overview of the local SQLite store (used by the config Database tab)."""
    source = Path(path) if path is not None else PACK
    config = load_config(str(source))
    return data_backend.database_overview(config)


def database_rows(table: str, page_num: Any = 1, page_size: Any = 50,
                  path: Path | None = None) -> dict[str, Any]:
    """Read-only paginated rows of one table from the local SQLite store."""
    source = Path(path) if path is not None else PACK
    config = load_config(str(source))
    if not str(table or "").strip():
        raise PackError("table is required")
    return data_backend.database_rows(config, str(table).strip(), page_num, page_size)


def initialize(version: Any, path: Path | None = None) -> dict[str, Any]:
    """Discard local business rows and rebuild them from the remote; metadata is untouched."""
    source = Path(path) if path is not None else PACK
    if not isinstance(version, str) or version != file_version(source):
        raise ConflictError("configuration was changed by another operation; refresh the page before initializing")
    import sync_engine
    return sync_engine.reinitialize(load_config(str(source)))


def main() -> int:
    try:
        data = state()
        if len(sys.argv) > 1 and sys.argv[1] == "--output":
            target = Path(sys.argv[2]).expanduser().resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(data), encoding="utf-8")
            print(json.dumps({"output": str(target), "file": display_path()}, ensure_ascii=False))
        else:
            print(json.dumps(data, ensure_ascii=False, indent=2))
    except (BuildError, PackError, OSError) as err:
        print("configuration failed: {}".format(err), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
