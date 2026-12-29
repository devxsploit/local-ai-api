#!/bin/bash
# Run only on a test deployment. This intentionally interrupts the API.
set -eu
unit=local-ai-api.service
url=http://127.0.0.1:8000/history
record=$(curl -fsS -H 'Content-Type: application/json' -d '{"question":"Recovery test","answer":"Persisted"}' "$url")
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])' <<< "$record")
pid() { systemctl show "$unit" -p MainPID --value; }
old=$(pid)
test "$old" -gt 0
sudo systemctl kill --kill-whom=main --signal=SIGKILL "$unit"
for i in {1..90}; do
    sleep 1
    new=$(pid)
    if [[ "$new" != 0 && "$new" != "$old" ]] && curl -fs "$url/$id" >/dev/null; then
        test "$(curl -fsS "$url/$id")" = "$record"
        curl -fsS -X DELETE "$url/$id"
        echo "Recovered from PID $old to $new with saved record intact"
        sudo journalctl -u "$unit" -n 15 --no-pager
        exit 0
    fi
done
echo 'Recovery check failed' >&2
exit 1
