# Contributing

Thank you for considering a contribution to Windows Super Control Center (WSCC)!

感谢你考虑为 Windows Super Control Center（WSCC）作出贡献。

## Before you start / 开始之前

- Search existing [issues](https://github.com/roller22cc/windows-super-control-center/issues) and pull requests to avoid duplicate work.
- For a substantial change, open an issue first to discuss the proposed approach.
- Keep changes focused and explain the user impact.
- Never include passwords, API keys, access tokens, personal data, or machine-specific diagnostic data in issues, logs, screenshots, or commits.

## Development setup / 开发环境

V4 requires Windows 10/11 and Python 3.10 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-ui.txt
```

Run V4 with `python wsc_v4.py`; run the legacy entry point with `python windows_control_center.py`.

Install test dependencies only when required by the repository's test instructions. A local test run does not replace Windows CI checks.

## Pull request process / 提交流程

1. Fork the repository and create a focused branch from `main`.
2. Make the smallest coherent change that solves the problem.
3. Add or update tests for behavior changes.
4. Run relevant tests and describe exactly what you ran and its result.
5. Update user-facing documentation when behavior or setup changes.
6. Open a pull request using the repository template. Include motivation, implementation summary, test evidence, and known limitations.
7. Do not claim tests or compatibility checks that were not actually performed.

## Quality and security expectations / 质量与安全要求

- Preserve the project's safety boundaries: no arbitrary command execution, destructive actions, or disabling Windows security controls without explicit user intent and safeguards.
- Prefer least privilege. Request elevation only when a specific operation requires it.
- Avoid collecting or exporting personally identifying system information. Redact sensitive values in tests and examples.
- Explain why new dependencies are needed.
- Do not commit generated binaries, local settings, secrets, or unrelated formatting changes.
- State Windows versions, Python versions, and hardware assumptions where relevant.

## Reporting vulnerabilities / 漏洞报告

Do not report exploitable vulnerabilities in public issues. Follow [SECURITY.md](SECURITY.md) for private reporting instructions.

## License / 许可证

By submitting a contribution, you agree that it may be distributed under the repository's MIT License. You retain copyright in your contribution.
