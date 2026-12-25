# V4.0.0 release checklist

This checklist is intentionally conservative. A green CI run alone is not sufficient for a stable Windows desktop release.

## Repository and CI

- [ ] Review the release-fix PR and confirm its final diff.
- [ ] Latest Windows compatibility workflow succeeds on the exact release commit on Windows Server 2022 and 2025.
- [ ] Latest V4 package workflow succeeds on the exact release commit.
- [ ] Downloaded artifact opens and extracts without errors.
- [ ] SHA-256 manifest matches the downloaded ZIP.

## Windows real-device acceptance

- [ ] Test a clean Windows 10 installation.
- [ ] Test a clean Windows 11 installation.
- [ ] Launch and close repeatedly; check for startup crashes.
- [ ] Verify system overview, hardware inventory and network diagnostics.
- [ ] Verify GPU inventory on available NVIDIA / AMD / Intel hardware; unavailable telemetry is clearly identified.
- [ ] Verify game-session detection and report export.
- [ ] Verify JSON and HTML reports open and contain the expected fields.
- [ ] Verify configuration backup and restore.
- [ ] Verify plugin management does not execute third-party code.
- [ ] Verify the legacy Tkinter launcher remains usable.

## Security and signing

- [ ] Review dependencies and security audit output.
- [ ] Verify no secrets, private certificates, personal paths or local databases are included in the release package.
- [ ] Complete SignPath Foundation application and project acceptance.
- [ ] Configure signing only through the approved SignPath trusted build integration.
- [ ] Manually approve each signing request.
- [ ] Verify Authenticode signature and timestamp before marking the release signed.

## Publishing

- [ ] Update release notes with actual tested results.
- [ ] Confirm license and code-signing policy.
- [ ] Create a draft GitHub Release for maintainer review.
- [ ] Attach ZIP, SHA256SUMS.txt and signing status.
- [ ] Publish stable V4.0.0 only after all required checks are complete.
