"""Homeport wiring: one Ollama read and one GPU read per snapshot, run side by side, GPU reading cached.

Every read is a stub, so nothing here opens a socket or starts a process.
"""
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agl.app import homeport  # noqa: E402
from agl.platform import homeport_wiring as hw  # noqa: E402


class FakeClock:
    def __init__(self, now=100.0):
        self.now = now

    def __call__(self):
        return self.now


class FakeStore:
    def load(self):
        return {}

    def save(self, data):
        return None


def ps_stub(payload, barrier=None, urls=None):
    def get_json(url, *, timeout=None, **kwargs):
        if urls is not None:
            urls.append(url)
        if barrier is not None:
            barrier.wait()
        return payload
    return get_json


def gpu_stub(barrier=None, calls=None):
    def read():
        if calls is not None:
            calls.append(1)
        if barrier is not None:
            barrier.wait()
        return {"util_pct": 5, "vram_used_mb": 1, "vram_total_mb": 8, "temp_c": 40, "power_w": 20}
    return read


MODEL_ROWS = {"models": [{"name": "m:1b", "size": 100, "size_vram": 100, "context_length": 8192,
                          "expires_at": "later"}]}


class Parallel(unittest.TestCase):
    def test_snapshot_does_not_wait_for_the_reads_one_after_another(self):
        barrier = threading.Barrier(2, timeout=2)
        ports = hw.wire(base="http://localhost:11434", get_json=ps_stub(MODEL_ROWS, barrier=barrier),
                        read_gpu=gpu_stub(barrier=barrier), store=FakeStore(), clock=FakeClock())
        ports.begin()
        snap = homeport.snapshot(ports)
        self.assertTrue(snap["service_up"])
        self.assertEqual(snap["model"]["name"], "m:1b")


class OneReadEach(unittest.TestCase):
    def test_one_ollama_fetch_and_one_gpu_read_per_snapshot(self):
        urls, gpu_calls = [], []
        ports = hw.wire(base="http://127.0.0.1:11434", get_json=ps_stub(MODEL_ROWS, urls=urls),
                        read_gpu=gpu_stub(calls=gpu_calls), store=FakeStore(), clock=FakeClock())
        ports.begin()
        homeport.snapshot(ports)
        self.assertEqual(urls, ["http://127.0.0.1:11434/api/ps"])
        self.assertEqual(len(gpu_calls), 1)

    def test_gpu_reading_is_reused_inside_the_ttl_and_renewed_after_it(self):
        gpu_calls = []
        clock = FakeClock(100.0)
        ports = hw.wire(base="http://127.0.0.1:11434", get_json=ps_stub(MODEL_ROWS), read_gpu=gpu_stub(calls=gpu_calls),
                        store=FakeStore(), clock=clock, gpu_ttl=5.0)
        ports.begin()
        ports.gpu.read_gpu()
        clock.now = 102.0
        ports.begin()
        ports.gpu.read_gpu()
        self.assertEqual(len(gpu_calls), 1)
        clock.now = 106.0
        ports.begin()
        ports.gpu.read_gpu()
        self.assertEqual(len(gpu_calls), 2)


class Loopback(unittest.TestCase):
    def test_localhost_becomes_127_0_0_1_and_keeps_the_port(self):
        self.assertEqual(hw.loopback_base("http://localhost:11434"), "http://127.0.0.1:11434")

    def test_an_address_already_on_127_0_0_1_is_unchanged(self):
        self.assertEqual(hw.loopback_base("http://127.0.0.1:11434"), "http://127.0.0.1:11434")

    def test_a_base_with_a_bad_port_comes_back_unchanged_instead_of_raising(self):
        # OLLAMA_API_BASE=http://localhost:abc must not crash `stop`; the Ollama read reports the bad base instead.
        self.assertEqual(hw.loopback_base("http://localhost:abc"), "http://localhost:abc")

    def test_a_failed_fetch_gives_service_down_and_no_rows(self):
        def refused(url, *, timeout=None, **kwargs):
            raise OSError("refused")
        ports = hw.wire(base="http://127.0.0.1:11434", get_json=refused, read_gpu=gpu_stub(),
                        store=FakeStore(), clock=FakeClock())
        ports.begin()
        self.assertFalse(ports.ollama.check_service())
        self.assertEqual(ports.ollama.loaded_models(), [])


if __name__ == "__main__":
    unittest.main()
