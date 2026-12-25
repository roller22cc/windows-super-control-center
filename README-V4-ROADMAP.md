# V4.0 implementation status

V4 is developed on `feature/v4-professional`. The original Tkinter app
remains intact as `windows_control_center.py`.

## Implemented in this development branch
- Optional PySide6 Fluent-inspired desktop shell with 11 navigation pages.
- Live CPU, memory, system disk and network counters when psutil is available.
- Optional NVIDIA telemetry through `nvidia-smi`; Windows PhysicalDisk health query.
- Network adapter inventory and validated ping input.
- Read-only temporary-folder preview; no automatic deletion.
- Read-only Defender/firewall status, common Run-key inventory and Authenticode file check.
- Fixed allowlist automation with workflow save/load/validation and explicit run confirmation.
- Application settings ZIP backup and validated restore.
- Plugin manifest validation and metadata-only install/uninstall; plugin code is never loaded.
- Original V3 command center remains launchable and unchanged.

## Safety and scope
- Maintenance is preview-only; it does not delete files or modify the registry.
- Security inventory is informational and does not certify a file as safe or malicious.
- Plugins are metadata-only. This is not yet an executable plugin SDK or marketplace.
- GPU telemetry currently targets NVIDIA; AMD/Intel support needs separate adapters.
- PhysicalDisk health is whatever Windows Storage cmdlets expose; it is not a full SMART diagnostic.
- Backup covers only this application's settings file.
- Real Windows 10/11 desktop, hardware, and packaged-EXE validation remain required.

## Run
Legacy UI (Python 3.9+):
```powershell
python windows_control_center.py
```

V4 UI (Python 3.10+):
```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ui.txt
python wsc_v4.py
```
