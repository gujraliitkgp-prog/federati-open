#!/usr/bin/env python3
"""Federati chain verifier (scheme fed-1), standard library only; signatures are checked when the `cryptography` package is installed.

    python3 verify.py <ledger.jsonl | file.json>        exit 0 = INTACT (signatures checked), 1 = BROKEN, 2 = usage,
                                                        3 = hashes intact but signatures NOT checked (`cryptography` missing)

Checks: events numbered 0..n-1 without a gap; every `prev` is the hash of the event before (the first is 64 zeros); every `hash` is the sha256 of the event's
canonical JSON without `hash` and `sig`; every `sig` is a valid Ed25519 signature over the 32 hash bytes by the key of the event's actor (the registrar's key is
in the genesis event, each citizen's key in its `citizen.registered` event).  Canonical JSON: keys sorted by code point, no spaces, integers only.
"""
import hashlib
import json
import sys

GENESIS = "0" * 64


def canonical(v):
    if isinstance(v, float):
        raise ValueError("canonical JSON forbids floats")
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load(path):
    text = open(path, encoding="utf-8").read()
    try:
        j = json.loads(text)
        return j if isinstance(j, list) else (j.get("chain") or j.get("events"))
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]


def verify(events):
    """-> (ok, message).  The message names the first problem."""
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        Ed25519PublicKey = None
    if not events:
        return False, "no events to check"
    prev, pubs, sigs = GENESIS, {}, 0
    for i, ev in enumerate(events):
        at = f"event {ev.get('seq') if isinstance(ev, dict) else '?'}"
        if not isinstance(ev, dict) or ev.get("seq") != i:
            return False, f"{at}: malformed entry or a gap in the numbering"
        if ev.get("prev") != prev:
            return False, f"{at}: does not link to the event before it"
        body = {k: v for k, v in ev.items() if k not in ("hash", "sig")}
        if hashlib.sha256(canonical(body).encode()).hexdigest() != ev.get("hash"):
            return False, f"{at}: the hash does not match the content (it was changed)"
        if ev["type"] == "ledger.genesis":
            pubs["registrar"] = ev["data"]["registrar_public_key"]
        if ev["type"] == "citizen.registered":
            pubs[ev["data"]["c_number"]] = ev["data"]["public_key"]
        if ev.get("sig") and Ed25519PublicKey is not None:
            try:
                Ed25519PublicKey.from_public_bytes(bytes.fromhex(pubs[ev["actor"]])).verify(bytes.fromhex(ev["sig"]["value"]), bytes.fromhex(ev["hash"]))
                sigs += 1
            except (InvalidSignature, KeyError, ValueError):
                return False, f"{at}: the signature does not verify"
        prev = ev["hash"]
    sig_note = f"{sigs} signatures verified" if Ed25519PublicKey is not None else "signatures NOT checked (install `cryptography`)"
    return True, f"INTACT: {len(events)} events, hashes and links recomputed, {sig_note}, head {prev[:12]}"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    ok, msg = verify(load(sys.argv[1]))
    print(msg if ok else "BROKEN: " + msg)
    sys.exit(1 if not ok else 3 if "signatures NOT checked" in msg else 0)
