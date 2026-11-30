# qa-verifier DG7 round 14 (T-DG7-REV-QA-RG14): shared settings. Candidate sha256:663e5084…, source c2c2b35bd.
E=/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/round-14
S=$E/scripts
COMMIT=c2c2b35bdcf767db1384df88804b543356cc0ab4
CAND=sha256:663e50842a0abac742c9bd02d65b5ed8b074bfcb8673a8a2d2ddc0f9114e378f
C="$TMPDIR/rv"
# Node: the assignment says both "Node 24.21.0 at /opt/nvm/versions/node/v24.21.0/bin" and "Node 22.23.5 only". The
# /opt/nvm path does not exist in this container; the only Node is /opt/node22 (v22.23.5), used here (engines >=22.18 <25).
# Browser: /opt/pw-browsers ships chromium-1243 only; the pinned @playwright/test 1.56.1 looks for chromium-1194. Nothing
# is downloaded: $TMPDIR/pwb presents the installed 1243 executables under the 1194 paths (pwb-shim.sh). Disclosed.
export PLAYWRIGHT_BROWSERS_PATH="$TMPDIR/pwb"
