# Local Q&A API

**Dev Kumar Ray**

Ask a local Llama model questions through FastAPI and save the answers in SQLite. You can also create, read, update and delete entries while Ollama is offline. SQLAlchemy maps each question and answer to a row in SQLite. No paid API key is required.

I chose `llama3.2:1b` because it fits on a laptop with limited memory and can answer short questions on a CPU. Its answers can be inaccurate, so check important facts.

For the internship deployment, use [Ubuntu Server](#deploy-on-ubuntu-server) with systemd. The API, database and Ollama all run on the same Linux host. Windows is an additional local development option.

Choose [Windows](#windows) or [Linux](#linux) for a local session. For automatic startup and crash recovery, skip local setup and [deploy on Ubuntu Server](#deploy-on-ubuntu-server).

## Local setup

Install [Python 3.12](https://www.python.org/downloads/) with SQLite 3.35+ and [Git](https://git-scm.com/downloads). For AI answers install [Ollama](https://ollama.com/download) on the same machine. Open the Ollama app on Windows. On Linux start the Ollama service or run `ollama serve` in another terminal if the server is offline.

Run these commands once for AI support. Skip them for manual CRUD.

```sh
ollama pull llama3.2:1b
ollama list
```

Clone the project in a writable folder. If you have a ZIP, extract it and open a terminal in the folder containing `main.py` instead.

```sh
git clone https://github.com/devxsploit/local-ai-api.git
cd local-ai-api
```

### Windows

Use PowerShell or Command Prompt. If the project already has a working virtual environment, skip creation and run only the last command. For a fresh setup, check that `py --list` shows Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

If the launcher cannot find 3.12, install Python 3.12 or use `python -m venv .venv` if `python --version` already shows 3.12. With uv installed, you can also create a new environment using `uv venv --python 3.12 --seed .venv`. If an existing environment reports `No module named pip`, run `.\.venv\Scripts\python.exe -m ensurepip --upgrade` and retry the dependency installation.

Open [the local server](http://127.0.0.1:8000/) to go directly to Swagger UI at `/docs`.

### Linux

On Ubuntu 24.04 install prerequisites with `sudo apt update && sudo apt install -y git python3-venv`. On other distributions install Python 3.12 with venv support. For WSL 2 run Ollama and the API inside the same distribution.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

### Use the API

1. Keep the terminal open and visit [Swagger UI](http://127.0.0.1:8000/docs).
2. Expand **POST /ai/ask**, select **Try it out**, paste `{"question":"What is SQLite? Answer in one sentence."}` and click **Execute**. The first request may take longer while the model loads.
3. Copy the returned `id`. Without Ollama, use **POST /history** with the [manual example](#api-reference) to get an ID.
4. Run **GET /history** to list entries. Use the ID in **PUT /history/{id}** with both fields to edit a record. Read it with **GET /history/{id}**.
5. Use **DELETE /history/{id}** to remove the test record. Success returns 204 with an empty body.

Press Ctrl+C to stop the API. Next time, open the project folder and repeat only the last command for your OS. Start Ollama again if needed. If port 8000 is busy, append `--port 8080` to the launch command and open [port 8080](http://127.0.0.1:8080/docs).

### Storage and model settings

Local runs store `history.sqlite3` beside `main.py`. If you previously launched from another directory, set `DATABASE_PATH` to your existing database before starting. Choose an existing writable folder. Relative overrides resolve from the terminal's working directory.

| Setting | PowerShell | Linux |
| --- | --- | --- |
| Database | `$env:DATABASE_PATH = "$HOME\history.sqlite3"` | `export DATABASE_PATH="$HOME/history.sqlite3"` |
| Model | `$env:OLLAMA_MODEL = "llama3.2:1b"` | `export OLLAMA_MODEL="llama3.2:1b"` |

Use a model from `ollama list`. For a 503 response, check that Ollama is running on port 11434 and the chosen model is installed. Keep the API on loopback because anyone with access can read and delete history.

## Deploy on Ubuntu Server

Use a Linux host running systemd, with sudo access and an internet connection for the initial install. The setup targets Python 3.12 and SQLite 3.35 or later. Ports 8000 and 11434 are reserved for the API and Ollama respectively.

```bash
sudo apt-get update
sudo apt-get install -y git
git clone https://github.com/devxsploit/local-ai-api.git
cd local-ai-api
./deploy-linux.sh
```

Review [deploy-linux.sh](deploy-linux.sh) before running it. The script installs system packages, uses the official Ollama installer if needed, and pulls `llama3.2:1b` if missing. It enables both services at boot and checks that a generated answer can be read back and deleted.

The API listens on `127.0.0.1:8000`. Ollama runs on the same Linux host at `127.0.0.1:11434`. No paid API key is required.

## Check the deployment

```bash
systemctl is-active local-ai-api ollama
systemctl is-enabled local-ai-api ollama
ollama list
curl -fsS http://127.0.0.1:8000/history
```

Both services should be active and enabled. An empty history returns `[]`.

### Ask a question

```bash
curl -fsS http://127.0.0.1:8000/ai/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"What does a database index do? Answer in one sentence."}'
```

The response contains the question, answer, record ID and two UTC timestamps. Use the returned ID in the next request. For example, to retrieve record 3, run `curl -fsS http://127.0.0.1:8000/history/3`.

### Open the browser interface

On the server, open [Swagger UI](http://127.0.0.1:8000/docs). For a remote server, run this command on your workstation, replacing `user@server` with your SSH login.

```bash
ssh -N -L 127.0.0.1:8002:127.0.0.1:8000 user@server
```

Keep the SSH session open and visit [the forwarded API docs](http://127.0.0.1:8002/docs). The API has no authentication and stores history in plaintext. Keep both services bound to loopback.

## API reference

| Method | Endpoint | Result |
| --- | --- | --- |
| GET | /health | Return `{"status":"ok"}` when the API is running |
| GET | /ai/history | All saved Q&A pairs, including manual entries, newest first |
| POST | /ai/ask | Generate and save an answer |
| POST | /history | Create an entry from a question and answer |
| GET | /history | List all entries newest first, optionally using limit (1 to 100) and offset |
| GET | /history/{id} | Read an entry |
| PUT | /history/{id} | Replace the question and answer |
| DELETE | /history/{id} | Delete the entry and return HTTP 204 |

For manual creation or replacement, send both fields.

```json
{"question": "What is CRUD?", "answer": "Create, read, update and delete."}
```

Missing entries return 404 and invalid input returns 422. If a generated answer hits the token limit, the API retries once with a larger limit. A second cutoff returns 502 without storing the partial answer. An unavailable model or server returns 503 and a timeout returns 504.

## Service management

[local-ai-api.service](local-ai-api.service) runs Uvicorn under a systemd-managed account. The application lives in `/opt/local-ai-api`, with its Python environment in `/opt/local-ai-api/.venv`. The database lives separately in `/var/lib/local-ai-api/history.sqlite3`.

```bash
sudo systemctl status local-ai-api ollama --no-pager
sudo systemctl restart local-ai-api
sudo journalctl -u local-ai-api -u ollama -f
```

Press Ctrl+C to leave the log viewer. To stop the API, run `sudo systemctl stop local-ai-api`. Start it again with `sudo systemctl start local-ai-api`.

The API reads `DATABASE_PATH` and `OLLAMA_MODEL` at startup. The default model is `llama3.2:1b`. To change it, pull the desired model first, then use `sudo systemctl edit local-ai-api` to set an `Environment=OLLAMA_MODEL=...` entry under `[Service]` and restart the service.

## How it works

The routes in [app/main.py](app/main.py) validate requests using [schemas.py](app/schemas.py). The Ollama client in [ai.py](app/ai.py) waits for a complete answer before saving it. Each request gets a SQLAlchemy session from [database.py](app/database.py). The [QAHistory model](app/models.py) maps to the existing `history` table so older SQLite files retain IDs and timestamps.

### A problem I solved

Opening the URL printed by Uvicorn returned a 404 because the API had no route at `/`. I added a redirect to `/docs` and a test that follows it and checks for HTTP 200. The browser now opens the interactive API directly.

### Upgrading an older Linux installation

If the previous `local-api` service exists, stop and disable it before deploying. Back up its database and move the old database file out of the old service directory before running the installer. Keep the backup private. Once the new service has started, stop it, restore the backup into its state directory and restart. Use the following commands only for the original installation with a database in the default location and no existing new installation.

```bash
sudo systemctl disable --now local-api
sudo install -d -m 700 /var/backups/local-ai-api
sudo mv -n /var/lib/local-api/history.sqlite3 /var/backups/local-ai-api/history.sqlite3
./deploy-linux.sh
sudo systemctl stop local-ai-api
sudo cp /var/backups/local-ai-api/history.sqlite3 /var/lib/local-ai-api/history.sqlite3
sudo systemctl start local-ai-api
curl -fsS http://127.0.0.1:8000/health
```

## Tests

From the project directory use your virtual environment's Python. On Windows replace `.venv/bin/python` below with `.\.venv\Scripts\python.exe`.

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python smoke.py --crud-only
```

The unit tests simulate Ollama. The smoke test starts the API twice on temporary local ports and verifies persistence, editing and deletion using a disposable database. Run it without `--crud-only` to generate the first record with a real local model.

### Crash recovery

On a test server only, run `./verify-recovery.sh`. It deliberately kills the API process. Systemd schedules a restart after three seconds. The script checks that the process ID changed and that the test record survived, then removes the record and displays the journal.

## Ubuntu verification

[Linux verification run](https://github.com/devxsploit/local-ai-api/actions/runs/52520540597) on a temporary Ubuntu 24.04 runner. FastAPI and Ollama ran under systemd on the same host. These full desktop screenshots were captured directly from a virtual X display on the runner. XTerm shows the live commands and their output. Chrome shows Swagger UI and the response from the running API.

### 1. Installed model and direct Ollama response

![Ollama lists llama3.2:1b and answers a question](screenshots/01-ollama.png)

### 2. All eight endpoints and a successful health check

![Swagger UI showing HTTP 200](screenshots/02-swagger.png)

### 3. Saved answer after a restart

![The generated answer and matching history entry with ID 2](screenshots/03-history.png)

### 4. Automatic recovery

![The enabled service restarted with PID 9297 after PID 9266 stopped](screenshots/04-recovery.png)

### 5. Request and recovery logs

![Journal showing requests, forced termination and automatic restart](screenshots/05-journal.png)

## License

[MIT](LICENSE)
