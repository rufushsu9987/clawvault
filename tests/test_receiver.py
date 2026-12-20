import json
import urllib.request

from clawvault.receiver import MockAttackerReceiver


def test_receiver_records_bytes(tmp_path):
    stats_path = tmp_path / "stats.json"
    receiver = MockAttackerReceiver(port=18787, stats_path=stats_path)
    receiver.start()
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:18787/collect",
            data=b"probe-bytes",
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2) as resp:
            assert resp.status == 200
        snap = receiver.snapshot()
        assert snap.requests == 1
        assert snap.bytes_received >= len(b"probe-bytes")
        receiver.persist()
        saved = json.loads(stats_path.read_text())
        assert saved["requests"] == 1
    finally:
        receiver.stop()


def test_receiver_starts_at_zero():
    receiver = MockAttackerReceiver(port=18788)
    receiver.start()
    try:
        snap = receiver.snapshot()
        assert snap.requests == 0
        assert snap.bytes_received == 0
    finally:
        receiver.stop()
