"""G1 doctor: one self-check that reports Python, venv, Ollama, and the loaded model,
then prints exactly one next command. Facts arrive through ports; nothing is guessed."""
import types
import unittest

from agl.app import doctor


def _ports(ollama_on=True, loaded=None, version="3.12.3", installed=None):
    # The real ollama.installed_models returns a set (names plus short forms), so the fake does too.
    if installed is None:
        installed = lambda base, timeout=3: set(loaded or ())
    return types.SimpleNamespace(
        sys=types.SimpleNamespace(version=version, prefix="/x/venv", base_prefix="/x"),
        ollama=types.SimpleNamespace(
            check_service=lambda base, timeout=3: ollama_on,
            installed_models=installed),
        config=types.SimpleNamespace(ollama_api_base=lambda: "http://127.0.0.1:11434"))


class Doctor(unittest.TestCase):
    def test_all_good_reports_model_and_next_command(self):
        lines = []
        code = doctor.run_doctor(ports=_ports(loaded=["qwen2.5:14b"]), out=lines.append)
        text = "\n".join(lines)
        self.assertEqual(code, 0)
        self.assertIn("Python: 3.12.3", text)
        self.assertIn("virtual environment: yes", text)
        self.assertIn("Ollama: answering", text)
        self.assertIn("qwen2.5:14b", text)
        self.assertIn("Next: python run.py", text)

    def test_ollama_down_names_the_fix_as_the_next_command(self):
        lines = []
        code = doctor.run_doctor(ports=_ports(ollama_on=False), out=lines.append)
        text = "\n".join(lines)
        self.assertEqual(code, 1)
        self.assertIn("Ollama: not answering", text)
        self.assertIn("Next: ollama serve", text)

    def test_installed_models_as_a_set_shows_the_name_without_crashing(self):
        lines = []
        ports = _ports(installed=lambda base, timeout=3: {"qwen2.5:14b"})
        code = doctor.run_doctor(ports=ports, out=lines.append)
        text = "\n".join(lines)
        self.assertEqual(code, 0)
        self.assertIn("Models installed: qwen2.5:14b", text)
        self.assertIn("Next: python run.py", text)

    def test_empty_version_reports_not_reported_without_crashing(self):
        lines = []
        code = doctor.run_doctor(ports=_ports(version=""), out=lines.append)
        text = "\n".join(lines)
        self.assertEqual(code, 0)
        self.assertIn("Python: not reported", text)


if __name__ == "__main__":
    unittest.main()
