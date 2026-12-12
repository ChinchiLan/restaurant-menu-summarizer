# Restaurant Menu Summarizer

Python/FastAPI backend that turns Czech restaurant daily-menu pages into validated JSON, caches the unfiltered results in SQLite, and filters meals by budget and excluded allergens.

The project started as a TypeScript/Express API. Python is now the primary backend; the original implementation is retained for comparison and rollback. The project focuses on daily-menu extraction and summarization. A frontend and cloud deployment are not implemented yet.

## What works

- Authenticated `POST /api/summarize` with URL, calendar date and optional preferences.
- Static HTML retrieval with size limits, redirect checks and public-address validation.
- A daily-menu pre-check that ignores navigation links and skips all model calls when no evidence is found.
- OpenAI extraction with validated output, bounded price-normalization tool calls, timeouts and transient retries.
- SQLite cache keyed by URL and date, expiring at the next Europe/Prague calendar day. Preferences are applied after caching.
- Unknown prices/allergens preserved as `null`; explicit, predictable filtering rules.
- Interactive API documentation, health checks and diagnostic logs.
- Automated API, scraper, model-adapter, configuration and cache tests using mocked external calls.

## Run locally (PowerShell)

Requires Python 3.12 or newer. Run commands from the repository root.

First-time installation:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock.txt -e ".[dev]"
Copy-Item .env.example .env
```

Only copy `.env.example` if `.env` does not already exist. Set your own `API_KEY` and `OPENAI_API_KEY` in `.env`. The first protects this API; the second authenticates paid OpenAI calls. Never commit either secret. Health checks and mocked tests do not need an OpenAI key.

If you already installed the project, do not recreate `.venv` or overwrite `.env`.

Start:

```powershell
.\.venv\Scripts\python.exe -m uvicorn menu_api.main:app --reload --host 127.0.0.1 --port 3000
```

Keep the terminal open. Stop with **Ctrl+C**. Activation is optional because the command selects the project's Python explicitly. Stop any Node server using port 3000 first.

- Health: <http://127.0.0.1:3000/health>
- Interactive docs: <http://127.0.0.1:3000/docs>
- OpenAPI schema: <http://127.0.0.1:3000/openapi.json>

In IntelliJ, select `.venv/Scripts/python.exe` as the interpreter. See [the Python guide](PYTHON_GUIDE.md) for a one-time Run configuration.

## Use with Insomnia or Postman

Create a **POST** request to `http://127.0.0.1:3000/api/summarize`, choose a **JSON** body, and set header `x-api-key` to your own `API_KEY`. `Authorization: Bearer <API_KEY>` also works.

Example request (replace the date with one actually covered by the page):

```json
{
  "url": "https://www.nejendvorek.cz/jidelni-listek",
  "date": "2026-12-12",
  "preferences": {
    "price": 200,
    "allergens": [7]
  }
}
```

Omit `preferences` to inspect the complete extracted menu before filtering. The URL must point to a page that already contains menu text; the app does not search for menus elsewhere on the site.

Illustrative response, not a claim about that restaurant's actual food:

```json
{
  "restaurant_name": "Example restaurant",
  "date": "2026-12-12",
  "day_of_week": "Sobota",
  "menu_items": [
    {
      "name": "Vegetable soup",
      "category": "polévka",
      "price": 55.0,
      "allergens": ["9"],
      "weight": "250 ml"
    }
  ],
  "daily_menu": true,
  "recommendedMeal": "Vegetable soup"
}
```

### Response and filter rules

- `price` is a maximum in Kč; unknown prices do not pass it.
- `allergens` lists numbers to **exclude**, not include. If exclusions are supplied, unknown allergen information (`null`) is also excluded; a known empty list can pass.
- `daily_menu` describes whether extraction found items **before filters**. It can be `true` while `menu_items` is empty because preferences excluded everything.
- `daily_menu: false` means no applicable daily menu was detected/extracted. It is not proof the restaurant has no menu; detection can miss unsupported content.
- `recommendedMeal` is the first matching item, not an AI ranking. It is `null` when preferences are omitted or nothing matches.
- Extracted allergens must be checked with the restaurant; the filter does not certify allergy safety.

Failures use a stable envelope:

```json
{
  "error": {
    "code": "restaurantMenuSummarizer/scraper/noReadableContent",
    "message": "The page was downloaded, but no readable text could be extracted. It may require JavaScript or contain an image/PDF menu. Daily menu availability could not be determined.",
    "details": {}
  }
}
```

| Status | Meaning |
|---|---|
| 400 | Invalid input or disallowed URL |
| 401 | Missing/incorrect API key |
| 500 | Server configuration or unexpected internal error |
| 502 | Website retrieval, unsupported/empty content, model call or invalid model output |
| 504 | Overall processing timeout |

## How it works

Authenticate → validate → cache lookup → download HTML → daily-menu pre-check → parallel menu/name extraction → validate and normalize → cache unfiltered result → apply preferences → JSON.

| Location | Responsibility |
|---|---|
| `menu_api/main.py` | App factory, startup and cleanup of database/HTTP/model clients |
| `menu_api/api/` | Routes, authentication, dependencies and error handlers |
| `menu_api/services/` | Menu workflow, scraping, OpenAI adapter and SQLite cache |
| `menu_api/services/menu_rules.py` | Daily-menu detection and preference filtering |
| `menu_api/core/` | Settings, application errors and retry policy |
| `menu_api/models.py` | Request, extraction and response validation |
| `menu_api/prompts.py` | Model instructions |
| `python_tests/` | Mocked automated tests |
| `src/`, `tests/` | Retained TypeScript implementation and tests |

## Configuration

Settings read root `.env`; environment variables override it. The existing `.env` and Node cache are preserved.

| Variable | Default / purpose |
|---|---|
| `API_KEY` | Required for protected requests |
| `OPENAI_API_KEY` | Required when extraction calls the model; API credit is separate from ChatGPT subscriptions |
| `OPENAI_MODEL` | `gpt-4o-mini` |
| `PYTHON_CACHE_PATH` | `python-cache.db` at the repository root |
| `REQUEST_TIMEOUT_SECONDS` | `90` |
| `MAX_PAGE_BYTES` | `2000000` |
| `LOG_LEVEL` | `info`; use `debug` for additional diagnostics |

The terminal shows cache hits/misses, fetched bytes, text length, pre-check outcome, extracted item count and filtering counts. Cached results skip fresh extraction, including cached empty results. Page content may change during the day while the cached result remains valid until midnight.

## Tests and checks

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check menu_api python_tests
.\.venv\Scripts\python.exe -m ruff format --check menu_api python_tests
.\.venv\Scripts\python.exe -m pip check
```

Tests do not contact restaurants or incur model charges. They cover authentication, validation, routes, cache persistence/expiry, filtering, scraper failures and redirects, unsafe addresses, model validation, tool limits and retry behavior. Mocked tests cannot establish extraction accuracy on arbitrary live menus.

`requirements.lock.txt` records the tested Python 3.12 dependency versions, including development tools. `pyproject.toml` defines supported version ranges; install with `-c requirements.lock.txt` to use the snapshot. It is not a hash-verified or cross-platform dependency lock.

## Docker

With Docker Engine/Desktop and Compose installed and running:

```powershell
docker compose -f compose.python.yml up --build -d
docker compose -f compose.python.yml logs -f backend
docker compose -f compose.python.yml down
```

The Python container runs as a non-root user, binds host port 3000 to localhost, checks `/health` and stores its database in the `python-menu-data` volume. `down` keeps that volume. Do not run Node and Python Compose services on the same host port.

Docker execution is not yet verified in this workspace because Docker is unavailable. See [migration verification notes](docs/python-migration.md) for the recorded checks and remaining boundaries.

## Known limitations and deployment boundary

- No JavaScript execution, day-tab clicking, iframe following, image/PDF/OCR extraction or automatic menu discovery. A partially readable page can still hide its actual menu in an iframe and be misclassified as non-daily.
- Daily-menu detection is heuristic. The model sees at most 5000 text characters and 2500 HTML characters for extraction, so long pages can omit relevant sections. An empty extraction does not explain whether a date is missing or content was overlooked.
- Model output is probabilistic. Source menu dates, prices and allergens need real-world evaluation; the app must not invent missing information.
- Provider rate/quota failures currently use the generic `llm/extractionFailed` response; diagnostics include the exception class. RateLimitError can mean either traffic limits or exhausted API credit.
- This is a local portfolio backend, not a production deployment. URL/DNS checks reduce SSRF risk but do not prevent DNS rebinding between validation and connection. Before public exposure, add network-enforced egress restrictions, request-body limits, rate limiting and operational monitoring.

## Migration and next steps

Core backend behavior has been migrated to Python and is covered by the automated suite. The original Node backend remains available with its own package files and Docker setup: [legacy Node instructions](docs/legacy-node.md). Migration differences and verification evidence are in [the migration notes](docs/python-migration.md).

Planned, not delivered: a simple Next.js frontend, deployment verification and cloud deployment. User accounts, team selection and agent-based recommendations are outside the current scope.

## License

MIT — see [LICENSE](LICENSE).
