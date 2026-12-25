# V4.0 implementation status

V4 is developed on `feature/v4-professional-foundation`. The original Tkinter app
remains intact as `windows_control_center.py`.

## Foundation in this branch
- Optional PySide6 desktop shell with Windows 11 Fluent-inspired styling.
- Modular read-mostly services for hardware snapshots, network information,
  maintenance recommendations, security status, app-settings backup,
  allowlisted automation, game-session monitoring, and plugin manifest discovery.
- Plugin manifests are read as data only; third-party code is not imported or executed.
- Existing command catalog, favorites, custom commands, maintenance entry points,
  diagnostics export and read-only process viewer remain available in the legacy app.
- Unit tests cover service contracts and safe-input boundaries.

## Deliberate limitations
- GPU/CPU temperatures and SMART health require hardware-specific support.
- Maintenance does not delete files or modify the registry.
- Security pages do not disable Defender or Windows Firewall.
- Game mode is monitoring-only.
- Backup currently covers this application's settings file only.
- Plugins are discovered but not loaded; a permissioned plugin API is a later milestone.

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
