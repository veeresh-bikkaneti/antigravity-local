"""Home Chat storage: one folder per persona under a personas dir, JSON files inside it.

Layout: <root>/<persona-id>/{persona.json, history.json, facts.json}. Every read and write is
scoped to that one folder, so one persona can never read or change another persona's files.
"""
import json
import re
from pathlib import Path

from agl.core import home_chat as core
from agl.platform import userdata

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def default_dir():
    """The default personas folder, under the same user-data root as the rest of the tool."""
    return userdata.data_dir() / "personas"


class PersonaStore:
    """Personas, their chat history and their remembered facts, siloed per persona id."""

    def __init__(self, root):
        self.root = Path(root)

    def _folder(self, persona_id):
        if not _ID_RE.match(persona_id or ""):
            raise ValueError(f"bad persona id: {persona_id!r}")
        return self.root / persona_id

    @staticmethod
    def _read(path, fallback):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return fallback

    @staticmethod
    def _write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)

    # -- personas ---------------------------------------------------------
    def create(self, name, system_prompt="", model=""):
        fields = core.validate_persona(name, system_prompt, model)
        pid = core.persona_id(fields["name"], [p["id"] for p in self.list()])
        persona = {"id": pid, **fields}
        self._write(self._folder(pid) / "persona.json", persona)
        self._write(self._folder(pid) / "history.json", [])
        self._write(self._folder(pid) / "facts.json", [])
        return persona

    def get(self, persona_id):
        path = self._folder(persona_id) / "persona.json"
        if not path.is_file():
            raise KeyError(persona_id)
        return self._read(path, {})

    def list(self):
        if not self.root.is_dir():
            return []
        out = []
        for folder in sorted(self.root.iterdir()):
            if folder.is_dir() and (folder / "persona.json").is_file():
                out.append(self._read(folder / "persona.json", {}))
        return [p for p in out if p.get("id")]

    def update(self, persona_id, name=None, system_prompt=None, model=None):
        persona = self.get(persona_id)
        fields = core.validate_persona(
            persona["name"] if name is None else name,
            persona.get("system_prompt", "") if system_prompt is None else system_prompt,
            persona.get("model", "") if model is None else model)
        persona.update(fields)
        self._write(self._folder(persona_id) / "persona.json", persona)
        return persona

    def delete(self, persona_id):
        folder = self._folder(persona_id)
        self.get(persona_id)
        for name in ("persona.json", "history.json", "facts.json"):
            (folder / name).unlink(missing_ok=True)
        folder.rmdir()

    # -- history and facts --------------------------------------------------
    def history(self, persona_id):
        self.get(persona_id)
        return self._read(self._folder(persona_id) / "history.json", [])

    def append_history(self, persona_id, role, content):
        rows = self.history(persona_id)
        rows.append({"role": role, "content": content})
        self._write(self._folder(persona_id) / "history.json", rows)

    def facts(self, persona_id):
        self.get(persona_id)
        return self._read(self._folder(persona_id) / "facts.json", [])

    def add_fact(self, persona_id, fact):
        rows = self.facts(persona_id)
        rows.append(fact)
        self._write(self._folder(persona_id) / "facts.json", rows)

    def hard_reset(self, persona_id, confirm=False):
        """Delete only this persona's history and facts. Needs an explicit confirmation.

        The persona itself (name, instructions, model) survives, per spec 1.4 F-4.
        """
        if confirm is not True:
            raise ValueError("hard reset needs explicit confirmation (confirm=True)")
        self.get(persona_id)
        self._write(self._folder(persona_id) / "history.json", [])
        self._write(self._folder(persona_id) / "facts.json", [])
