"""Track C Home Chat: personas, siloed memory, hard reset, no-tools chat, network gate, default-off.

Fake PINs are test fixtures only, not real credentials.
"""
import json
import tempfile
import unittest
from pathlib import Path

from agl.app import home_chat as chat_app
from agl.core import home_chat as core
from agl.core import relay_trim
from agl.platform import home_chat_http as http_layer
from agl.platform import homeport_server as hs
from agl.platform.home_chat_store import PersonaStore

FAKE_PIN = "fake-test-pin-1234"  # fake fixture, not a real credential


def _snapshot_tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}


class TestPersonas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = PersonaStore(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_edit_switch_delete(self):
        a = self.store.create("Mum", system_prompt="Be kind", model="m1")
        b = self.store.create("Dad", system_prompt="Be brief", model="m2")
        self.assertNotEqual(a["id"], b["id"])
        self.store.update(a["id"], name="Mother", system_prompt="Be warm", model="m3")
        got = self.store.get(a["id"])
        self.assertEqual((got["name"], got["system_prompt"], got["model"]), ("Mother", "Be warm", "m3"))
        self.assertEqual({p["id"] for p in self.store.list()}, {a["id"], b["id"]})
        self.store.delete(a["id"])
        self.assertEqual([p["id"] for p in self.store.list()], [b["id"]])
        with self.assertRaises(KeyError):
            self.store.get(a["id"])

    def test_create_requires_name(self):
        with self.assertRaises(ValueError):
            self.store.create("  ")

    def test_traversal_id_refused(self):
        with self.assertRaises(ValueError):
            self.store.get("../evil")


class TestSiloAndRestart(unittest.TestCase):
    def test_persona_b_store_byte_identical_and_cannot_read_a(self):
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            a = store.create("A")
            b = store.create("B")
            before = _snapshot_tree(Path(d) / b["id"])
            store.append_history(a["id"], "user", "secret-for-a")
            store.add_fact(a["id"], "A likes tea")
            after = _snapshot_tree(Path(d) / b["id"])
            self.assertEqual(before, after)
            self.assertEqual(store.history(b["id"]), [])
            self.assertEqual(store.facts(b["id"]), [])
            self.assertEqual(store.history(a["id"])[0]["content"], "secret-for-a")

    def test_history_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            a = store.create("A")
            store.append_history(a["id"], "user", "hello")
            store.add_fact(a["id"], "fact-1")
            again = PersonaStore(d)
            self.assertEqual(again.history(a["id"])[0]["content"], "hello")
            self.assertEqual(again.facts(a["id"]), ["fact-1"])
            self.assertEqual(again.get(a["id"])["name"], "A")


class TestHardReset(unittest.TestCase):
    def test_reset_requires_confirmation_and_only_touches_one_persona(self):
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            a, b = store.create("A"), store.create("B")
            for pid, text in ((a["id"], "a-msg"), (b["id"], "b-msg")):
                store.append_history(pid, "user", text)
                store.add_fact(pid, text + "-fact")
            with self.assertRaises(ValueError):
                store.hard_reset(a["id"], confirm=False)
            self.assertEqual(len(store.history(a["id"])), 1)
            b_before = _snapshot_tree(Path(d) / b["id"])
            store.hard_reset(a["id"], confirm=True)
            self.assertEqual(store.history(a["id"]), [])
            self.assertEqual(store.facts(a["id"]), [])
            self.assertEqual(store.get(a["id"])["name"], "A")  # persona itself survives (spec 1.4 F-4)
            self.assertEqual(_snapshot_tree(Path(d) / b["id"]), b_before)


class TestChatHandler(unittest.TestCase):
    def test_chat_goes_through_injected_port_with_no_tools(self):
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            a = store.create("A", system_prompt="Be kind", model="fake-model")
            seen = {}

            def fake_model(request):
                seen.update(request)
                return "hi there"

            reply = chat_app.chat(store, fake_model, a["id"], "hello")
            self.assertEqual(reply, "hi there")
            self.assertNotIn("tools", seen)
            self.assertNotIn("tool_choice", seen)
            self.assertEqual(seen["model"], "fake-model")
            self.assertEqual(seen["messages"][0], {"role": "system", "content": "Be kind"})
            self.assertEqual([m["role"] for m in store.history(a["id"])], ["user", "assistant"])

    def test_stream_chat_joins_chunks_and_records(self):
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            a = store.create("A")
            chunks = list(chat_app.stream_chat(store, lambda req: iter(["he", "llo"]), a["id"], "hi"))
            self.assertEqual(chunks, ["he", "llo"])
            self.assertEqual(store.history(a["id"])[-1]["content"], "hello")

    def test_http_chat_route(self):
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            a = store.create("A", model="m")
            status, payload = http_layer.handle(
                "POST", "/api/chat", {}, json.dumps({"persona_id": a["id"], "message": "hey"}).encode(),
                store=store, model_call=lambda req: "yo")
            self.assertEqual(status, 200)
            self.assertEqual(payload["reply"], "yo")


class TestNetworkGate(unittest.TestCase):
    def test_non_loopback_refused_without_pin(self):
        with self.assertRaises(ValueError):
            core.check_bind("0.0.0.0", None)
        with self.assertRaises(ValueError):
            core.check_bind("192.168.1.5", "")

    def test_loopback_default_ok_and_non_loopback_with_pin_ok(self):
        core.check_bind("127.0.0.1", None)
        core.check_bind("localhost", None)
        core.check_bind("0.0.0.0", FAKE_PIN)

    def test_wrong_pin_refused_correct_pin_passes(self):
        self.assertFalse(core.check_pin("wrong", FAKE_PIN))
        self.assertTrue(core.check_pin(FAKE_PIN, FAKE_PIN))
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            bad = http_layer.handle("GET", "/api/chat/personas", {"x-home-chat-pin": "wrong"}, None,
                                    store=store, model_call=lambda r: "", pin=FAKE_PIN)
            good = http_layer.handle("GET", "/api/chat/personas", {"x-home-chat-pin": FAKE_PIN}, None,
                                     store=store, model_call=lambda r: "", pin=FAKE_PIN)
            self.assertEqual(bad[0], 403)
            self.assertEqual(good[0], 200)


class TestDefaultOff(unittest.TestCase):
    def test_chat_routes_absent_by_default_in_homeport_server(self):
        status, _, _ = hs.route("POST", "/api/chat", "127.0.0.1:11436",
                                {"Content-Type": "application/json"}, b"{}",
                                handlers={"view": lambda: {}}, assets={}, token="t",
                                loopback_host=relay_trim.loopback_host)
        self.assertEqual(status, 404)

    def test_chat_enabled_flag(self):
        self.assertFalse(core.chat_enabled(flag=False, env={}))
        self.assertTrue(core.chat_enabled(flag=True, env={}))
        self.assertTrue(core.chat_enabled(flag=False, env={"AGL_HOME_CHAT": "1"}))

    def test_http_layer_disabled_is_404(self):
        with tempfile.TemporaryDirectory() as d:
            status, _ = http_layer.handle("GET", "/api/chat/personas", {}, None,
                                          store=PersonaStore(d), model_call=lambda r: "", enabled=False)
            self.assertEqual(status, 404)


class TestServerWiring(unittest.TestCase):
    def _chat_route(self, headers, pin=None):
        with tempfile.TemporaryDirectory() as d:
            store = PersonaStore(d)
            handlers = {"view": lambda: {},
                        "chat": lambda m, p, h, b: http_layer.handle(m, p, h, b, store=store,
                                                                     model_call=lambda r: "x", pin=pin)}
            return hs.route("GET", "/api/chat/personas", "127.0.0.1:11436", headers, None,
                            handlers=handlers, assets={}, token="tok-xyz",
                            loopback_host=relay_trim.loopback_host, chat_pin=pin)

    def test_chat_route_via_homeport_server_with_token(self):
        status, _, body = self._chat_route({"X-Homeport-Token": "tok-xyz"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"personas": []})

    def test_chat_route_via_homeport_server_without_token_is_403(self):
        self.assertEqual(self._chat_route({})[0], 403)

    def test_chat_route_wrong_pin_refused_correct_pin_passes(self):
        wrong = self._chat_route({"X-Home-Chat-Pin": "wrong"}, pin=FAKE_PIN)
        right = self._chat_route({"X-Home-Chat-Pin": FAKE_PIN}, pin=FAKE_PIN)
        self.assertEqual(wrong[0], 403)
        self.assertEqual(right[0], 200)

    def test_homeport_main_refuses_non_loopback_chat_without_pin(self):
        import homeport
        from unittest import mock
        lines = []
        with mock.patch.object(homeport, "_ports", return_value=None):
            code = homeport.main(["--home-chat", "--bind", "0.0.0.0"], out=lines.append)
        self.assertEqual(code, 2)
        self.assertIn("refusing to bind", "\n".join(lines))


class TestChatUi(unittest.TestCase):
    def test_home_chat_component_and_slot_exist(self):
        from pathlib import Path as P
        web = P(__file__).resolve().parents[1] / "agl" / "ui" / "homeport_web"
        comp = (web / "components" / "home-chat.js").read_text(encoding="utf-8")
        self.assertIn("Hard reset", comp)
        self.assertIn("/api/chat", comp)
        self.assertIn('data-slot="home-chat"', (web / "index.html").read_text(encoding="utf-8"))
        self.assertIn("home-chat", (web / "shell" / "main.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
