// Federati chain verifier (browser + Node >= 20). No dependencies, no network, nothing to trust but the bytes you give it.
// Scheme "fed-1":
//   hash = sha256( canonical JSON of the event without `hash` and `sig` ) ; prev = the hash of the event before ; sig = Ed25519 over the 32 hash bytes,
//   made with the key of the event's actor (the registrar's key is in the genesis event, each citizen's key in its citizen.registered event).
// Canonical JSON: keys sorted by code point, no spaces, integers only (see docs/LEDGER.md).
const subtle = globalThis.crypto && globalThis.crypto.subtle;
const enc = new TextEncoder();
const hex = (buf) => Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join("");
const unhex = (s) => Uint8Array.from(s.match(/../g) || [], (x) => parseInt(x, 16));
const SHA = /^[0-9a-f]{64}$/;
const GENESIS_PREV = "0".repeat(64);
const cmp = (a, b) => { const x = Array.from(a), y = Array.from(b); for (let i = 0; i < Math.min(x.length, y.length); i++) { const d = x[i].codePointAt(0) - y[i].codePointAt(0); if (d) return d; } return x.length - y.length; };
export function canonical(v) {
  if (v === null) return "null";
  if (typeof v === "number") { if (!Number.isInteger(v)) throw new Error("canonical JSON forbids floats"); return String(v); }
  if (typeof v === "object") return Array.isArray(v) ? "[" + v.map(canonical).join(",") + "]" : "{" + Object.keys(v).sort(cmp).map((k) => JSON.stringify(k) + ":" + canonical(v[k])).join(",") + "}";
  return JSON.stringify(v);
}
export const sha256Hex = async (text) => hex(await subtle.digest("SHA-256", enc.encode(text)));

/** Verify a fed-1 chain.  A LIVE public record shows private events as hash-only STUBS {seq, prev, hash, hidden: true}: no content and no signature.  A stub is
 *  checked by its place in the chain only: it must carry exactly those four fields, its `prev` must be the hash before it, and its `hash` must be the `prev` of the
 *  event after it (for the last event: the `head` the file states, passed as the second argument).  Its content is never recomputed (there is none) and no signature
 *  is checked for it (there is none).  Every event that IS shown gets the full check.
 *  @returns {{ok:boolean, hashes:number, hidden:number, inner:number, unverifiable:number, signatures:number, signaturesChecked:boolean, from:number, to:number, problems:string[]}} */
export async function verifyFedChain(events, head) {
  const out = { ok: false, hashes: 0, hidden: 0, inner: 0, unverifiable: 0, signatures: 0, signaturesChecked: true, from: 0, to: 0, problems: [] };
  if (!Array.isArray(events) || events.length === 0) { out.problems.push("no events to check"); return out; }
  out.from = events[0].seq; out.to = events[events.length - 1].seq;
  let prev = GENESIS_PREV; const pubs = {};
  for (const [i, ev] of events.entries()) {
    const at = `event ${ev && ev.seq}`;
    if (!ev || ev.seq !== i || !SHA.test(ev.hash || "") || !SHA.test(ev.prev || "")) { out.problems.push(`${at}: malformed entry or a gap in the numbering`); break; }
    if (ev.prev !== prev) { out.problems.push(`${at}: does not link to the event before it`); break; }
    if (ev.hidden === true) {                                   // a private event: only its place in the chain is shown
      if (Object.keys(ev).sort().join() !== "hash,hidden,prev,seq" || i === 0) { out.problems.push(`${at}: a hidden entry must carry only seq, prev and hash (and cannot be the first event)`); break; }
      out.hidden++; if (i > 0 && events[i - 1].hidden === true) out.inner++;      // the stub before this one is not last in its run: its hash is tied only to this stub's prev
      prev = ev.hash; continue;
    }
    const body = Object.assign({}, ev); delete body.hash; delete body.sig;
    let h; try { h = await sha256Hex(canonical(body)); } catch (e) { out.problems.push(`${at}: ${e.message}`); break; }
    if (h !== ev.hash) { out.problems.push(`${at}: the hash does not match the content (it was changed)`); break; }
    out.hashes++;
    if (ev.type === "ledger.genesis") pubs.registrar = ev.data.registrar_public_key;
    if (ev.type === "citizen.registered") pubs[ev.data.c_number] = ev.data.public_key;
    if (!ev.sig || !ev.sig.value) { out.problems.push(`${at}: a shown event has no signature`); break; }
    {
      if (!out.signaturesChecked) { prev = ev.hash; continue; }
      if (!pubs[ev.actor]) {
        if (!events.some((x) => x && x.hidden === true)) { out.problems.push(`${at}: the signer ${ev.actor} is not registered in this record`); break; }
        out.unverifiable++; prev = ev.hash; continue;                 // the signer's key may sit in an event that is not shown: counted, flagged WARN (exit 4), never silently passed
      }
      try {
        const key = await subtle.importKey("raw", unhex(pubs[ev.actor] || ""), { name: "Ed25519" }, false, ["verify"]);
        if (!(await subtle.verify({ name: "Ed25519" }, key, unhex(ev.sig.value), unhex(ev.hash)))) { out.problems.push(`${at}: the signature does not verify`); break; }
        out.signatures++;
      } catch (e) { out.signaturesChecked = false; }       // this browser has no Ed25519: hashes were still checked
    }
    prev = ev.hash;
  }
  if (out.problems.length === 0 && head != null && head !== prev) out.problems.push(`the last event's hash is not the head the file states (${String(head).slice(0, 12)})`);
  out.ok = out.problems.length === 0;
  return out;
}

/** A copy of the events with one letter of one text changed (for the "change one word" demo). */
export function tampered(events) {
  const copy = JSON.parse(JSON.stringify(events));
  let best = null;
  copy.forEach((e, i) => { if (i === 0) return; for (const [k, v] of Object.entries(e.data || {})) if (typeof v === "string" && /[a-z]{4,}/.test(v) && (!best || v.length > best.v.length)) best = { i, k, v }; });
  if (!best) return { events: copy, seq: null };
  const m = /[a-z]{4,}/.exec(best.v), at = m.index;
  copy[best.i].data[best.k] = best.v.slice(0, at) + (best.v[at] === "x" ? "y" : "x") + best.v.slice(at + 1);
  return { events: copy, seq: copy[best.i].seq };
}

// ---- command line:  node verify.mjs <ledger.jsonl | run.json | chain.json>
// Accepts a JSON-lines file (one event per line), or a JSON file holding {"chain":[...]} or {"events":[...]} or a bare array.
if (typeof process !== "undefined" && process.argv && process.argv[1] && import.meta.url === new URL("file://" + process.argv[1]).href) {
  const { readFileSync } = await import("node:fs");
  const file = process.argv[2];
  if (!file) { console.error("usage: node verify.mjs <file>"); process.exit(2); }
  const text = readFileSync(file, "utf8");
  let events, head = null;
  try { const j = JSON.parse(text); events = Array.isArray(j) ? j : (j.chain || j.events); if (!Array.isArray(j)) head = j.head || null; }
  catch { events = text.split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l)); }
  const r = await verifyFedChain(events, head);
  if (r.ok) {
    const what = r.hidden ? `${events.length} events, ${r.hashes} public re-hashed, ${r.hidden} private checked by link only (hash-only, no content, no signature; only the last of each run of private entries is tied to a shown event, so ${r.inner} are not individually tied)` : `${r.hashes} events, hashes and links recomputed`;
    console.log(`INTACT: ${what}, ` + (r.signaturesChecked ? `${r.signatures} signatures verified` : "signatures NOT checked (no Ed25519 in this runtime)") + (r.unverifiable ? `, WARN: ${r.unverifiable} not checkable (the signer's key is in a private event)` : "") + `, head ${events[events.length - 1].hash.slice(0, 12)} (` + (head != null ? "the file states it: compare it with the head on /tour/live" : "the file states no head: only the portal's own page can tell you the true end") + ")");
    process.exit(!r.signaturesChecked ? 3 : r.unverifiable ? 4 : 0);
  }
  console.log("BROKEN: " + r.problems[0]); process.exit(1);
}
