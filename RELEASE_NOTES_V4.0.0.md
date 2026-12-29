# Windows Super Control Center V4.0.0 RC2 — Release Candidate

**Status:** RC2 release candidate / preview. Not a final stable release.

## RC2 documentation and packaging updates

- Clarifies that RC2 publication is pending until its GitHub Release is created.
- Includes the project documentation referenced by the README in the standalone package.
- Removes unnecessary disclosure of the maintainer's account security configuration.

## Highlights

- New PySide6 desktop interface with a Fluent-inspired layout.
- System overview, hardware monitoring, maintenance, network diagnostics and automation center.
- GPU inventory and best-effort telemetry for NVIDIA, AMD and Intel adapters where vendor tooling exposes data.
- Bounded local GPU history and game-session CPU/memory summaries.
- JSON and self-contained HTML performance reports.
- Configuration backup and plugin-manifest management. Plugin manifests are metadata only; third-party plugin code is not executed.

## Compatibility

- Windows 10 / Windows 11 target.
- V4 graphical interface: Python 3.10+ when running from source.
- Standalone Windows x64 package is built by GitHub Actions.
- The legacy Tkinter entry point remains available separately.

## Important limitations

- GPU temperature, power, utilization and memory metrics depend on the installed GPU, driver and vendor tooling. Unsupported metrics remain unavailable rather than being fabricated.
- FPS and frame-time capture are not included in this release candidate.
- CI tests do not replace real-device testing on Windows 10 and Windows 11 hardware.
- This candidate is intentionally published without Authenticode signing under the project's current release policy. Windows may show SmartScreen or unknown-publisher warnings. SHA-256 checksums help verify file integrity but do not authenticate the publisher or guarantee the absence of SmartScreen warnings.

## Verification before stable release

1. Confirm the latest Windows CI and V4 package workflow succeed.
2. Download and extract the ZIP on a clean Windows 10/11 machine.
3. Launch the executable, inspect core pages, generate HTML/JSON reports, and test configuration backup/restore.
4. Verify the SHA-256 value against `SHA256SUMS.txt`.
5. Confirm the release page clearly states that the Windows binaries are unsigned and includes the matching SHA-256 checksum.
6. Publish a stable tag only after maintainer acceptance of the real-device test results and all required release checks.
