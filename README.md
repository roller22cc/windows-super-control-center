# Windows Super Control Center

[![MIT License](https://img.shields.io/github/license/roller22cc/windows-super-control-center)](LICENSE)
[![Windows tests](https://github.com/roller22cc/windows-super-control-center/actions/workflows/test-windows.yml/badge.svg)](https://github.com/roller22cc/windows-super-control-center/actions/workflows/test-windows.yml)
[![CodeQL](https://github.com/roller22cc/windows-super-control-center/actions/workflows/codeql.yml/badge.svg)](https://github.com/roller22cc/windows-super-control-center/actions/workflows/codeql.yml)
[![Latest release](https://img.shields.io/github/v/release/roller22cc/windows-super-control-center?include_prereleases)](https://github.com/roller22cc/windows-super-control-center/releases)


**A desktop toolkit for Windows system monitoring, diagnostics, maintenance, and safe automation.**

Windows Super Control Center is an MIT-licensed, open-source Windows desktop application. V4 uses Python + PySide6 and a Fluent-inspired interface. The legacy V3/Tkinter entry point remains available.

> **Current candidate: V4.0.0 RC2 (publication pending).** This is a public release candidate for evaluation, not a final stable release. Until the RC2 Release is published, candidate artifacts are available from the [GitHub Actions workflow runs](https://github.com/roller22cc/windows-super-control-center/actions/workflows/package-v4-rc.yml). Please read the release notes and verify the published SHA-256 checksum before running a download.

[**View GitHub Releases**](https://github.com/roller22cc/windows-super-control-center/releases) · [**View RC build workflow**](https://github.com/roller22cc/windows-super-control-center/actions/workflows/package-v4-rc.yml) · [Report a bug](https://github.com/roller22cc/windows-super-control-center/issues/new) · [Security policy](SECURITY.md)

**English | [简体中文](#简体中文)**

## Highlights

- System overview and hardware monitoring.
- Windows maintenance entry points and read-only diagnostics.
- Network diagnostics and connectivity checks.
- Allowlisted automation workflows.
- Security status information and confirmation safeguards.
- Game-session monitoring and aggregated CPU/memory metrics.
- Configuration backup and restore.
- Plugin manifest management (third-party plugin code is not executed).
- Privacy-conscious JSON and self-contained HTML diagnostic reports.

## Download

Get the latest public build from [GitHub Releases](https://github.com/roller22cc/windows-super-control-center/releases). For the current V4.0.0 RC2 candidate, download the Windows x64 ZIP and the accompanying `SHA256SUMS.txt` file. Verify the ZIP against the checksum before extracting it.

**Security notice:** Windows binaries are currently published without Authenticode signatures by project policy. Windows may show SmartScreen or unknown-publisher warnings. SHA-256 helps verify file integrity against the published checksum, but does not authenticate the publisher or remove those warnings. Download only from this repository's Releases page.

## 简体中文

Windows Super Control Center 是一个基于 MIT 许可证开源的 Windows 桌面管理工具，提供系统监控、诊断、维护和安全自动化功能。V4 使用 Python + PySide6，保留原有 V3/Tkinter 启动入口。

**当前候选版本：V4.0.0 RC2（正式发布页面尚待创建）。** 这是公开候选测试版，并非最终稳定版。在 RC2 Release 发布前，可从 [GitHub Actions 构建记录](https://github.com/roller22cc/windows-super-control-center/actions/workflows/package-v4-rc.yml)获取候选构建。下载前请阅读发布说明，并验证 SHA-256 校验值。

[**查看 GitHub Releases**](https://github.com/roller22cc/windows-super-control-center/releases) · [**查看 RC 构建工作流**](https://github.com/roller22cc/windows-super-control-center/actions/workflows/package-v4-rc.yml) · [提交问题](https://github.com/roller22cc/windows-super-control-center/issues/new) · [安全政策](SECURITY.md)

### 主要功能

- 系统概览与硬件监控。
- Windows 维护入口与只读诊断。
- 网络诊断与连通性检查。
- 基于允许列表的自动化工作流。
- 安全状态信息与操作确认机制。
- 游戏会话监控及 CPU/内存聚合指标。
- 配置备份与恢复。
- 插件清单管理（当前不会执行第三方插件代码）。
- 注重隐私的 JSON 与独立 HTML 诊断报告。

### 下载与安全说明

请从 [GitHub Releases](https://github.com/roller22cc/windows-super-control-center/releases) 获取公开版本。V4.0.0 RC2 候选版请下载 Windows x64 ZIP 和配套的 `SHA256SUMS.txt`，解压前先核对校验值。

**安全提示：** 根据项目当前发布政策，Windows 程序暂不提供 Authenticode 数字签名。Windows 可能显示 SmartScreen 或未知发布者警告。SHA-256 可用于核对文件是否与公布的校验值一致，但不能验证发布者身份，也不能消除这些警告。请只从本仓库的 Releases 页面下载。


## Project documentation

- [Architecture overview](ARCHITECTURE.md) — application entry points, service responsibilities, CI scope, and safety boundaries.
- [V4 roadmap](README-V4-ROADMAP.md) — planned work and current project direction.
- [Release checklist](RELEASE_CHECKLIST_V4.0.0.md) — evidence required before a stable V4 release.
- [Code signing policy](CODE_SIGNING_POLICY.md) — signing status and release integrity expectations.

## Community and contributing

We welcome bug reports, feature ideas, documentation improvements, and code contributions.

- [Contributing guide](CONTRIBUTING.md) — development setup, testing, and pull request expectations.
- [Code of Conduct](CODE_OF_CONDUCT.md) — expectations for respectful participation.
- [Support](SUPPORT.md) — where to ask questions and how to report problems.
- [Security policy](SECURITY.md) — private vulnerability reporting guidance.

Please use the issue forms to submit reproducible bug reports or feature requests. Do not post credentials, tokens, personal information, or unredacted diagnostic reports.


## V4 功能

- **系统概览**：CPU、内存、磁盘、系统与网络摘要。
- **硬件监控**：硬件清单、GPU 统一采集接口、可用的厂商遥测、GPU 历史采样与趋势。
- **维护中心**：Windows 系统管理入口和只读诊断。
- **网络诊断**：网络信息与连通性检查。
- **自动化中心**：受允许列表约束的任务及计划操作。
- **安全中心**：安全状态信息和安全确认机制。
- **游戏中心**：已知游戏进程识别、游戏会话记录及 CPU/内存指标。
- **备份中心**：应用配置备份与恢复。
- **插件管理**：管理插件清单元数据；当前不会导入或执行第三方插件代码。
- **报告中心**：导出 JSON 数据或自包含 HTML 性能报告，包含可用硬件、GPU、温度、网络与游戏会话摘要。

GPU 数据取决于显卡、驱动和厂商工具。当前不能提供的指标会标记为不可用，不会以估算值冒充实时遥测。FPS/帧时间采集不属于当前已验证功能。

## 环境要求

- Windows 10 / Windows 11
- V4 图形界面：Python 3.10 或更高版本
- 原版 V3/Tkinter 入口：Python 3.9 或更高版本
- `psutil` 用于可选的资源和进程信息
- `PySide6` 用于 V4 图形界面

## 运行 V4 预览版

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ui.txt
python wsc_v4.py
```

## 运行原版入口

```powershell
python -m pip install -r requirements.txt
python windows_control_center.py
```

也可以使用仓库中的批处理启动脚本启动原版应用。

## 安全边界

- 进程及硬件页面以只读监控为主，不会自动结束进程。
- 插件管理当前仅安装、读取和移除插件清单，不执行第三方插件代码。
- 自动化操作由允许列表限制；不接受任意命令作为计划任务。
- 不会自动删除用户文件、修改注册表或关闭 Windows 安全服务。
- 报告默认省略主机名、本机 IP、网卡名称、游戏名称、PID、命令行和用户目录；仅保留必要的聚合性能指标。
- 未配置有效 Authenticode 证书时，Windows EXE 保持未签名；SHA-256 校验和构建证明不等同于代码签名，也不会自动消除 SmartScreen 警告。

## 测试与安全自动化

GitHub Actions 对 Windows Server 2022 和 2025、Python 3.12 执行编译、V4 UI 启动和服务测试。该 CI 不替代 Windows 10/11 消费者设备实机验收。V4 预览构建和候选包会运行 pip-audit 依赖漏洞检查。CodeQL 会对 Python 代码执行定期和 PR 安全分析；Dependabot 每周检查 Python 与 GitHub Actions 依赖更新。

CI 通过不等同于在所有 Windows 10/11 设备、显卡驱动及安全软件组合上的实机验证，也不等同于独立渗透测试或安全认证。安全问题报告方式见 [SECURITY.md](SECURITY.md)。

## 发布与代码签名

正式版本、Windows ZIP 和 SHA-256 校验文件将通过 GitHub Releases 发布。根据当前项目政策，Windows 二进制文件不进行 Authenticode 数字签名，也不申请 SignPath 证书。Windows 可能显示 SmartScreen 或未知发布者警告。SHA-256 仅用于完整性核对，不等同于发布者身份验证。详情见 [代码签名与发布完整性政策](CODE_SIGNING_POLICY.md)。当前 V4 仍在预览阶段，未完成正式发布验收。

## 许可证

[MIT License](LICENSE)
