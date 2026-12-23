# Form discovery, precedent routing and Word review

From a source checkout, prefix the following commands with `PYTHONPATH=src`. Use a private terminal for matters. The CLI prints JSON to standard output. Run only the fictional examples below in the checkout.

```sh
python3.12 -m conveyancing_skill.form_delivery catalogue
python3.12 -m conveyancing_skill.form_delivery lookup CPSE7 --jurisdiction England
python3.12 -m conveyancing_skill.form_delivery lookup AP1 --edition '11/26' --operative-date 2026-12-23
python3.12 -m conveyancing_skill.form_delivery register
python3.12 -m conveyancing_skill.form_delivery worksheet LN01 examples/precedents/LN01.json
```

## Edition control

The catalogue preserves each historical record from the 100-code baseline and adds eight distinct publisher records. CPSE1 and CPSE.1 resolve to the same specialist entry. Unknown codes fail. Missing publisher pages stay unresolved. Links, editions and nine original Word fingerprints come from the repository snapshot, without a live availability check. Use the exact edition shown in the index when comparing it. The optional --original argument checks local bytes against the recorded Word hash. It never executes or converts the supplied file.

Discovery remains read-only. Check the actual publisher, jurisdiction, role, transaction, effective dates, transition, permitted use and professional decision before use. The date comparison uses an inclusive start and exclusive end. No date is inferred from the listing date. Links and known mappings grant no redistribution or storage permission. Preserve a previous snapshot through Git history when reviewing a changed edition.

## Production register

The [production list](implementation/precedents.md) is the sole source of the 450 IDs. The register inventories bundled specialist and template assets and workbench draft names. Eighteen IDs have structured review worksheets across the five demonstration bundles. Purchase includes both BUY010 for historic charges and BUY012 for missing deeds, following the register where the drafting summary uses a different label. The [G2 library](PRECEDENT_WORKSPACE.md) adds private working text or intake for every ID. Independent instrument drafting and legal review remain separate. A candidate master is an editorial starting point only.

For each example use its code twice as in the LN01 command above. RP01 compares operative land references, RP02 compares charge references, CL20 compares the deposit holding basis and premises, EN07 and WA08 assess notice jurisdiction separately, and LN01 checks two or more titles against the offer and security before comparing integer pence. Values are reviewed comparison keys supplied by a person. A matching ID cannot establish the underlying legal facts. Do not supply a wrapper reference as the operative extent or a payment acknowledgement as discharge. Each observation requires a positive revision, document ID and locator. Unknown fields fail. Missing or conflicting evidence blocks the worksheet. No worksheet issues a deed, approves a notice or authorises payment.

## Word publication

Existing AP1 and common HMLR Word commands retain original hash validation, rendered page checks and owner-only paired publication. The common CLI rejects attempted unsupported or protected values and unresolved Word options before publishing. The JSON log now includes the render manifest with source, converted blank, output and report digests, page count, changed package part digests and populated field evidence links. Protected media, header or footer changes stop publication. Check an existing private pair in Python with `form_outputs.verify_render(report, document_bytes)`. Retain the returned digest separately under the firm's controls. A digest detects changes against a trusted copy. It provides no authentication against someone able to replace both files and recompute the digest.

Run test_form_delivery.py, test_form_outputs.py, test_ap1.py and test_hmlr_forms.py using unittest discovery. Full visual review requires authorised private originals in HMLR_WORD_SOURCE_DIR, the documents dependencies and LibreOffice. A missing original or skipped private render test cannot establish edition support. No proprietary forms are bundled.
