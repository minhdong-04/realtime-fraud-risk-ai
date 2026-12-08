"""Kiểm thử khóa khớp phiên bản toàn kho lưu trữ (chống lệch version giữa API, CI, Frontend, CITATION và PyPI)."""

from __future__ import annotations

import json
from pathlib import Path
import re

from backend.apps.api.main import app, health_check
import sentinelrisk_core

ROOT = Path(__file__).resolve().parents[3]


def test_platform_version_parity_across_all_manifests() -> None:
    """Bảo đảm app.version, /health, CITATION.cff, frontend/package.json và CI Docker smoke khớp tuyệt đối."""
    api_ver = app.version
    assert health_check()["version"] == api_ver

    pkg_ver = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))["version"]
    assert pkg_ver == api_ver, f"frontend/package.json ({pkg_ver}) != app.version ({api_ver})"

    cff_text = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    cff_match = re.search(r'^version:\s*"([^"]+)"', cff_text, flags=re.MULTILINE)
    assert cff_match and cff_match.group(1) == api_ver, f"CITATION.cff != app.version ({api_ver})"

    ci_text = (ROOT / ".github/workflows/test.yml").read_text(encoding="utf-8")
    ci_match = re.search(r'assert app\.version == \\"([^\\]+)\\"', ci_text)
    assert ci_match and ci_match.group(1) == api_ver, f".github/workflows/test.yml != app.version ({api_ver})"


def test_sentinelrisk_core_version_matches_pyproject() -> None:
    """Bảo đảm sentinelrisk_core.__version__ khớp packages/sentinelrisk-core/pyproject.toml."""
    toml_text = (ROOT / "packages/sentinelrisk-core/pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', toml_text, flags=re.MULTILINE)
    assert m and m.group(1) == sentinelrisk_core.__version__
