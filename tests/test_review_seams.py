"""Two seams the review found: the shell's saved-state reader, and what counts as a failed move of a corrupt index."""
import types
import unittest
from unittest import mock

import homeport
from agl.platform import memory_store
from agl.ui import memory_commands


class Marker(Exception):
    pass


class StateGoesThroughTheShell(unittest.TestCase):
    def test_restart_reads_state_through_the_shell(self):
        ports = mock.Mock()
        ports.ollama.loaded_models.return_value = []
        with mock.patch.object(homeport, "_state", side_effect=Marker), self.assertRaises(Marker):
            homeport._restart_ollama(ports, homeport.Control(), "http://127.0.0.1:11434", "32k")

    def test_facts_for_a_command_read_state_through_the_shell(self):
        actions = homeport._action_ports(mock.Mock(), None, homeport.Control())
        with mock.patch.object(homeport, "_state", side_effect=Marker), self.assertRaises(Marker):
            actions.facts()


class IndexErrors(unittest.TestCase):
    def ports(self, error):
        return types.SimpleNamespace(recover=mock.Mock(side_effect=error), db_path="index.db",
                                     move_error=memory_store.MoveAsideError)

    def test_a_plain_os_error_while_indexing_is_not_called_corruption(self):
        with self.assertRaises(PermissionError):
            memory_commands._run_index(self.ports(PermissionError("blocked")), False, object())

    def test_a_failed_move_says_so(self):
        with self.assertRaisesRegex(SystemExit, "Could not move the corrupt index aside"):
            memory_commands._run_index(self.ports(memory_store.MoveAsideError("busy")), False, object())

    def test_a_failed_move_is_still_an_os_error(self):
        self.assertTrue(issubclass(memory_store.MoveAsideError, OSError))


if __name__ == "__main__":
    unittest.main()
