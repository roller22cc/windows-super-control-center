# Security Policy

## Supported versions

Security fixes are currently intended for the latest published release.

## Reporting a vulnerability

Please do not publish exploit details in a public issue. Use GitHub's private vulnerability reporting feature for this repository, if enabled, or contact the repository maintainer privately through their GitHub profile.

Include the affected version, Windows version, reproduction steps, and impact. Do not include personal data or secrets.

## Release integrity

Official Windows binaries are published through GitHub Actions. Releases include SHA-256 checksums. Verify the checksum before running a downloaded executable.

A checksum or build provenance attestation does not mean the executable is Authenticode-signed. SmartScreen may continue to warn about unsigned or low-reputation applications.
