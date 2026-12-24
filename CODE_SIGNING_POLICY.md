# Code signing policy

## Project
Windows Super Control Center  
Repository: https://github.com/roller22cc/windows-super-control-center  
License: MIT

## Code signing provider

Free code signing provided by SignPath.io, certificate by SignPath Foundation.
Free code signing provided by SignPath.io, certificate by SignPath Foundation.

This project intends to use the SignPath Foundation certificate for official Windows release binaries after the project has been accepted and the signing configuration has been approved. Every release signing request will require manual approval. No unsigned build will be represented as signed.

## Maintainer roles
This project currently has one maintainer. The same person performs the following roles:

- Author / committer: [roller22cc](https://github.com/roller22cc)
- Reviewer: [roller22cc](https://github.com/roller22cc)
- Approver for each signing request: [roller22cc](https://github.com/roller22cc)

The maintainer has enabled GitHub two-factor authentication. Changes submitted by contributors who are not trusted committers must be reviewed by the maintainer before they are merged. Signing approval is a separate, manual release decision and is not automatic.

## Build and release integrity
Official binaries must be built from this repository's source code by GitHub-hosted GitHub Actions runners. The unsigned artifact must be uploaded to GitHub Actions before it is submitted to SignPath for signing. The signing workflow must use SignPath's GitHub trusted build system and must not expose API tokens in source files or logs.

## Privacy
This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

