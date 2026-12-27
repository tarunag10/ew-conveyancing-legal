## Summary

Describe the change and the authoritative source or issue it addresses (for
example a `[Legal source review]` issue or a bug).

## Legal and product impact

- [ ] No legal proposition, source date, form version or rule record changed
- [ ] Legal change: effective date, extent, commencement and transitional
      treatment stated below; qualified reviewer named in the linked issue
- [ ] Affected skills, workflow stages and templates listed below

## Verification

- [ ] `python -m unittest discover -s tests` (or the relevant focused tests)
- [ ] `ruff check src tools tests`
- [ ] `mypy src/conveyancing_skill tools/check_release_docs.py tools/package_release.py`
- [ ] `python tools/check_release_docs.py` (when documentation or counts change)
- [ ] `python tools/cli_evals.py` (deterministic CLI contract cases)
- [ ] `PYTHONPATH=src python -m conveyancing_skill.cli validate`

## Notes

- [ ] No client, confidential, personal or lender data added to the public repository
- [ ] No secret, token or credential committed
- [ ] Licences and proprietary form content respected; no relicensing

Describe any deferred work, known limitations or manual verification still required.
