import io
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import selfsetup  # noqa: E402


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class SelfSetupTests(unittest.TestCase):
    def test_missing_packages(self):
        find = lambda m: None if m == "pypdf" else object()
        self.assertEqual(selfsetup.missing_packages({"pypdf": "pypdf", "json": "x"}, find), ["pypdf"])
        self.assertEqual(selfsetup.missing_packages({"json": "x"}, find), [])

    def test_console_python_prefers_python_exe(self):
        with mock.patch("os.path.exists", return_value=True):
            got = selfsetup.console_python(os.path.join("C", "venv", "pythonw.exe"))
        self.assertEqual(got, os.path.join("C", "venv", "python.exe"))
        self.assertEqual(selfsetup.console_python("/usr/bin/python3"), "/usr/bin/python3")

    def test_pip_install(self):
        calls = []

        def run(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "Successfully installed pypdf", "")
        ok, out = selfsetup.pip_install(["pypdf"], run=run)
        self.assertTrue(ok)
        self.assertEqual(calls[0][1:], ["-m", "pip", "install", "pypdf"])
        self.assertIn("Successfully", out)
        self.assertEqual(selfsetup.pip_install([], run=run), (True, ""))
        fail = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "blocked by policy")
        self.assertEqual(selfsetup.pip_install(["pypdf"], run=fail)[0], False)
        boom = mock.Mock(side_effect=OSError("blocked"))
        self.assertEqual(selfsetup.pip_install(["pypdf"], run=boom), (False, "blocked"))

    def test_has_model(self):
        tags = json.dumps({"models": [{"name": "llama3.2:latest"}, {"name": "nomic-embed-text:latest"}]}).encode()
        op = lambda *a, **k: Resp(tags)
        self.assertTrue(selfsetup.has_model("http://x", "nomic-embed-text", op))
        self.assertFalse(selfsetup.has_model("http://x", "mxbai-embed", op))
        down = mock.Mock(side_effect=OSError("refused"))
        self.assertIsNone(selfsetup.has_model("http://x", "nomic-embed-text", down))

    def test_pull_model(self):
        self.assertTrue(selfsetup.pull_model("http://x", "m", opener=lambda *a, **k: Resp(b'{"status": "success"}')))
        self.assertFalse(selfsetup.pull_model("http://x", "m", opener=mock.Mock(side_effect=OSError())))


if __name__ == "__main__":
    unittest.main()


def test_installed_app_never_runs_pip():
    assert selfsetup.missing_packages({"no_such_module_xyz": "x"}, frozen=True) == []
    assert selfsetup.missing_packages({"no_such_module_xyz": "x"}, frozen=False) == ["x"]
