#!/usr/bin/env bash
# segmentation-check.sh - compare what the firewall actually does with what I expect.
#
# Usage:  ./segmentation-check.sh expectations.csv [timeout_seconds]
# Run it ON a host in the VLAN you are testing (see the 'source' note in the CSV).
#
# CSV columns (no header line needed, lines starting with # are ignored):
#   target,port,expect,note
#   expect = allow  -> must be reachable (port open, or closed with a quick refusal)
#   expect = block  -> must time out (filtered by the firewall)
#
# TCP only. Uses bash's /dev/tcp so it works on minimal installs (no nmap or curl needed).
# Result per line: OPEN (connected), CLOSED (refused: the host answered), FILTERED (timeout: dropped),
# UNREACHABLE (no route or lookup failure: a routing/VLAN problem, always reported as a mismatch).

set -u
csv="${1:?usage: $0 expectations.csv [timeout_seconds]}"
tmo="${2:-3}"
[ -r "$csv" ] || { echo "cannot read $csv" >&2; exit 2; }

pass=0; fail=0
printf '%-18s %-6s %-7s %-10s %s\n' TARGET PORT EXPECT RESULT STATUS

while IFS=, read -r target port expect note; do
    case "$target" in ''|\#*) continue ;; esac
    err=$(timeout "$tmo" bash -c "exec 3<>/dev/tcp/$target/$port" 2>&1)
    rc=$?
    if [ "$rc" -eq 0 ]; then
        result=OPEN
    elif [ "$rc" -eq 124 ]; then
        result=FILTERED
    elif printf '%s' "$err" | grep -qi 'refused'; then
        result=CLOSED
    else
        # "No route to host", "Network is unreachable", name lookup failure...
        # This is a routing or addressing fault, not a firewall decision: never counted as a pass.
        result=UNREACHABLE
    fi

    case "$expect:$result" in
        allow:OPEN|allow:CLOSED|block:FILTERED) status=ok; pass=$((pass+1)) ;;
        *) status=MISMATCH; fail=$((fail+1)) ;;
    esac
    printf '%-18s %-6s %-7s %-10s %s  %s\n' "$target" "$port" "$expect" "$result" "$status" "${note:-}"
done < "$csv"

echo
echo "ok: $pass   mismatches: $fail"
[ "$fail" -eq 0 ]
