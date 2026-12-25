"""Cross-version smoke tests for the Windows Super Control Center."""
import unittest

import windows_control_center as app


class CommandCatalogTests(unittest.TestCase):
    def test_catalog_is_not_empty(self):
        self.assertGreater(len(app.COMMANDS), 0)

    def test_entries_have_five_nonempty_fields(self):
        for entry in app.COMMANDS:
            with self.subTest(entry=entry):
                self.assertEqual(len(entry), 5)
                self.assertTrue(all(isinstance(value, str) and value.strip() for value in entry))

    def test_command_kinds_are_supported(self):
        allowed = {"运行", "终端", "说明"}
        self.assertTrue(all(entry[4] in allowed for entry in app.COMMANDS))

    def test_core_shortcuts_are_present(self):
        names = {entry[1] for entry in app.COMMANDS}
        for name in ("锁定电脑", "打开设置", "任务管理器", "文件资源管理器"):
            self.assertIn(name, names)

    def test_launch_rejects_control_characters(self):
        from unittest.mock import patch
        import windows_control_center as module
        from unittest.mock import Mock
        instance = object.__new__(module.ControlCenter)
        instance.status = Mock()
        with patch.object(module.messagebox, "askyesno", return_value=True), \
             patch.object(module.messagebox, "showerror") as showerror, \
             patch.object(module.sys, "platform", "win32"), \
             patch.object(module.os, "startfile", create=True) as startfile:
            instance.launch("taskmgr\\n& powershell")
            startfile.assert_not_called()
            showerror.assert_called_once()

    def test_launch_never_invokes_cmd_interpreter(self):
        from unittest.mock import patch
        import windows_control_center as module
        from unittest.mock import Mock
        instance = object.__new__(module.ControlCenter)
        # launch() updates the status widget after dispatch. Provide a mock so
        # this unit test never opens a real Tk error dialog on a missing widget.
        instance.status = Mock()
        with patch.object(module.messagebox, "askyesno", return_value=True), \
             patch.object(module.messagebox, "showerror") as showerror, \
             patch.object(module.sys, "platform", "win32"), \
             patch.object(module.subprocess, "Popen") as popen:
            instance.launch("taskmgr")
            self.assertEqual(popen.call_args.args[0], ["taskmgr"])
            self.assertFalse(popen.call_args.kwargs.get("shell", False))
            showerror.assert_not_called()
            instance.status.set.assert_called_once()


if __name__ == "__main__":
    unittest.main()
