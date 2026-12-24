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


if __name__ == "__main__":
    unittest.main()
