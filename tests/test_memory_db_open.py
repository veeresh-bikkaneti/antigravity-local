"""The memory index opens from a string path, and a path that cannot be created is skipped."""
import os
import tempfile
import unittest
import uuid
from pathlib import Path

from agl.app.probe import check_or_update_memory
from agl.platform.memory_store import MemoryDatabase

_NEXT_STEP = "create the folder, or pick a folder you can write to, then run again"


def _writable_probe(root):
    """True when one throwaway folder can be created in `root`.

    A plain mkdir is used on purpose: on Python 3.14, tempfile.mkdtemp treats a
    PermissionError as a name clash while os.access() is optimistic about the
    folder, and retries forever when the ACLs deny it. mkdir fails fast
    instead, so the probe can rule such folders out before mkdtemp is called.
    """
    probe = root / f".agl-write-probe-{os.getpid()}-{uuid.uuid4().hex}"
    try:
        probe.mkdir()
    except OSError:
        return False
    try:
        probe.rmdir()
    except OSError:
        pass
    return True


def _temp_outside_profile():
    """A temp directory whose path is not inside the user profile.

    Skips the test when no writable folder outside the profile exists: plain
    Windows users usually cannot write SYSTEMROOT\\Temp, and their own temp
    folder is inside the profile, which the skip message must not mention.
    """
    home = Path.home()
    roots = []
    system_root = os.environ.get("SYSTEMROOT")
    if system_root:
        roots.append(Path(system_root) / "Temp")
    program_data = os.environ.get("ProgramData")
    if program_data:
        roots.append(Path(program_data))
    roots.append(Path(tempfile.gettempdir()))
    for root in roots:
        if (
            root.is_dir()
            and root != home
            and home not in root.parents
            and _writable_probe(root)
        ):
            return tempfile.TemporaryDirectory(dir=root)
    raise unittest.SkipTest("no writable temp folder outside the user profile")


class OpenMemoryIndex(unittest.TestCase):
    def test_a_str_path_whose_parent_exists_opens(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = str(Path(directory) / "index.sqlite")
            database = MemoryDatabase(db_path)
            with database.get_connection() as conn:
                self.assertEqual(conn.execute("select 1").fetchone()[0], 1)

    def test_a_parent_that_is_a_file_is_skipped_with_the_path_and_one_next_step(self):
        scratch = _temp_outside_profile()
        self.addCleanup(scratch.cleanup)
        parent = Path(scratch.name) / "not-a-folder"
        parent.write_text("x", encoding="utf-8")
        db_path = parent / "index.sqlite"
        lines = []

        class Ports:
            def index_memory(self):
                MemoryDatabase(db_path)

        check_or_update_memory(ports=Ports(), out=lines.append)
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertTrue(line.startswith("Memory index skipped:"))
        self.assertIn(str(db_path), line)
        self.assertIn(_NEXT_STEP, line.casefold())
        self.assertEqual(line.casefold().count(_NEXT_STEP), 1)
        self.assertNotIn(str(Path.home()).casefold(), line.casefold())


if __name__ == "__main__":
    unittest.main()
