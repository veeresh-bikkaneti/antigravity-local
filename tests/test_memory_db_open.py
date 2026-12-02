"""The memory index opens from a string path, and a path that cannot be created is skipped."""
import os
import tempfile
import unittest
from pathlib import Path

from agl.app.probe import check_or_update_memory
from agl.platform.memory_store import MemoryDatabase

_NEXT_STEP = "create the folder, or pick a folder you can write to, then run again"


def _temp_outside_profile():
    """A temp directory whose path is not inside the user profile."""
    home = Path.home()
    roots = []
    system_root = os.environ.get("SYSTEMROOT")
    if system_root:
        roots.append(Path(system_root) / "Temp")
    roots.append(Path(tempfile.gettempdir()))
    for root in roots:
        if root.is_dir() and root != home and home not in root.parents:
            return tempfile.TemporaryDirectory(dir=root)
    return tempfile.TemporaryDirectory()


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
