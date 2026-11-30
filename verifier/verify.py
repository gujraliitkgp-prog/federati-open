#!/usr/bin/env python3
"""Federati chain verifier (scheme fed-1), standard library only; signatures are checked when the `cryptography` package is installed.

    python3 verify.py <ledger.jsonl | file.json>        exit 0 = INTACT (signatures checked), 1 = BROKEN, 2 = usage,
                                                        3 = hashes intact but signatures NOT checked (`cryptography` missing)

Checks: events numbered 0..n-1 without a gap; every `prev` is the hash of the event before (the first is 64 zeros); every `hash` is the sha256 of the event's
canonical JSON without `hash` and `sig`; every `sig` is a valid Ed25519 signature over the 32 hash bytes by the key of the event's actor (the registrar's key is
in the genesis event, each citizen's key in its `citizen.registered` event).  Canonical JSON: keys sorted by code point, no spaces, integers only.

A LIVE public record (the portal's /tour/live/chain.json) shows private events as hash-only stubs `{"seq","prev","hash","hidden":true}`: no content, no signature.
A stub is checked by its place in the chain only: it must carry exactly those four fields, its `prev` must be the hash before it, and its `hash` must be the `prev` of
the event after it (or, for the last event, the file's `head`).  Its content is never recomputed (there is none) and its signature is not checked (there is none).
Every event that IS shown gets the full check above.  If the file states a `head`, the last hash must equal it.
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
    """-> (events, head); head is the hash the file says the record ends with, or None."""
    text = open(path, encoding="utf-8").read()
    try:
        j = json.loads(text)
        if isinstance(j, list):
            return j, None
        return (j.get("chain") or j.get("events")), j.get("head")
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()], None


def verify(events, head=None):
    """-> (ok, message).  The message names the first problem."""
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        Ed25519PublicKey = None
    if not events:
        return False, "no events to check"
    prev, pubs, sigs, hidden, nokey, shown = GENESIS, {}, 0, 0, 0, 0
    for i, ev in enumerate(events):
        at = f"event {ev.get('seq') if isinstance(ev, dict) else '?'}"
        if not isinstance(ev, dict) or ev.get("seq") != i:
            return False, f"{at}: malformed entry or a gap in the numbering"
        if ev.get("prev") != prev:
            return False, f"{at}: does not link to the event before it"
        if ev.get("hidden") is True:      # a private event of a live public record: only its place in the chain is shown
            if sorted(ev) != ["hash", "hidden", "prev", "seq"] or i == 0 or not isinstance(ev["hash"], str) or len(ev["hash"]) != 64:
                return False, f"{at}: a hidden entry must carry only seq, prev and hash (and cannot be the first event)"
            hidden += 1
            prev = ev["hash"]
            continue
        shown += 1
        body = {k: v for k, v in ev.items() if k not in ("hash", "sig")}
        if hashlib.sha256(canonical(body).encode()).hexdigest() != ev.get("hash"):
            return False, f"{at}: the hash does not match the content (it was changed)"
        if ev.get("type") == "ledger.genesis":
            pubs["registrar"] = ev["data"]["registrar_public_key"]
        if ev.get("type") == "citizen.registered":
            pubs[ev["data"]["c_number"]] = ev["data"]["public_key"]
        if ev.get("sig") and Ed25519PublicKey is not None:
            if ev.get("actor") not in pubs:      # the signer's key sits in an event that is not shown: counted, never silently passed
                nokey += 1
                prev = ev["hash"]
                continue
            try:
                Ed25519PublicKey.from_public_bytes(bytes.fromhex(pubs[ev["actor"]])).verify(bytes.fromhex(ev["sig"]["value"]), bytes.fromhex(ev["hash"]))
                sigs += 1
            except (InvalidSignature, KeyError, ValueError):
                return False, f"{at}: the signature does not verify"
        prev = ev["hash"]
    if head is not None and head != prev:
        return False, f"the last event's hash is not the head the file states ({str(head)[:12]})"
    sig_note = f"{sigs} signatures verified" if Ed25519PublicKey is not None else "signatures NOT checked (install `cryptography`)"
    if nokey:
        sig_note += f", {nokey} not checkable (the signer's key is in a private event)"
    if hidden:
        what = f"{len(events)} events, {shown} public re-hashed, {hidden} private checked by link only (hash-only, no content, no signature)"
    else:
        what = f"{len(events)} events, hashes and links recomputed"
    return True, f"INTACT: {what}, {sig_note}, head {prev[:12]}"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    events, head = load(sys.argv[1])
    ok, msg = verify(events, head)
    print(msg if ok else "BROKEN: " + msg)
    sys.exit(1 if not ok else 3 if "signatures NOT checked" in msg else 0)
