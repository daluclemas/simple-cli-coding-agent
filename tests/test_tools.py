import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import tools


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.patcher = patch.object(tools, "WORKSPACE", self.root)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.temporary.cleanup()

    def test_list_and_read(self):
        (self.root / "sample.py").write_text("print(1 + 1)\n", encoding="utf-8")
        self.assertIn("sample.py", tools.list_files())
        self.assertEqual(tools.read_file("sample.py"), "print(1 + 1)\n")

    def test_write(self):
        self.assertIn("Saved", tools.write_file("hello.py", "print('Hi')\n"))
        self.assertEqual(tools.read_file("hello.py"), "print('Hi')\n")

    def test_prevent_traversal(self):
        for name in ("../outside.py", "/etc/passwd", "..\\outside.py", ".env"):
            with self.subTest(name=name), self.assertRaises(tools.ToolError):
                tools.safe_path(name)

    def test_prevent_bad_extension(self):
        with self.assertRaises(tools.ToolError):
            tools.write_file("bad.exe", "abc")

    def test_run_python(self):
        tools.write_file("script.py", "print('Done')\n")
        self.assertIn("Done", tools.run_python("script.py"))

    def test_symlink_outside(self):
        external = self.root.parent / "dalu_external_test.py"
        try:
            (self.root / "link.py").symlink_to(external)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks require permission on this machine")
        with self.assertRaises(tools.ToolError):
            tools.safe_path("link.py")


if __name__ == "__main__":
    unittest.main()
