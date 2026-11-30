"""Tamper checks for the two verifiers on the sample records.  Run: python3 -m unittest discover -s tests   (Node 20+ optional; the JS checks are skipped without it)."""
import copy
import hashlib
import json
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


if __name__ == "__main__":
    unittest.main()
