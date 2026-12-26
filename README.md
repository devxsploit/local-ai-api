# Local Q&A API

Ask a local Llama model a question and retrieve the answer later by ID. FastAPI handles requests, Ollama generates answers, and SQLite stores the history. You can also create, edit and delete entries without running a model.

## Run locally

Use Python 3.12 and SQLite 3.35 or later. Install [Ollama](https://ollama.com/download) and start it. If the desktop app is not running, use `ollama serve` in a separate terminal.

From the project directory, create a virtual environment with `python -m venv .venv`. Activate it with `source .venv/bin/activate` on Linux or `.\.venv\Scripts\Activate.ps1` in PowerShell.

```sh
python -m pip install -r requirements.txt
ollama pull llama3.2:1b
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open [the interactive API docs](http://127.0.0.1:8000/docs). Select **POST /ai/ask**, click **Try it out**, and submit this request.

```json
{"question": "What does a database index do?"}
```

The response includes the answer, a record ID and two UTC timestamps. Use the ID in **GET /history/{id}** to retrieve the same answer after restarting the server.

## Endpoints

| Method | Path | Result |
| --- | --- | --- |
| POST | /ai/ask | Generate an answer and save the pair |
| POST | /history | Save a question and answer supplied by the caller |
| GET | /history | List entries newest first, with limit and offset |
| GET | /history/{id} | Read one entry |
| PUT | /history/{id} | Replace both fields on an existing entry |
| DELETE | /history/{id} | Delete one entry and return HTTP 204 |

For manual creation and updates, send both fields.

```json
{"question": "What is CRUD?", "answer": "Create, read, update and delete."}
```

Missing entries return 404. Invalid input returns 422. If Ollama reaches the response limit, the API retries once with a larger budget. A second cutoff returns 502 without saving a partial answer. An unavailable model or server returns 503 and a timeout returns 504.

## Configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| DATABASE_PATH | history.sqlite3 | SQLite file in a writable directory |
| OLLAMA_MODEL | llama3.2:1b | Model installed in Ollama |

The API sends only the current question to Ollama on 127.0.0.1:11434. History is stored in plaintext. Keep the API on localhost because it has no authentication.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python smoke.py
```

The automated tests use temporary databases and simulated model responses. The smoke test needs a running model and a free port 18081. It starts two API processes in sequence and checks that the saved answer survives the restart.

## Linux service

On Ubuntu 24.04 with systemd, run these commands from the repository root. The deployment script uses sudo, installs dependencies and installs Ollama if missing. It downloads the default model, enables both services and tests a real request. Stop any development server on port 8000 first.

```sh
bash deploy-linux.sh
systemctl status local-api --no-pager
sudo journalctl -u local-api -n 20 --no-pager
```

The service runs from `/opt/local-api` and stores data in `/var/lib/local-api/history.sqlite3`. The service database is separate from the development database.

On a test system, run `bash verify-recovery.sh` to interrupt the API deliberately. The script checks for a new process ID and verifies that the saved test entry survived before deleting it.
