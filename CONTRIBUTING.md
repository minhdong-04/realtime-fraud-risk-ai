# Contributing to SentinelRisk AI

Contributions—bug fixes, benchmark ablations, causal feature improvements, and documentation updates—are welcome.

## Development Workflow

1. Fork the repository and create a feature branch from `main`.
2. Follow the repository's enforced quality standards:
   - Keep every `.py`, `.ts`, and `.tsx` source file strictly under **300 physical lines** (`tests/quality/test_source_standards.py`).
   - Add a focused test for any non-trivial logic, security fix, or ML contract change.
3. Verify locally before opening a Pull Request:
   ```bash
   ruff check --select E4,E7,E9,F backend tests scripts notebooks packages
   python -m pytest tests/ packages/sentinelrisk-core/tests -q
   cd frontend && npm run lint && npm run build
   ```

## Contributor License Agreement (CLA) & Dual Licensing

SentinelRisk AI is dual-licensed: open-source under **`AGPL-3.0-only`**, with separate proprietary **Commercial Licenses** available for the software source code (see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE)).

To ensure the project can legally offer both licenses without ownership ambiguity, **by submitting a Pull Request or patch to this repository, you certify and agree that**:
1. **Origin (DCO):** Your contribution is your original work (or you have full legal authority to submit it) and does not incorporate restricted third-party proprietary code or non-commercial competition data.
2. **License Grant:** You retain copyright to your contribution, and you grant the project copyright holder (**Phan Võ Minh Đồng**) a perpetual, worldwide, non-exclusive, royalty-free, irrevocable copyright and patent license to use, modify, redistribute, and sublicense your contribution under **`AGPL-3.0-only`** and under separate **Commercial Licenses**.

For substantial external contributions or corporate contributors, a signed written CLA may be requested prior to merging. *(Note: this notice is provided for transparency and is not formal legal advice; organizations should review licensing terms with legal counsel.)*
