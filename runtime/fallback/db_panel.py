# Copyright 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司)
# SPDX-License-Identifier: Apache-2.0
"""Offline stand-in for the database browser backend.

The browser belongs to the commercial build; the routes answer 404 before reaching this
module, and the calls raise so a stale page cannot read as an empty database.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

OFFLINE = "离线版不含数据库浏览 / this build has no database browser"


def database_tables(path: Path | None = None) -> dict[str, Any]:
    raise RuntimeError(OFFLINE)


def database_rows(table: str, page_num: Any = 1, page_size: Any = 50,
                  path: Path | None = None) -> dict[str, Any]:
    raise RuntimeError(OFFLINE)
