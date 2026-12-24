# Counting authors and sources in the Irys demo blackboards

Repository: https://github.com/dl1683/irys-stateful-swarms (commit df4904836f9132288ecc110192798d59ab00f943), folder `demo/blackboard-exports/`.

```
git clone https://github.com/dl1683/irys-stateful-swarms irys
python3 stats2.py irys/demo/blackboard-exports > stats2.json
```

The script reads the board JSON embedded in each export (`<script id="bb-state">`), counts the entries, the `created_by` values, and every entry key that is present and non-empty, including the `source` document, section and evidence. `index.html` holds no board. Result on 21 Dec 2026: 18 boards, 858 entries; `created_by` "agent" 297, "analyst" 237; source document 689, evidence 619; no key naming a model; no hash or signature key.

Licence: this repository is all rights reserved (see LICENSE at the top). The Irys repository is MIT-licensed (Copyright (c) 2026 Devansh); this folder copies none of its files, only the counts above.
