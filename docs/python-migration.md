# Python migration

## Scope

The primary backend is Python 3.12+ with FastAPI. The TypeScript implementation in `src/` and `tests/`, npm scripts, and original Docker files remain available. No frontend or cloud deployment is included.

| Concern | Python implementation |
|---|---|
| Application lifecycle | `menu_api/main.py` |
| HTTP routes, authentication, error responses | `menu_api/api/` |
| Scraping, extraction, caching, filtering | `menu_api/services/` |
| Configuration, errors, retries | `menu_api/core/` |
| Validated request/response data | `menu_api/models.py` |
| Model instructions | `menu_api/prompts.py` |

The API keeps `POST /api/summarize`, `GET /health`, the `x-api-key`/Bearer authentication options, and the original response field names. FastAPI also provides `/docs` and `/openapi.json`.

## Deliberate behavior changes

- Preferences are optional. Without them, return the whole extracted menu and no recommendation.
- Store unfiltered results in a separate `python-cache.db`, keyed by URL/date, until the next midnight in Europe/Prague. Apply each caller's preferences afterward.
- Reject unknown prices when a budget is specified, and unknown allergens when exclusions are specified. The first matching item is the recommendation; there is no AI ranking yet.
- Ignore navigation links in the daily-menu heuristic. A negative pre-check skips both model calls and uses a hostname-based restaurant name.
- Report unreadable/unsupported content as an error instead of asserting that no daily menu exists. Partially readable pages can still defeat the heuristic.
- Validate public destination addresses and redirects, limit downloaded content, bound tool calls, retry transient failures, and clean up clients/database connections on shutdown.
- Root `.env` loading survives the move into `core/`. Environment variables take precedence. For a regular installed wheel, configuration defaults to the launch directory.

## Verification recorded on 12 December 2026

| Check | Result |
|---|---|
| Python automated suite | 62 tests passed, including 34 subtests |
| Ruff lint and formatting | Passed |
| Installed dependency consistency (`pip check`) | Passed |
| Original TypeScript build | Passed |
| Original Node test suite | 83 tests passed in 7 suites |
| Local Uvicorn startup and health/schema | Passed on an isolated local instance |
| Docker build/run | Not run: Docker is not installed in this workspace |
| Fresh wheel build/install | Not verified: setuptools/wheel are unavailable and package download is blocked here |

Automated tests mock restaurant and model calls, so they do not spend API credit or prove accuracy on every live restaurant. The successful live restaurant requests exercised before this cleanup are useful smoke checks, not a representative extraction evaluation. One upstream TestClient/httpx deprecation warning remains.

The dependency snapshot in `requirements.lock.txt` records the installed Python 3.12 environment. It constrains direct and transitive application/development packages; it does not pin the Python interpreter, build dependencies or OS libraries, and is not a hash-verified lock.

## Remaining boundaries

Static HTML only: no browser execution, iframe traversal, OCR, PDF extraction or menu discovery. Extraction input is truncated to 5000 text and 2500 HTML characters. A false result can also mean the requested date was not extracted. Provider quota/rate failures still share the generic extraction error.

This is a local portfolio backend. Public deployment still needs network-enforced egress restrictions, request-body limits, rate limiting, monitoring and live extraction evaluation. Next.js, saved preferences, team selection, agents/MCP and Azure deployment are separate future work.

Start/use instructions: [README](../README.md) and [Python guide](../PYTHON_GUIDE.md). Original instructions: [legacy Node guide](legacy-node.md).
