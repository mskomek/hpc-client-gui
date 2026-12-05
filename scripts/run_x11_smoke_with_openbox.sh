#!/usr/bin/env bash
set -euo pipefail

log_root="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
wm_log="$log_root/hpc-gui-openbox-$$.log"
openbox --sm-disable >"$wm_log" 2>&1 &
wm_pid=$!

cleanup() {
    kill "$wm_pid" 2>/dev/null || true
    wait "$wm_pid" 2>/dev/null || true
}
trap cleanup EXIT

ready=0
for _ in $(seq 1 50); do
    if ! kill -0 "$wm_pid" 2>/dev/null; then
        cat "$wm_log"
        exit 1
    fi
    if xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep -q 'window id'; then
        ready=1
        break
    fi
    sleep 0.1
done

if [[ "$ready" -ne 1 ]]; then
    cat "$wm_log"
    echo "Openbox did not become the active window manager" >&2
    exit 1
fi

"$@"
