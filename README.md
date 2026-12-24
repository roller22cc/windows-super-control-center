# Windows 超级控制中心

一个面向 Windows 10 / Windows 11 的轻量级桌面工具箱，使用 Python + Tkinter 构建。

## 功能

- **系统概览**：显示 Windows 版本、设备名称，以及 CPU、内存、系统盘和网络概况。
- **指令中心**：按类别搜索 Windows 快捷键、`Win + R` 入口和常用 CMD 命令；支持收藏、自定义条目、复制和打开入口。
- **维护与工具**：快速打开 Windows 更新、存储、启动应用、磁盘清理、设备管理器等系统页面。
- **进程查看**：只读显示进程 PID、名称、内存占用和状态。
- **诊断报告**：导出基础系统与资源信息为 TXT 文件。
- **主题**：提供深浅主题切换。

## 环境

- Windows 10 / Windows 11
- Python 3.9 或更高版本
- `tkinter`（通常随 Windows 官方 Python 安装包提供）
- `psutil` 为可选依赖；安装后启用实时资源与进程信息

## 运行

```powershell
python -m pip install -r requirements.txt
python windows_control_center.py
```

也可以双击 `start_windows_super_control_center.bat`。若不安装 `psutil`，指令库和系统入口仍可使用。

## 下载 Windows EXE

从 [GitHub Releases](https://github.com/roller22cc/windows-super-control-center/releases) 下载 Windows x64 版本。发布包包含 `SHA256SUMS.txt`，可在 PowerShell 中验证：

```powershell
Get-FileHash .\\WindowsControlCenter.exe -Algorithm SHA256
```

将显示的 SHA256 值与 `SHA256SUMS.txt` 中的值比较，必须完全一致。

## Code signing policy

本项目的代码签名提供方、维护者角色、手动签名审批和隐私政策见 [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md)。

## 安全与签名说明

- 发布工作流会运行 Python 依赖漏洞审计，并生成 SHA-256 校验文件和 GitHub 构建来源证明（provenance attestation）。
- Authenticode 代码签名仅在仓库配置了 `WINDOWS_SIGNING_CERT_BASE64` 和 `WINDOWS_SIGNING_CERT_PASSWORD` 两个 Actions Secrets 后启用。
- 未配置有效代码签名证书时，EXE 仍然是未签名程序，Windows SmartScreen 仍可能显示警告。SHA-256 和构建证明用于校验来源/完整性，不等同于代码签名，也不会自动消除 SmartScreen 警告。
- 终端命令默认只复制，不由应用自动执行；打开系统入口前会显示确认提示。
- 进程页为只读，不提供结束进程功能。
- 不会自动删除文件、修改注册表或关闭 Windows 服务。
- 自定义命令由用户自行提供；运行前务必确认命令内容和来源。
- 不要关闭 Microsoft Defender 或其他安全软件来绕过 SmartScreen。

## 打包为 EXE

双击 `build_exe.bat`，脚本将安装 PyInstaller 并生成 `dist/WindowsControlCenter.exe`。

## 配置

收藏和自定义命令保存在 `%APPDATA%\\WindowsControlCenter\\settings.json`。

## 测试与兼容性

GitHub Actions 会在 Windows Server 2022/2025 环境中，对 Python 3.9、3.12 和 3.13 运行编译及冒烟测试。这些 CI 测试不能替代真实 Windows 10/11 桌面、不同硬件和安全软件环境下的实机测试。

## 许可证

本项目采用 [MIT License](LICENSE)。
