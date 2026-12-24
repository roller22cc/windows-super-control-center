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

## 打包为 EXE

双击 `build_exe.bat`，脚本将安装 PyInstaller 并生成 `dist/WindowsControlCenter.exe`。

## 安全设计

- 终端命令默认只复制，不由应用自动执行。
- 打开系统入口前会显示确认提示。
- 进程页为只读，不提供结束进程功能。
- 不会自动删除文件、修改注册表或关闭 Windows 服务。
- 部分系统工具可能因 Windows 版本、组件或账户权限而不可用。

## 配置

收藏和自定义命令保存在 `%APPDATA%\\WindowsControlCenter\\settings.json`。

## 开发状态

这是一个早期版本。代码已完成静态语法检查；完整 UI 和系统行为仍需在真实 Windows 10/11 设备上测试。欢迎提交问题和改进建议。

## 许可证

本项目采用 [MIT License](LICENSE)。
