import io
import unittest
from rich.console import Console
from ui import DaluUI


class UITests(unittest.TestCase):
    def setUp(self):
        self.buffer = io.StringIO()
        self.ui = DaluUI(Console(file=self.buffer, width=86, force_terminal=False))

    def test_markdown_code_fence_is_rendered(self):
        marker = chr(96) * 3
        self.ui.answer('Example:\n\n' + marker + 'python\nprint("Hi")\n' + marker)
        value = self.buffer.getvalue()
        self.assertIn('print("Hi")', value)
        self.assertNotIn(marker, value)

    def test_read_file_highlights_and_labels(self):
        self.ui.code('print(123)', 'hello.py')
        self.assertIn('hello.py', self.buffer.getvalue())
        self.assertIn('print', self.buffer.getvalue())


if __name__ == '__main__':
    unittest.main()
