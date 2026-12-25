# Security Policy

## Supported versions

Security fixes are intended for the latest supported release. The V4 feature branch is a preview and must not be treated as a production security-certified release.

## Reporting a vulnerability

Please do not publish exploit details in a public issue. Use GitHub's private vulnerability reporting feature for this repository, if enabled, or contact the repository maintainer privately through their GitHub profile.

Include the affected version, Windows version, reproduction steps, and impact. Do not include personal data or secrets.

## Automated checks

The repository uses Windows compatibility tests, dependency vulnerability auditing with pip-audit, and scheduled CodeQL analysis. Dependabot is configured to check Python and GitHub Actions dependencies weekly. These checks reduce risk but do not replace independent security testing or a full penetration test.

## Release integrity

Official Windows binaries are published through GitHub Actions. Releases include SHA-256 checksums. Verify the checksum before running a downloaded executable.

A checksum or build provenance attestation does not mean the executable is Authenticode-signed. SmartScreen may continue to warn about unsigned or low-reputation applications.
