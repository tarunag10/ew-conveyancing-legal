# v0.6.10 tag and publish runbook

**Status:** prepared; not tagged or published. The latest published release is `v0.6.4`, which predates the 0.6.5–0.6.10 source.  
**Scope:** tag the release commit that contains this runbook, let the release workflow rebuild and publish the ZIP, checksum and SBOM, then verify the result. Tagging and publishing are separate human decisions.

## Preconditions

Run from the repository root. The working tree must be clean and this file must be tracked.

```bash
git status --porcelain                         # expect: empty
git ls-files docs/RELEASE_RUNBOOK_0.6.10.md    # expect: this file
git rev-parse HEAD                             # record as RELEASE_COMMIT
```

Do not tag an earlier commit: the tag must include the release-document checker and this runbook. The repository was renamed to `ew-conveyancing-legal`; release asset names keep the historical `conveyancing-legal-skill` prefix.

## 1. Preflight

```bash
RELEASE_COMMIT="$(git rev-parse HEAD)"

PYTHONPATH=src python tools/check_release_docs.py
# expect: PASS (version 0.6.10; 83 sources, 66 rules, 100 forms, 15 stages, 39 profiles)

PYTHONPATH=src python -m conveyancing_skill.cli validate
# expect: PASS, 0.6.10, the same counts

python -m pip install -e '.[documents,ocr,structured-pdf,dev]'
REQUIRE_STRUCTURED_PDF=1 PYTHONPATH=src python -m unittest discover -s tests
# expect: Ran 497 tests ... OK (skipped=7)
# skipped tests need local Tesseract tools or HMLR_WORD_SOURCE_DIR

python tools/package_release.py \
  --ref "$RELEASE_COMMIT" --version 0.6.10 \
  --output dist/conveyancing-legal-skill-v0.6.10.zip

unzip -Z1 dist/conveyancing-legal-skill-v0.6.10.zip | grep -vc '/$'   # 523 files
unzip -Z1 dist/conveyancing-legal-skill-v0.6.10.zip | wc -l           # 622 entries
```

The tag-built archive has **523 file entries** and **99 directory entries**: **622 `unzip -Z1` entries** in total, including this runbook. `unzip -l` also counts directory entries, so use `unzip -Z1` for the count.

```bash
git fetch origin --prune --tags
git merge-base --is-ancestor origin/main HEAD || echo "STOP: origin/main has diverged"
git ls-remote --tags origin 'refs/tags/v0.6.10*'   # expect: empty
gh release view v0.6.10                            # expect: not found
```

If `origin/main` has moved, rebase onto it, rerun every preflight gate and package check, and use the new HEAD as the release commit. Do not force-push.

## 2. Push the release commit to main

```bash
git push --dry-run origin HEAD:main
git push origin HEAD:main
```

In this Cloud workspace the authenticated equivalent is `cloud_git push` with `branch="main"`. If `main` is protected, push the feature branch and merge a pull request, then tag the merged `origin/main` commit after rerunning the gates.

```bash
git fetch origin
test "$(git rev-parse FETCH_HEAD)" = "$RELEASE_COMMIT" && echo "main = release commit"
```

## 3. Create and push the annotated tag

```bash
git tag -a v0.6.10 -m "Conveyancing Legal Skill v0.6.10" "$RELEASE_COMMIT"
git cat-file -t v0.6.10                    # expect: tag
git rev-parse 'v0.6.10^{commit}'           # expect: RELEASE_COMMIT
git push origin refs/tags/v0.6.10
```

Do **not** use `git push --tags` and never force. Pushing the tag triggers `.github/workflows/release.yml`. The workflow checks the tag and all distribution manifests, runs the release-document check, validates and tests with structured PDF requirements enabled, rebuilds the ZIP from the tag, creates an SPDX SBOM, attests build provenance, and publishes the ZIP, checksum and SBOM. The build checks out `refs/tags/<tag>`, so the tag must exist first.

If terminal Git cannot push the tag, create the release server-side with `gh release create v0.6.10 --target "$RELEASE_COMMIT" ...` and let the `release: published` workflow run.

## 4. Watch the release workflow

```bash
RUN_ID="$(gh run list --workflow release.yml --event push --limit 10 \
  --json databaseId,headBranch \
  --jq '.[] | select(.headBranch=="v0.6.10") | .databaseId' | head -1)"

gh run watch "$RUN_ID" --exit-status
gh run view "$RUN_ID" --log | grep -E "Release documentation check|Verified dist/|SHA-256|attest"

SHA="$(git rev-parse 'v0.6.10^{commit}')"
gh run list --commit "$SHA" --json workflowName,status,conclusion,headBranch
```

Every workflow for the tag commit must be successful.

## 5. Verify the release and assets

```bash
gh release view v0.6.10 \
  --json tagName,isDraft,isPrerelease,url,assets \
  --jq '{tag:.tagName,draft:.isDraft,prerelease:.isPrerelease,url:.url,assets:[.assets[].name]}'
```

Expect `draft: false`, `prerelease: false`, and exactly:

```text
conveyancing-legal-skill-v0.6.10.zip
conveyancing-legal-skill-v0.6.10.zip.sha256
conveyancing-legal-skill-v0.6.10.spdx.json
```

```bash
tmp="$(mktemp -d)"
gh release download v0.6.10 --dir "$tmp"
(cd "$tmp" && sha256sum -c conveyancing-legal-skill-v0.6.10.zip.sha256)

ZIP="$tmp/conveyancing-legal-skill-v0.6.10.zip"
unzip -Z1 "$ZIP" | grep -vc '/$'   # 523 files
unzip -Z1 "$ZIP" | wc -l           # 622 entries (523 files + 99 dirs)
sha256sum "$ZIP"
gh run view "$RUN_ID" --log | grep "SHA-256"   # must match the published checksum
```

Confirm the provenance attestation for the ZIP with `gh attestation verify "$ZIP" --repo tarunag10/ew-conveyancing-legal`.

## 6. Verify archive contents

```bash
P=conveyancing-legal-skill-v0.6.10

unzip -l "$ZIP" | grep -E "tools/check_release_docs.py|workflows/release.yml|RELEASE_RUNBOOK_0.6.10.md"

unzip -p "$ZIP" "$P/plugin.json"                         | grep -F '"version": "0.6.10"'
unzip -p "$ZIP" "$P/.codex-plugin/plugin.json"           | grep -F '"version": "0.6.10"'
unzip -p "$ZIP" "$P/.claude-plugin/plugin.json"          | grep -F '"version": "0.6.10"'
unzip -p "$ZIP" "$P/.cursor-plugin/plugin.json"          | grep -F '"version": "0.6.10"'
unzip -p "$ZIP" "$P/gemini-extension.json"               | grep -F '"version": "0.6.10"'
unzip -p "$ZIP" "$P/pyproject.toml"                      | grep -F 'version = "0.6.10"'
unzip -p "$ZIP" "$P/src/conveyancing_skill/__init__.py"  | grep -F '0.6.10'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**Source version:** 0.6.10'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**100 indexed forms**'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**83 authoritative source records** and **66 indexed legal rules**'
unzip -p "$ZIP" "$P/CHANGELOG.md" | head -1
# expect: ## 0.6.10 — 9 December 2026

unzip -Z1 "$ZIP" | grep -Ei '\.env$|private-matters|client-documents|\.venv|__pycache__' \
  && echo "STOP: excluded path present" \
  || echo "no excluded paths"
```

## 7. Verify tag provenance and a clean clone

```bash
git fetch origin --tags

test "$(git rev-parse 'v0.6.10^{commit}')" = "$(git rev-parse FETCH_HEAD)" \
  && echo "tag points at main tip" \
  || echo "STOP: tag is not on main"

git ls-remote origin refs/tags/v0.6.10 'refs/tags/v0.6.10^{}'

vc="$(mktemp -d)"
git clone --depth 1 --branch v0.6.10 \
  https://github.com/tarunag10/ew-conveyancing-legal.git "$vc/repo"
cd "$vc/repo"

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[documents,ocr,structured-pdf,dev]'

PYTHONPATH=src python tools/check_release_docs.py
# expect: PASS, 0.6.10

REQUIRE_STRUCTURED_PDF=1 PYTHONPATH=src python -m unittest discover -s tests
# expect: Ran 497 tests ... OK (skipped=7)

PYTHONPATH=src python -m conveyancing_skill.cli validate
# expect: PASS, 0.6.10, 83 sources / 66 rules / 100 forms / 15 stages / 39 profiles

git status --porcelain
# expect: empty
```

## Stop conditions

- **Diverged `origin/main`:** rebase, rerun all gates, use the new commit; never force.
- **Tag already exists:** stop and inspect; do not move or delete it without an explicit decision.
- **Release workflow fails:** inspect `gh run view "$RUN_ID" --log-failed` and rerun the workflow. Do not upload a local `dist/` ZIP by hand.
- **Checksum, archive count, manifest version, SBOM, attestation, tag provenance or clean-clone test fails:** treat the release as unverified. Removing a published release or tag is destructive and requires an explicit decision.

## Notes

- The local `dist/` ZIP is a verification build. The workflow rebuilds from the tag and publishes its own ZIP, checksum and SBOM; use only those published assets.
- The archive counts above apply only while the release commit contains **522 files** other than this runbook, making **523 with it, and 99 directories**. Recount after any further commit.
- Validation and tests are software checks only. They are not legal verification, lender approval or solicitor sign-off.
