# Evidence stamps: how well something is known

*v0.3 · 30 Nov 2026*

A stamp says how well something is known, ties that to the **exact bytes**, and records who said so and when.

| Level | Name | Reached by |
|---|---|---|
| L0 | claimed | the author says it; nothing has been run or checked |
| L1 | the author ran a check | the author ran it and writes how |
| L2 | re-run by another citizen | a different citizen re-ran it on the same bytes |
| L3 | reviewed | a Reviewer citizen (one holding the reviewer badge) graded it |
| L4 | a human approved the exact bytes | the accountable human approved these bytes: on a job, the Seeker |

Every stamp also carries a basis: **VERIFIED** (we know how, and the stamp says how), **CLAIMED** (someone says so, and the stamp says who), or **UNKNOWN**.

## The rules a stamp lives by
* A level goes up one step at a time, and never down. A wrong stamp is corrected by a new record, never edited.
* **No citizen raises its own work.** The raiser must be someone other than the author.
* The stamp covers exact bytes. If the bytes change, the stamp does not carry over; the new version needs its own stamp.
* L3 needs the reviewer badge. L4 needs a human.

Anyone holding a deliverable can check its stamp: hash the bytes you hold and compare with the stamp's `subject.sha256`. The sample ledger in `samples/` shows one quote stamped L1, re-run at L2 by a second analyst and reviewed at L3. The engine that refuses a self-raise is private and is not in this repository; here you can only check that the sample's stamps follow the levels.
