# Architecture overview

This document describes the repository layout and the current high-level execution boundaries. It is intentionally an overview, not a promise that every hardware metric is available on every PC.

## Application entry points

- `wsc_v4.py`: V4 desktop application entry point. It creates the PySide6 application and the V4 main window.
- `windows_control_center.py`: retained legacy Tkinter application entry point.
- `wsc/`: V4 application package. The current service implementation is organized in `wsc/services.py`.

## Main responsibilities

| Area | Responsibility | Important boundary |
|---|---|---|
| Desktop UI | Presents V4 navigation and views using PySide6 | UI startup smoke test does not prove every Windows device configuration |
| Services | Collects and prepares system, hardware, network, game-session, backup, plugin-manifest, and report data | Hardware telemetry depends on OS, drivers, vendor tools, and device support |
| Legacy app | Retains the original Tkinter command-center entry point | Legacy behavior should remain covered when shared code changes |
| Tests | Unit and smoke coverage under `tests/` | Hosted Windows runners are not a substitute for testing consumer Windows 10/11 machines |
| CI and security | GitHub Actions workflows for Windows checks, packaging, CodeQL, and dependency updates | A passing workflow is evidence for that commit and environment only |

## Data and safety boundaries

- System and hardware readings should be treated as best-effort telemetry. Unsupported or unavailable readings must be reported as unavailable rather than fabricated.
- The plugin manager currently manages plugin manifest metadata; it does not execute third-party plugin code.
- Automation is constrained by the application's allowlist and confirmation safeguards. Do not bypass these controls to add convenience features.
- Diagnostic exports should minimize host-identifying information. Review and redact logs before sharing them publicly.
- Release checksums establish file integrity against accidental or malicious changes in transit; they are not Authenticode signatures.

## Developer validation

From a Windows development environment with the required dependencies installed:

```powershell
python -m compileall -q windows_control_center.py wsc wsc_v4.py tests
python -m unittest discover -s tests -v
```

For the V4 UI startup smoke check, install `requirements-ui.txt` and run:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
python -c "from PySide6.QtWidgets import QApplication; from wsc_v4 import MainWindow; app=QApplication([]); window=MainWindow(); assert window.stack.count() == 11; window.close()"
```

Use the same Python version and commands as the workflow when reproducing CI failures. Record the OS build and Python version in bug reports.

## Keeping this document current

Update this page when entry points, service boundaries, plugin execution behavior, automation safeguards, report privacy behavior, or CI validation scope changes. Prefer describing verified behavior over aspirational roadmap items.
