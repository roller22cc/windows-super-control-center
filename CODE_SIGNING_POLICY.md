# Code signing and release integrity policy

## Project

Windows Super Control Center  
Repository: https://github.com/roller22cc/windows-super-control-center  
License: MIT

## Release signing status

The project currently publishes Windows binaries **without Authenticode code signing**. The maintainer has chosen not to pursue SignPath Foundation or purchase a code-signing certificate at this time.

No release, executable, installer, or download page may claim or imply that an artifact is digitally signed unless a future release is actually signed and its signature has been independently verified.

This is a release-policy choice, not a claim that unsigned binaries provide the same publisher authentication or SmartScreen reputation as signed binaries. Windows may display SmartScreen or unknown-publisher warnings. Users should download software only from this repository's official GitHub Releases page and decide whether to run it.

## Integrity verification

Each published Windows ZIP should include a SHA-256 checksum generated from the exact release file. Users can verify it in PowerShell:

```powershell
Get-FileHash .\WindowsSuperControlCenterV4-Windows-x64.zip -Algorithm SHA256
```

Compare the resulting hash with the matching entry in `SHA256SUMS.txt`.

A matching SHA-256 checksum helps detect accidental corruption or changes relative to the published checksum. It does **not** authenticate the publisher, prove that the source code is safe, or replace Authenticode signing.

## Build and release integrity

- Official binaries must be built from this repository's source code by GitHub-hosted GitHub Actions runners.
- Release workflows must run dependency audits and relevant automated tests before packaging.
- Release assets and checksums must be attached to the corresponding GitHub Release.
- The maintainer must review the source revision, workflow result, package contents, and checksum before publishing.
- Do not include private certificates, signing keys, tokens, or credentials in the repository or release artifacts.
- If the project changes its signing policy in the future, update this document and verify the signed artifacts before making any signed-release claim.

## Maintainer and review

This project currently has one maintainer: [roller22cc](https://github.com/roller22cc). The maintainer reviews changes and approves releases. GitHub two-factor authentication is enabled. Contributions from others should be reviewed before merging.

## Privacy

The application should not transfer information to other networked systems unless specifically requested by the user or the person installing or operating it.
