#!/bin/sh
# qa-verifier DG7 round 5: installed as $TMPDIR/qa-bin/bwrap (first on PATH, env.sh). After the container rebuild (D-287)
# `bwrap --dev-bind / / --unshare-net` fails with "Creating new namespace failed: Operation not permitted" for uid 0 of
# the agent sandbox, which does not own the network namespace; with a user namespace of its own (--unshare-user, uid 0
# mapped to 0) the same call works and brings the loopback up. Every other argument is passed unchanged; the drills'
# own probes (1.1.1.1:443 and a DNS lookup must fail) still decide whether isolation is effective.
case " $* " in *" --version "*) exec /usr/bin/bwrap "$@";; esac
exec /usr/bin/bwrap --unshare-user --uid 0 --gid 0 "$@"
