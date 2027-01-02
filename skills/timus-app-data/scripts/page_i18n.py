#!/usr/bin/env python3
# Copyright 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司)
# SPDX-License-Identifier: Apache-2.0
"""UI i18n: inject the language setting and the message dictionary into pages. Standard library only.

English is the source language of all UI copy, so pages always receive a dictionary script:
- zh pages get assets/i18n/en-zh.json, which renders English source copy into Chinese;
- en pages get assets/i18n/zh-en.json, which renders Chinese platform data and metadata labels
  (status values, table names, option labels) into English.
The i18n.js script is direction-agnostic: it maps the injected dictionary source text to target text.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
DICT_PATH = ASSETS / "i18n" / "en-zh.json"
LEGACY_DICT_PATH = ASSETS / "i18n" / "zh-en.json"
SCRIPT_PATH = ASSETS / "i18n" / "i18n.js"
DEFAULT_LANG = "zh"
FORM_KEY = "表单"
HIDE_STYLE = "<style>html[data-i18n-pending] body{visibility:hidden}</style>"

_cache: dict[str, Any] = {}


def normalize_lang(value: Any) -> str:
    text = str(value or "").strip().lower().replace("_", "-")
    if text.startswith("en"):
        return "en"
    return DEFAULT_LANG


def pack_lang(pack: dict[str, Any]) -> str:
    init = pack.get("init") if isinstance(pack, dict) else {}
    return normalize_lang((init or {}).get("language"))


def dict_path(lang: str | None = None) -> Path:
    return LEGACY_DICT_PATH if normalize_lang(lang) == "en" else DICT_PATH


def assets() -> tuple[Path, Path, Path]:
    return DICT_PATH, LEGACY_DICT_PATH, SCRIPT_PATH


def overlay_text(lang: str | None = None) -> dict[str, str]:
    """Copy the overlay's own views add; it is not part of the public dictionary."""
    try:
        from ext import overlays
    except ImportError:
        return {}
    section = "zh-en" if normalize_lang(lang) == "en" else "en-zh"
    merged: dict[str, str] = {}
    for folder in overlays():
        path = folder / "panels" / "i18n.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        extra = data.get(section) if isinstance(data, dict) else None
        if isinstance(extra, dict):
            merged.update({str(key): str(value) for key, value in extra.items()})
    return merged


def catalog(lang: str | None = None) -> dict[str, Any]:
    path = dict_path(lang)
    info = path.stat()
    stamp = (str(path), info.st_mtime_ns, info.st_size)
    cached = _cache.get(str(path))
    if not cached or cached[0] != stamp:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("the i18n dictionary must be an object")
        cached = (stamp, data)
        _cache[str(path)] = cached
    data = cached[1]
    extra = overlay_text(lang)
    if not extra:
        return data
    return {**data, "text": {**(data.get("text") or {}), **extra}}


def pack_labels(pack: dict[str, Any]) -> dict[str, str]:
    """Chinese/English names maintained in metadata: table names, field Chinese names (source without S.), enum items."""
    labels: dict[str, str] = {}
    apps = (pack or {}).get("apps") or {}
    if not isinstance(apps, dict):
        return labels
    for app in apps.values():
        if not isinstance(app, dict):
            continue
        i18n = app.get("i18n") or {}
        sources = app.get("sources") or {}
        tables = app.get("tables") or {}
        for table, fields in tables.items():
            names = i18n.get(table) or {}
            form = (names.get(FORM_KEY) or {}).get("en")
            table_zh = str(sources.get(table) or table)
            if form:
                labels.setdefault(table_zh, str(form))
            for field in fields or []:
                en = ((names.get(field) or {}).get("en"))
                if not en:
                    continue
                source = str(sources.get(field) or "")
                zh = source[2:] if source.startswith("S.") else source
                if zh:
                    labels.setdefault(zh, str(en))
        for options in (app.get("option_i18n") or {}).values():
            for option, langs in (options or {}).items():
                en = (langs or {}).get("en")
                if en:
                    labels.setdefault(str(option), str(en))
    return labels


def enums(pack: dict[str, Any]) -> dict[str, str]:
    """Metadata names that carry their own English label and are safe to translate anywhere.

    Two kinds: option values (status names, kinds) and table names. Short words are normally only
    translated inside controls, because the same word may be data (a project or member name); these
    are metadata, so board columns, lane headers, pills and column titles all read from here.
    """
    labels: dict[str, str] = {}
    for app in ((pack or {}).get("apps") or {}).values():
        if not isinstance(app, dict):
            continue
        sources = app.get("sources") or {}
        for table, names in (app.get("i18n") or {}).items():
            form = ((names or {}).get(FORM_KEY) or {}).get("en")
            name = str(sources.get(table) or "")
            if form and name:
                labels.setdefault(name, str(form))
        for options in (app.get("option_i18n") or {}).values():
            for option, langs in (options or {}).items():
                en = (langs or {}).get("en")
                if en and option:
                    labels.setdefault(str(option), str(en))
    return labels


def payload(pack: dict[str, Any], lang: str | None = None) -> dict[str, Any]:
    target = normalize_lang(lang if lang is not None else pack_lang(pack))
    data = catalog(target)
    text = dict(data.get("text") or {})
    if target == "en":
        for key, value in pack_labels(pack).items():
            text.setdefault(key, value)
    return {"lang": target, "text": text, "patterns": list(data.get("patterns") or [])}


def script(pack: dict[str, Any], lang: str | None = None) -> str:
    target = normalize_lang(lang if lang is not None else pack_lang(pack))
    blob = json.dumps(payload(pack, target), ensure_ascii=False).replace("</", "<\\/")
    body = SCRIPT_PATH.read_text(encoding="utf-8")
    # Enums ride in their own script tag so the dictionary tag keeps its exact shape for tooling.
    option_blob = json.dumps(enums(pack) if target == "en" else {}, ensure_ascii=False).replace("</", "<\\/")
    return ('<script>window.__LANG__="' + target + '";window.__I18N__=' + blob + ';</script>'
            + '<script>window.__I18N_ENUMS__=' + option_blob + ';</script>'
            + "<script>" + body + "</script>")


def inject(page: bytes | str, pack: dict[str, Any]) -> bytes:
    """Inject the dictionary and translation script for init.language (zh default, en optional)."""
    raw = page.decode("utf-8") if isinstance(page, (bytes, bytearray)) else str(page)
    lang = pack_lang(pack)
    snippet = HIDE_STYLE + script(pack, lang)
    html_lang = "en" if lang == "en" else "zh-CN"
    text = raw.replace('<html lang="zh-CN"', f'<html lang="{html_lang}" data-i18n-pending', 1)
    if 'data-i18n-pending' not in text:
        text = text.replace("<html", f'<html lang="{html_lang}" data-i18n-pending', 1)
    if "</head>" in text:
        text = text.replace("</head>", snippet + "</head>", 1)
    elif "</body>" in text:
        text = text.replace("</body>", snippet + "</body>", 1)
    else:
        text = text + snippet
    return text.encode("utf-8")
