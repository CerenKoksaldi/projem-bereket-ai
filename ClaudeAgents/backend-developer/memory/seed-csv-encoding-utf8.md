---
name: seed-csv-encoding-utf8
description: BereketAI export CSVs are UTF-8 (some with BOM), not cp1254 — open with utf-8-sig.
type: source-quirk
created: 2026-05-13
---

The spec and the original BereketAI code reference `cp1254` (Windows-1254 /
ISO-8859-9) as the CSV encoding. However the actual files copied to
`backend/seeds/seed_data/` are UTF-8: they contain multi-byte Turkish sequences
(`0xC3 0xA7` = ç, `0xC4 0x9F` = ğ, etc.) and `competitor_products.csv` has a
UTF-8 BOM (`EF BB BF`). Opening them as `cp1254` causes a `UnicodeDecodeError`
on byte `0x9E` (valid as a UTF-8 continuation byte but undefined in cp1254).

**Fix:** open with `encoding="utf-8-sig"` which handles both BOM-prefixed and
plain UTF-8 files transparently.

**Why:** the original Streamlit app may have re-exported or displayed via
Streamlit's own encoding layer. The files as they exist in
`C:\Users\ceren\BereketAI\exports\` are UTF-8 on this machine.

**How to apply:** if new CSVs are added to `seed_data/`, default to `utf-8-sig`.
Only switch to `cp1254` if a specific file provably cannot be decoded as UTF-8.

First applied in: `backend/seeds/seeder.py` `read_csv()` (Phase 2).
