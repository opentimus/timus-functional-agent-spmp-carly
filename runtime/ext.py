# Copyright 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司)
# SPDX-License-Identifier: Apache-2.0
"""Resolve where the pipeline modules are imported from.

Priority, highest first:

  $CARLY_EXT                      an explicit overlay directory
  private/ext                     the overlay kept in this checkout, never published
  ~/.carly/ext                    the conventional overlay location
  skills/timus-app-data/scripts   the pipeline shipped in this checkout
  runtime/fallback                offline stand-ins, reached only when a module is absent

A commercial build drops the modules it keeps private into an overlay directory and they
shadow the ones here without this tree being touched. When no overlay exists the fallback
keeps a plain checkout runnable with the cloud features switched off.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "skills" / "timus-app-data" / "scripts"
FALLBACK = Path(__file__).resolve().parent / "fallback"
CHECKOUT = ROOT / "private" / "ext"
CONVENTIONAL = "~/.carly/ext"
ENV = "CARLY_EXT"


def overlays() -> list[Path]:
    """Directories that may replace a module, in priority order."""
    found: list[Path] = []
    for item in (os.environ.get(ENV, "").strip(), str(CHECKOUT), CONVENTIONAL):
        if not item:
            continue
        path = Path(item).expanduser()
        if path.is_dir() and path not in found:
            found.append(path)
    return found


def search_path() -> list[Path]:
    """Every module directory, highest priority first."""
    paths = overlays()
    for path in (LOCAL, FALLBACK):
        if path.is_dir() and path not in paths:
            paths.append(path)
    return paths


def activate() -> list[Path]:
    """Put the module directories on sys.path and return them in priority order."""
    paths = search_path()
    for path in reversed(paths):
        entry = str(path)
        if entry in sys.path:
            sys.path.remove(entry)
        sys.path.insert(0, entry)
    return paths


def capabilities() -> frozenset:
    """What this build may show: the overlay declares its own list, a plain checkout gets the demo set."""
    try:
        import capabilities as declared
        return frozenset(getattr(declared, "CAPABILITIES", ()))
    except ImportError:
        return frozenset({"settings", "members"})


def panels() -> dict:
    """Tabs the overlay adds to a page: {"css": ..., "script": ..., "tabs": [{key, label, capability, panel}]}."""
    for folder in overlays():
        path = folder / "panels" / "panels.json"
        if path.is_file():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                return {}
    return {}


def asset(name: str, suffix: str = ".html") -> str:
    """A page fragment shipped by the overlay (panels/<name><suffix>); empty when the build has none."""
    for folder in overlays():
        path = folder / "panels" / (name + suffix)
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return ""
