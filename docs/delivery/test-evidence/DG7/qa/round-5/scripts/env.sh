# qa-verifier DG7 round 5 (T-DG7-REV-QA-RG5): shared settings. Candidate sha256:21b50574…, source 453af0ead.
E=/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/round-5
S=$E/scripts
COMMIT=453af0ead2314312445b7ffb570a9256364f1462
CAND=sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4
C="$TMPDIR/rv"
# The assignment names Node 24.21.0 at /opt/nvm/versions/node/v24.21.0/bin; that path does not exist in this container
# (rebuilt, D-287). The only Node 24 present is /opt/node24 (v24.22.3), used here and disclosed.
export PATH=/opt/node24/bin:$PATH PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers
# The rebuilt container (D-287) ships chromium-1243 (Chrome 158) under /opt/pw-browsers, not the chromium-1194 that the
# candidate's pinned @playwright/test 1.56.1 expects (playwright.config.ts, ADR-0012); every e2e run against
# /opt/pw-browsers failed with "Executable doesn't exist" (kept in ../e2e-pinned-chromium-missing/). Nothing is
# downloaded: from 10:10Z every step uses $TMPDIR/pwb, symbolic links that present the installed 1243 executables
# under the 1194 paths (pwb-shim.sh). Disclosed in the record: the e2e ran on Chrome 158, not the pinned revision.
export PLAYWRIGHT_BROWSERS_PATH="$TMPDIR/pwb"
# From about 10:40Z: bwrap-wrapper.sh as $TMPDIR/qa-bin/bwrap first on PATH (bwrap cannot create a network namespace
# without its own user namespace in the rebuilt container; see that file). Disclosed in the record.
[ -x "$TMPDIR/qa-bin/bwrap" ] && export PATH="$TMPDIR/qa-bin:$PATH"
