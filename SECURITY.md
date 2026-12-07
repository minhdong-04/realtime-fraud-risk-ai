# Security Policy

## Supported Versions

| Version | Supported | License |
| :--- | :---: | :--- |
| `2.1.x` (Latest) | Yes | `AGPL-3.0-only` (+ Commercial License for source code) |
| `2.0.x` (Legacy) | No | `MIT` (superseded) |

## Reporting a Vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Please report vulnerabilities privately through **[GitHub Security Advisories](https://github.com/minhdong-04/realtime-fraud-risk-ai/security/advisories/new)** with:
1. Affected component or endpoint (e.g., FastAPI auth/RBAC, WebSocket, CSV export, Dynamic Rule Engine, model loader, or `sentinelrisk-core`).
2. Step-by-step reproduction steps or a minimal proof of concept.
3. Expected security impact and any suggested remediation.

### Response Targets
- **Initial acknowledgment:** within 72 hours.
- **Triage & fix timeline:** critical/high issues prioritized for immediate patch release and coordinated disclosure.

### Scope Notes
- **In scope:** authentication/JWT bypass, RBAC privilege escalation, injection (SQL, CSV formula, path traversal), rate-limit bypass, secret exposure, and unsafe deserialization.
- **Out of scope:** default local development credentials enabled explicitly via `DEMO_PASSWORD` or `NEXT_PUBLIC_DEMO_MODE=true` on `localhost`, and third-party external services.
- **Audit status:** SentinelRisk AI has undergone static code audits (`ruff`, `gitleaks`, `pip-audit`, `npm audit`) and automated security regression tests, but has **not** yet received an independent third-party penetration test.
