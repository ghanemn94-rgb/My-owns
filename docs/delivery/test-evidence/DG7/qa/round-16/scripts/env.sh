# qa-verifier DG7 round 16 (T-DG7-REV-QA-RG16): shared settings. Candidate sha256:eac196a1…, source ea6fe3899.
E=/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/round-16
S=$E/scripts
COMMIT=ea6fe389926320adae778cad6fc9afc20144d7b9
CAND=sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b
C="$TMPDIR/rv"
# Node: the assignment says both "Node 24.21.0 at /opt/nvm/versions/node/v24.21.0/bin" and "Node 22.23.5 only". The
# /opt/nvm path does not exist in this container; the only Node is /opt/node22 (v22.23.5), used here (engines >=22.18 <25).
# Browser: /opt/pw-browsers ships chromium-1243 only; the pinned @playwright/test 1.56.1 looks for chromium-1194. Nothing
# is downloaded: $TMPDIR/pwb presents the installed 1243 executables under the 1194 paths (pwb-shim.sh). Disclosed.
export PLAYWRIGHT_BROWSERS_PATH="$TMPDIR/pwb"
