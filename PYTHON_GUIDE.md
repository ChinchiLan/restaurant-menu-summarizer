# Python quick guide

Python is the primary backend. The existing TypeScript code is retained for comparison; run only one server on port 3000.

## Already installed? Start here

From the repository folder in IntelliJ's terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn menu_api.main:app --reload --host 127.0.0.1 --port 3000
```

Stop with **Ctrl+C**. `--reload` restarts on source changes. The executable explicitly selects your project's Python environment, so PowerShell activation is unnecessary.

Health: <http://127.0.0.1:3000/health>. Interactive API docs: <http://127.0.0.1:3000/docs>.

## First-time setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock.txt -e ".[dev]"
```

`.venv` contains the project's installed libraries and interpreter launcher. `pip` reads `pyproject.toml`; `-e` makes source changes available without reinstalling; `[dev]` includes pytest and Ruff. The constraints file selects the versions tested for this migration.

Create `.env` from `.env.example` only if you do not already have it. The app reads the existing root `.env`; never overwrite or commit your keys. Set `API_KEY` for Insomnia authentication and `OPENAI_API_KEY` for model calls. Health and mocked tests do not need paid calls.

## IntelliJ Run button (configure once)

With the Python plugin enabled:

1. Select the existing interpreter `.venv/Scripts/python.exe`.
2. Add a **Python** Run configuration.
3. Choose **Module name**: `uvicorn`.
4. Parameters: `menu_api.main:app --reload --host 127.0.0.1 --port 3000`.
5. Working directory: the repository root.
6. Use **Run** to start and **Stop** to stop. Do not also start a second server in the terminal.

## Insomnia

- Method: **POST**.
- URL: `http://127.0.0.1:3000/api/summarize`.
- Header: `x-api-key` = your `API_KEY` from `.env`.
- Body type: **JSON**.

```json
{
  "url": "https://www.nejendvorek.cz/jidelni-listek",
  "date": "2026-12-12"
}
```

Use a date actually covered by the current page. Start without preferences; then add a maximum `price` and excluded `allergens`. Missing allergen information is excluded when allergen filtering is requested.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check menu_api python_tests
.\.venv\Scripts\python.exe -m ruff format --check menu_api python_tests
.\.venv\Scripts\python.exe -m pip check
```

The full contract, Docker instructions, configuration, architecture and limitations are in [README.md](README.md). [Migration notes](docs/python-migration.md) distinguish code completion from deployment and live-model verification.
