# qa-verifier DG7 round 12 (T-DG7-REV-QA-RG12): shared settings. Candidate sha256:21b50574…, source 453af0ead.
E=/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/round-12
S=$E/scripts
COMMIT=453af0ead2314312445b7ffb570a9256364f1462
CAND=sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4
C="$TMPDIR/rv"
# Node: the assignment says both "Node 24.21.0 at /opt/nvm/versions/node/v24.21.0/bin" and "Node 22.23.5 only". The
# /opt/nvm path does not exist in this container; the only Node is /opt/node22 (v22.23.5), used here (engines >=22.18 <25).
# Browser: /opt/pw-browsers ships chromium-1243 only; the pinned @playwright/test 1.56.1 looks for chromium-1194. Nothing
# is downloaded: $TMPDIR/pwb presents the installed 1243 executables under the 1194 paths (pwb-shim.sh). Disclosed.
export PLAYWRIGHT_BROWSERS_PATH="$TMPDIR/pwb"
