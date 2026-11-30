# qa-verifier DG7 round 15 (T-DG7-REV-QA-RG15): shared settings. Candidate sha256:7af76dac…, source e50825082.
E=/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/round-15
S=$E/scripts
COMMIT=e508250829395fe2694ed54ca3bad031880c34f1
CAND=sha256:7af76dacdd73394da846e120a09cdb80235c948081a9e3b7754016da2505b3c3
C="$TMPDIR/rv"
# Node: the assignment says both "Node 24.21.0 at /opt/nvm/versions/node/v24.21.0/bin" and "Node 22.23.5 only". The
# /opt/nvm path does not exist in this container. /opt/node22 (v22.23.5, default PATH) is used for every step here, as the
# assignment's last instruction says; /opt/node24 holds v24.22.3 (not 24.21.0), used only for the cross-runtime unit run (log 21).
# Browser: /opt/pw-browsers ships chromium-1243 only; the pinned @playwright/test 1.56.1 looks for chromium-1194. Nothing
# is downloaded: $TMPDIR/pwb presents the installed 1243 executables under the 1194 paths (pwb-shim.sh). Disclosed.
export PLAYWRIGHT_BROWSERS_PATH="$TMPDIR/pwb"
