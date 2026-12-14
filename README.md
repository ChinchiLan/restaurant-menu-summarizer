# Restaurant Menu Summarizer

Python/FastAPI backend that turns Czech restaurant daily-menu pages into validated JSON, caches the unfiltered results in SQLite, and filters meals by budget and excluded allergens.

The project started as a TypeScript/Express API. Python is now the primary backend; the original implementation is retained for comparison and rollback. A Next.js frontend provides a simple daily-menu form and readable results. Docker runs both applications together, GitHub Actions checks the code and containers, and Terraform describes a private Azure demo deployment.

## What works

- Authenticated `POST /api/summarize` with URL, calendar date and optional preferences.
- Static HTML retrieval with size limits, redirect checks and public-address validation.
- A daily-menu pre-check that ignores navigation links and skips all model calls when no evidence is found.
- OpenAI extraction with validated output, bounded price-normalization tool calls, timeouts and transient retries.
- SQLite cache keyed by URL and date, expiring at the next Europe/Prague calendar day. Preferences are applied after caching.
- Unknown prices/allergens preserved as `null`; explicit, predictable filtering rules.
- Interactive API documentation, health checks and diagnostic logs.
- Questions over cached menus using embedding retrieval, cited LLM answers and explicit empty/insufficient-information states.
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

## Run the complete app

The frontend lives in `frontend/` and uses Next.js App Router, React, TypeScript, Tailwind CSS, shadcn/ui and ESLint. Use Node.js 22.13+ (Node 22 LTS is recommended). Its dependencies and lockfile are independent of the legacy Node backend at the repository root.

First-time frontend setup, from the repository root:

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
```

Only copy the example if `.env.local` does not already exist. In `frontend/.env.local`, set `BACKEND_URL=http://127.0.0.1:3000` and `BACKEND_API_KEY` to the same value as `API_KEY` in the root Python `.env`. Never put the OpenAI key in the frontend configuration. Restart Next.js after changing environment variables.

Run the applications in **two terminals**:

```powershell
# Terminal 1, repository root:
.\.venv\Scripts\python.exe -m uvicorn menu_api.main:app --reload --host 127.0.0.1 --port 3000
```

```powershell
# Terminal 2, repository root:
cd frontend
npm run dev
```

Open <http://127.0.0.1:3001>. Stop each process with **Ctrl+C** in its terminal. Use `npm run build` then `npm start` inside `frontend/` for a production frontend build, still bound to localhost:3001. This does not deploy the app.

The browser sends only the menu URL, date and optional filters to Next.js `/api/summarize`. That server route validates the request, forwards it to FastAPI with `x-api-key`, and returns validated menu data or a safe error. `BACKEND_URL` and `BACKEND_API_KEY` are server environment variables without a `NEXT_PUBLIC_` prefix. Browser requests never contain either API key; OpenAI remains exclusively behind FastAPI. No CORS change is needed because browser requests use the same origin as the frontend.

| Frontend location | Responsibility |
|---|---|
| `app/page.tsx`, `layout.tsx`, `globals.css` | Page, metadata, current Prague date and visual theme |
| `components/MenuSummarizer.tsx` | Local React request state, loading, errors and results |
| `components/MenuForm.tsx`, `AllergenSelector.tsx` | Accessible inputs and all 14 allergen exclusions |
| `components/MenuResults.tsx`, `MenuTable.tsx` | Distinct empty states, responsive results, unknown-value labels |
| `components/MenuQuestions.tsx` | Questions over cached menus with original source links |
| `components/ui/` | Locally owned shadcn/ui primitives |
| `app/api/summarize/route.ts`, `app/api/ask/route.ts`, `lib/server-proxy.ts` | Private-key proxy, bounded input, validation and timeout handling |
| `lib/`, `types/` | Client API calls, boundary validation, dates, static allergens and API types |
| `tests/`, `e2e/` | Mocked unit/component/proxy tests and desktop/mobile browser tests |

The date defaults to today's calendar date in Europe/Prague on each page request. Leave optional filters blank to return the complete extracted menu. A successful empty response is distinguished from a failed extraction, and from a daily menu whose dishes all failed the filters. The interface does not rank or recommend dishes.

Frontend verification commands, inside `frontend/`:

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm run test:e2e
```

Browser tests use installed Google Chrome and mock extraction responses; they start a frontend dev server if needed. Install Chrome first, or adapt Playwright's `channel` and install its Chromium browser. Tests do not require API credit. See [frontend notes](frontend/README.md) for security boundaries, test details and implementation choices.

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
docker compose -f compose.yml up --build --wait --wait-timeout 180
docker compose -f compose.yml logs -f
docker compose -f compose.yml down
```

Stop your development servers first to free ports 3000 and 3001. Open <http://127.0.0.1:3001>. The root `.env` supplies `API_KEY` and `OPENAI_API_KEY`; the frontend receives only the backend key and talks to `http://backend:3000` inside Docker. `frontend/.env.local` is not used by Compose. Secrets are excluded from both image build contexts and are supplied only at runtime.

Both containers run as non-root users and have health checks. Compose waits for FastAPI before starting Next.js. The Python cache is stored in the `python-menu-data` named volume; `down` keeps it, while `down --volumes` deletes it. The Next.js image uses standalone output and includes the generated browser assets. Host ports bind only to localhost. `compose.python.yml` remains available for a backend-only container, and `docker-compose.yml` retains the legacy TypeScript setup; always specify `-f` explicitly.

Docker is unavailable on the development machine. The CI container job builds both images, checks startup and proxy authentication, scans browser assets for the test key and verifies that the volume survives container recreation. It uses no real OpenAI key.

## Questions over saved menus (RAG)

After summarizing one or more menus, open **Ask about saved menus** and ask a question for the same date. The backend retrieves related dish excerpts using embeddings, then generates an answer with original source links. It can return “no saved menus” or “not enough information”. This searches the existing unfiltered daily cache; it adds no user accounts or recommendation engine. Embedding and answer calls use your existing OpenAI key and incur API usage only when you ask a question.

See [RAG implementation, API example and limitations](docs/rag.md). The existing `POST /api/summarize` response is unchanged; questions use the authenticated `POST /api/ask` endpoint.

## CI and Azure infrastructure

`.github/workflows/ci.yml` runs on pull requests and pushes to main. Separate jobs check Python tests/lint/dependencies, frontend lint/types/tests/build and desktop/mobile Chromium interactions, Docker startup/integration, and Terraform formatting/validation/mock tests. Tests use mocked extraction responses and incur no model charges. Workflow permissions are read-only; CI receives no Azure or production API credentials and never runs Terraform apply.

`infra/` describes an Azure Ubuntu VM, disk, network and SSH access limited to your public IP. Docker runs the same Compose stack on that VM. The frontend is accessed through an SSH tunnel, so a paid model endpoint is not exposed publicly. See [Azure setup, PowerShell commands and limitations](infra/README.md). Terraform code is prepared and tested without creating cloud resources; an actual Azure deployment remains a separate step.

## Known limitations and deployment boundary

- No JavaScript execution, day-tab clicking, iframe following, image/PDF/OCR extraction or automatic menu discovery. A partially readable page can still hide its actual menu in an iframe and be misclassified as non-daily.
- Daily-menu detection is heuristic. The model sees at most 5000 text characters and 2500 HTML characters for extraction, so long pages can omit relevant sections. An empty extraction does not explain whether a date is missing or content was overlooked.
- Model output is probabilistic. Source menu dates, prices and allergens need real-world evaluation; the app must not invent missing information.
- Provider rate/quota failures currently use the generic `llm/extractionFailed` response; diagnostics include the exception class. RateLimitError can mean either traffic limits or exhausted API credit.
- This is a local portfolio backend, not a production deployment. URL/DNS checks reduce SSRF risk but do not prevent DNS rebinding between validation and connection. Before public exposure, add network-enforced egress restrictions, request-body limits, rate limiting and operational monitoring.

## Migration and next steps

Core backend behavior has been migrated to Python and is covered by the automated suite. The original Node backend remains available with its own package files and Docker setup: [legacy Node instructions](docs/legacy-node.md). Migration differences and verification evidence are in [the migration notes](docs/python-migration.md).

Actual Azure provisioning and deployment verification remain to be done. User accounts, team selection and agent-based recommendations are outside the current scope. The frontend is not a public authentication or rate-limiting system; before hosting it publicly, protect the proxy against unauthorized paid model usage. A hosting platform must allow requests lasting at least 110 seconds. FastAPI's default deadline is 90 seconds, the proxy's is 100 seconds and the browser's is 115 seconds.

## License

MIT — see [LICENSE](LICENSE).
