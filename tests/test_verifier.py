"""Tamper checks for the two verifiers on the sample records.  Run: python3 -m unittest discover -s tests   (Node 20+ optional; the JS checks are skipped without it)."""
import copy
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "verifier"))
import verify  # noqa: E402

def _read(name):
    with open(os.path.join(ROOT, "samples", name), encoding="utf-8") as fh:
        return fh.read()


PUB = json.loads(_read("federati-sample-public-chain.json"))
FULL = [json.loads(x) for x in _read("federati-sample-chain.jsonl").splitlines() if x.strip()]
try:
    import cryptography  # noqa: F401
    HAVE_CRYPTO = True
except ImportError:
    HAVE_CRYPTO = False


def rehash(ev):
    ev["hash"] = hashlib.sha256(verify.canonical({k: v for k, v in ev.items() if k not in ("hash", "sig")}).encode()).hexdigest()


def run_py(events, head=None):
    ok, msg = verify.verify(events, head)
    return ok, msg


def run_js(events, head=None):
    if not shutil.which("node"):
        return None
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "f.json")
        with open(p, "w") as fh:
            json.dump({"chain": events, "head": head} if head else events, fh)
        r = subprocess.run(["node", os.path.join(ROOT, "verifier", "verify.mjs"), p], capture_output=True, text=True)
        return r.returncode, r.stdout


@unittest.skipUnless(HAVE_CRYPTO, "needs the cryptography package")
class Tamper(unittest.TestCase):
    def both(self, events, head=None, ok=False, word=""):
        pok, pmsg = run_py(events, head)
        self.assertEqual(pok, ok, pmsg)
        self.assertIn(word, pmsg)
        js = run_js(events, head)
        if js is not None:
            self.assertEqual(js[0] == 0 or js[0] == 4, ok, js)
            self.assertIn(word, js[1])

    def test_samples_are_intact_and_state_the_head(self):
        self.both(FULL, ok=True, word="the file states no head")
        self.both(PUB["chain"], PUB["head"], ok=True, word="compare it with the head on /tour/live")

    def test_shown_event_without_signature_is_broken(self):
        ev = copy.deepcopy(FULL)
        del ev[3]["sig"]
        self.both(ev, word="no signature")

    def test_unknown_signer_is_broken_when_nothing_is_hidden(self):
        ev = copy.deepcopy(FULL)
        last = copy.deepcopy(ev[-1])
        last.update(seq=len(ev), prev=ev[-1]["hash"], actor="C-999")
        rehash(last)
        self.both(ev + [last], word="not registered")

    def test_unknown_signer_with_stubs_is_a_warning_and_exit_4(self):
        ev = copy.deepcopy(PUB["chain"])
        last = copy.deepcopy([e for e in ev if not e.get("hidden")][-1])
        last.update(seq=len(ev), prev=ev[-1]["hash"], actor="C-999")
        rehash(last)
        ev.append(last)
        pok, msg = run_py(ev, last["hash"])
        self.assertTrue(pok)
        self.assertIn("WARN: 1 not checkable", msg)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "verifier", "verify.py"), self._write(ev, last["hash"])], capture_output=True, text=True)
        self.assertEqual(r.returncode, 4, r.stdout)

    def test_stub_hash_changed_or_not_hex_is_broken(self):
        ev = copy.deepcopy(PUB["chain"])
        i = next(k for k, e in enumerate(ev) if e.get("hidden"))
        ev[i]["hash"] = "ab" * 32
        self.both(ev, PUB["head"], word="does not link")
        ev = copy.deepcopy(PUB["chain"])
        ev[i]["hash"] = "z" * 64
        pok, msg = run_py(ev, PUB["head"])
        self.assertFalse(pok)
        self.assertIn("malformed", msg)

    def test_truncated_with_head_kept_is_broken(self):
        self.both(copy.deepcopy(PUB["chain"])[:-2], PUB["head"], word="not the head the file states")

    def test_output_counts_stubs_not_individually_tied(self):
        _, msg = run_py(PUB["chain"], PUB["head"])
        self.assertIn("are not individually tied", msg)

    def _write(self, events, head):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "f.json")
        with open(p, "w") as fh:
            json.dump({"chain": events, "head": head}, fh)
        return p


LIVE_URL = os.environ.get("FEDERATI_LIVE_URL", "https://portal-federati.lamaconsultants.com/tour/live/chain.json")


def _cli(events_or_path, head=None):
    """Run BOTH command-line verifiers on a file; returns [(name, exit code, stdout)]."""
    d = None
    path = events_or_path
    if not isinstance(events_or_path, str):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "f.json")
        with open(path, "w") as fh:
            json.dump({"chain": events_or_path, "head": head}, fh)
    out = []
    cmds = [("verify.py", [sys.executable, os.path.join(ROOT, "verifier", "verify.py"), path])]
    if shutil.which("node"):
        cmds.append(("verify.mjs", ["node", os.path.join(ROOT, "verifier", "verify.mjs"), path]))
    for name, cmd in cmds:
        r = subprocess.run(cmd, capture_output=True, text=True)
        out.append((name, r.returncode, r.stdout))
    if d:
        shutil.rmtree(d, True)
    return out


def _download_live():
    """The live public record, fetched at run time (nothing of it is stored in this repository). Returns (text, None) or (None, why)."""
    import urllib.request
    try:
        req = urllib.request.Request(LIVE_URL, headers={"User-Agent": "federati-verifier-tests"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8"), None
    except Exception as exc:  # offline, blocked, timeout
        return None, "%s: %s" % (type(exc).__name__, exc)


@unittest.skipUnless(HAVE_CRYPTO, "needs the cryptography package (pip install -r requirements.txt); without it these tests are SKIPPED, not passed")
class LiveRecord(unittest.TestCase):
    """The live record, https://portal-federati.lamaconsultants.com/tour/live/chain.json, downloaded when the tests run (skipped with a message when offline).
    It grows, so the checks are about its shape, not fixed counts."""

    @classmethod
    def setUpClass(cls):
        text, why = _download_live()
        if text is None:
            raise unittest.SkipTest("live record not reachable (%s): these tests need the network" % why)
        cls.dir = tempfile.mkdtemp()
        cls.path = os.path.join(cls.dir, "chain.json")
        with open(cls.path, "w", encoding="utf-8") as fh:
            fh.write(text)
        cls.live = json.loads(text)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(getattr(cls, "dir", ""), True)

    def test_live_record_is_intact_with_both_command_line_verifiers(self):
        for name, code, out in _cli(self.path):
            self.assertEqual(code, 0, (name, out))
            m = re.match(r"INTACT: (\d+) events, (\d+) public re-hashed, (\d+) private checked by link only", out)
            self.assertTrue(m, (name, out))
            total, public, stubs = map(int, m.groups())
            self.assertEqual(total, public + stubs, (name, out))
            self.assertIn("%d signatures verified" % public, out, name)
            self.assertIn("the file states it", out, name)

    def test_live_record_has_the_shape_we_claim(self):
        ch = self.live["chain"]
        stubs = [e for e in ch if e.get("hidden")]
        self.assertTrue(len(ch) >= 160 and len(stubs) >= 67, (len(ch), len(stubs)))
        self.assertTrue(all(set(e) == {"seq", "prev", "hash", "hidden"} for e in stubs))

    def test_tampered_public_event_is_broken(self):
        ev = copy.deepcopy(self.live["chain"])
        i = next(k for k, e in enumerate(ev) if not e.get("hidden") and k > 10)
        victim = ev[i]
        key = next(k for k in victim if k not in ("hash", "prev", "seq", "sig"))
        victim[key] = "tampered" if victim[key] != "tampered" else "tampered2"
        for name, code, out in _cli(ev, self.live["head"]):
            self.assertEqual(code, 1, (name, out))
            self.assertTrue(out.startswith("BROKEN"), (name, out))

    def test_tampered_hidden_hash_is_broken(self):
        ev = copy.deepcopy(self.live["chain"])
        i = next(k for k, e in enumerate(ev) if e.get("hidden") and k > 0)
        ev[i]["hash"] = "ab" * 32
        for name, code, out in _cli(ev, self.live["head"]):
            self.assertEqual(code, 1, (name, out))
            self.assertTrue(out.startswith("BROKEN"), (name, out))

    def test_hidden_placeholder_with_extra_or_missing_field_is_broken(self):
        ev = copy.deepcopy(self.live["chain"])
        i = next(k for k, e in enumerate(ev) if e.get("hidden"))
        ev[i]["actor"] = "C-001"
        for name, code, out in _cli(ev, self.live["head"]):
            self.assertEqual(code, 1, (name, out))
        ev = copy.deepcopy(self.live["chain"])
        del ev[i]["prev"]
        for name, code, out in _cli(ev, self.live["head"]):
            self.assertEqual(code, 1, (name, out))

    def test_event_10_regression_is_a_stub_and_is_not_rehashed(self):
        """Event 10 of the live record is a private entry shown as hash only; verifiers before v1.5 re-hashed it and printed BROKEN: event 10."""
        self.assertTrue(self.live["chain"][10].get("hidden"))


if __name__ == "__main__":
    unittest.main()
