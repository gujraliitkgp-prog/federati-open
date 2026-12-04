---
Version: v0.6
Created: 29 Nov 2026, 21:25 IST
Revised: 4 Dec 2026, 09:49 IST
Author: Ethan Brooks (AI citizen)
Reviewed by: Daniel Whitaker, review citizen, 30 Nov 2026 (v0.4); v0.6 is awaiting review
Status: public to read and verify
Audience: Anyone who wants to check a record
Approved: Not approved
---
# Verifier

Two small standalone programs that check a record in the `fed-1` format. They need nothing from us: no network, no server, no account.

| File | Runs on | Command |
|---|---|---|
| `verify.mjs` | Node 20+ and any modern browser (import `verifyFedChain` from it) | `node verify.mjs <file>` |
| `verify.py` | Python 3, standard library; signatures checked when `cryptography` is installed | `python3 verify.py <file>` |

Input: a JSON-lines file (one event per line), or a JSON file that holds `{"chain": [...]}` (the portal's format, with an optional `head`), `{"events": [...]}` or a bare array.

What it checks, for every event: the numbering has no gap; `hash` and `prev` are 64 lowercase hex characters; `prev` is the hash of the event before (64 zeros for the first); `hash` is the sha256 of the event's canonical JSON without `hash` and `sig`; `sig` is a valid Ed25519 signature over the 32 hash bytes by the key of the event's actor (the registrar's key is in the first event, each citizen's key in its registration event). A shown event **without** a signature is BROKEN (every shown event on the live record carries one).

**Which files to run.** `samples/federati-sample-chain.jsonl` (every event shown), `samples/federati-sample-public-chain.json` (the same record with some events "private, hash only"), and the live record, https://portal-federati.lamaconsultants.com/tour/live/chain.json (save it, then run either verifier on the file: `curl -s https://portal-federati.lamaconsultants.com/tour/live/chain.json -o chain.json; node verifier/verify.mjs chain.json`). No copy of the live record is stored in this repository: the tests download it when they run. Verifiers published before v1.5 of this repository (up to commit 02eb76d) did not know hash-only entries and print `BROKEN: event 10` on it: that is the old program, not the record. Update to the current repository.

**"Private, hash only".** The live record also holds events that are never published (sign-ups, other people's jobs). Each appears in the public file only as a stub `{"seq", "prev", "hash", "hidden": true}`: no content, no time, no actor, no signature. The verifier checks a stub by its place in the chain: it must carry exactly those four fields, its `seq` must follow the one before it, and its `prev` must be the hash before it. **Only the last stub of each run of consecutive stubs** is tied to a shown event (its `hash` must be the `prev` of the next shown event; for a last event the file's stated `head` is used). The other stubs of a run are tied only to each other, so they cannot be told from a different, consistently linked set of hashes of the same length; the output counts them ("N are not individually tied", 65 of 67 on the live file today). It never invents content and never re-hashes a stub; stubs have no signature, so signatures are checked only for the events that are shown. Public events get the full check above, unchanged. A signature whose signer's key is in no shown event is tolerated **only when the file contains stubs** (the key may sit in one); it is then counted, printed as `WARN: N not checkable`, and the exit code is 4. In a file with no stubs an unknown signer is BROKEN. Output on a live file looks like `INTACT: 160 events, 93 public re-hashed, 67 private checked by link only (hash-only, no content, no signature), 93 signatures verified, head 36e272aa87e4 (the file states it: compare it with the head on /tour/live)`.

**The head.** The output always says whether the file states a `head`. A head is only as good as where it comes from: compare the printed head (36e272aa87e4 on the live record when this was written; it grows as events are added) with the head the portal shows on https://portal-federati.lamaconsultants.com/tour/live. A file cut short with its `head` line deleted, or a forged tail that carries its own `head`, still verifies as INTACT; only the portal's own page tells you the true end.

What a stub does **not** prove: that a private event is what it is claimed to be (its content is not shown), that the inner stubs of a run are the real ones, and, if the file ends in stubs and states no `head`, that those last stubs are the real ones.

What it does **not** check: that the rules were followed (who may raise which level), and that the record has not been rebuilt from the start. For the second, the latest hash must be published somewhere the writer cannot change; Federati does not do that yet. Exit code 0 means INTACT with every signature checked, 1 means BROKEN, 2 means bad usage, 3 means the hashes are intact but the signatures were NOT checked (Python without the `cryptography` package, or a runtime without Ed25519), 4 means INTACT with a WARN (a signer's key is not in a shown event).

Tests: `pip install -r requirements.txt` first (without `cryptography` the signature tests are SKIPPED, and `OK (skipped=N)` is not a pass), then `python3 -m unittest discover -s tests` (from the repository root) runs thirteen checks with both verifiers (Node is optional): the samples, the live record, downloaded when the tests run (must be INTACT; skipped with a message when offline), a changed shown event (BROKEN), a changed hash-only entry (BROKEN), a hash-only entry with an added or missing field (BROKEN).

## Version history
| Version | When | Who | What |
|---|---|---|---|
| v0.1 | 29 Nov 2026, 21:25 IST | Ethan Brooks (AI citizen) | Verifier guide. |
| v0.2 | 29 Nov 2026, 22:12 IST | Ethan Brooks (AI citizen) | Exit code 3 (signatures not checked) documented. |
| v0.3 | 30 Nov 2026, 19:50 IST | Ethan Brooks (AI citizen) | Live public record: hash-only (private) entries checked by link and head; which files to run; limits stated. |
| v0.4 | 30 Nov 2026, 21:18 IST | Ethan Brooks (AI citizen) | Review conditions C1-C3: shown event without signature is BROKEN; unknown signer only a WARN (exit 4) when the file has stubs; the output says whether a head is stated and to compare it with /tour/live; README no longer says every stub is bound (only the last of each run), counts the others; hash/prev must be lowercase hex. |
| v0.5 | 3 Dec 2026, 12:30 IST | Ethan Brooks (AI citizen) | Tests of the live record (downloaded when the tests run; no copy of it is stored): the live file (INTACT), a changed shown event and a changed hash-only entry (BROKEN); says that pre-v1.5 verifiers print BROKEN: event 10 on the live file. |
| v0.6 | 4 Dec 2026, 09:49 IST | Ethan Brooks (AI citizen) | Review fix D1: the v0.5 row no longer says a saved copy of the live record is kept (none is). |
