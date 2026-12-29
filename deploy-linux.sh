#!/usr/bin/env bash
# Run from the project directory in Ubuntu with systemd.
set -euo pipefail
cd "$(dirname "$0")"
[[ $(cat /proc/1/comm) == systemd ]] || { echo "Start Ubuntu with systemd enabled first."; exit 1; }
if systemctl is-active --quiet local-api.service || sudo test -f /var/lib/local-api/history.sqlite3; then
    echo "An older service or database was found. Follow the README upgrade steps first."
    exit 1
fi
sudo apt-get update
sudo apt-get install -y python3-venv curl zstd ca-certificates
if ! command -v ollama >/dev/null; then
    installer=$(mktemp)
    curl -fsSL --retry 3 https://ollama.com/install.sh -o "$installer"
    sh "$installer"
    rm -f "$installer"
fi
sudo systemctl enable --now ollama
curl -fsS --retry 30 --retry-connrefused --retry-delay 2 http://127.0.0.1:11434/api/tags >/dev/null
if ! ollama show llama3.2:1b >/dev/null 2>&1; then
    ollama pull llama3.2:1b
fi
sudo install -d -m 755 /opt/local-ai-api
sudo install -d -m 755 /opt/local-ai-api/app
sudo install -m 644 app/*.py /opt/local-ai-api/app/
sudo install -m 644 main.py requirements.txt /opt/local-ai-api/
sudo python3 -m venv /opt/local-ai-api/.venv
sudo /opt/local-ai-api/.venv/bin/python -m pip install -r /opt/local-ai-api/requirements.txt
sudo install -m 644 local-ai-api.service /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/local-ai-api.service
sudo systemctl daemon-reload
sudo systemctl enable local-ai-api
sudo systemctl restart local-ai-api
curl -fsS --retry 90 --retry-connrefused --retry-delay 1 http://127.0.0.1:8000/openapi.json >/dev/null
for service in local-ai-api ollama; do
    systemctl is-active "$service"
    systemctl is-enabled "$service"
done
/opt/local-ai-api/.venv/bin/python - <<'PY'
import httpx
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=500, trust_env=False) as api:
    response = api.post("/ai/ask", json={"question": "What is two plus two?"}).raise_for_status().json()
    url = "/history/" + str(response["id"])
    assert api.get(url).raise_for_status().json() == response
    print("Llama answered:", response["answer"])
    api.delete(url).raise_for_status()
PY
sudo journalctl -u local-ai-api -n 10 --no-pager
echo "Deployment verified on Linux at http://localhost:8000/docs"
