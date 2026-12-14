# Frontend

A single-page interface for the existing Python menu summarizer. No accounts, saved preferences, recommendation engine or additional database.

## Setup

Use Node.js 22.13+ and npm. From this directory:

```powershell
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Do not overwrite an existing `.env.local`. Set `BACKEND_URL` to `http://127.0.0.1:3000` and `BACKEND_API_KEY` to the root Python `.env`'s `API_KEY`. Keep the Python server running in a separate terminal. Visit <http://127.0.0.1:3001>. Both servers bind to localhost. Stop with Ctrl+C. `npm run build` and `npm start` run the production frontend locally.

## How the parts fit

`app/page.tsx` is a server component. It computes today's Europe/Prague date for every request and renders the header and client workspace. `MenuSummarizer` owns a small local React state machine: initial, loading, successful or failed. `MenuForm` owns the input values and field errors. The allergen popover uses real labelled checkboxes, keyboard support and Radix focus handling. Results preserve the Czech meal/category/day text and display prices in CZK; category and portion move below the meal name on small screens.

`lib/api.ts` sends a JSON request to the same-origin Next.js route. `app/api/summarize/route.ts` reads the server configuration, validates the request, and attaches `x-api-key` when calling FastAPI. It never uses the submitted restaurant URL as the proxy destination: only the configured backend receives the key. Redirects are rejected, responses are not cached by Next.js, raw exception details are hidden, and successful responses are checked against the backend contract. FastAPI still owns scraping, AI extraction, caching and filtering.

`types/menu.ts` reflects `menu_api/models.py`: numeric nullable prices, nullable string-array allergens, nullable weight and nullable `recommendedMeal`. The latter remains part of the transport contract but is deliberately not presented as a recommendation. `lib/validation.ts` uses Zod to validate untrusted data at client/server boundaries; it does not duplicate extraction or filtering.

Allergen names follow [EU Regulation 1169/2011 Annex II](https://eur-lex.europa.eu/eli/reg/2011/1169/oj/eng). The numbers follow Czech restaurant conventions. Confirm actual numbering and allergens with the restaurant; this UI cannot certify food safety. Source details that are absent remain unavailable. A known empty allergen list says “None listed,” which is not an allergy-safety claim.

## UI components

`components/ui/` contains the official shadcn/ui new-york Radix components, copied from the upstream registry with local imports and a non-animated popover. They are source files owned by this app, not an installed monolithic UI framework. `components.json` records the shadcn aliases and style. The palette lives in `app/globals.css`; system fonts avoid third-party font downloads. Upstream shadcn/ui is MIT licensed; see `SHADCN_LICENSE`.

## Checks

Next.js regenerates `next-env.d.ts` and route types during dev/build/type generation. They are ignored by Git. The typecheck command generates these first, so it also works on a fresh checkout. Production builds also generate standalone output for `frontend/Dockerfile`; the container runs `node server.js` on port 3001 and receives backend configuration at runtime.

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm run test:e2e
```

Vitest covers invalid URL/date/budget/allergen inputs, Prague midnight/DST offsets, optional preferences, private-key forwarding, oversized bodies, malformed upstream data, safe error responses, loading, duplicate submission prevention, null values, empty menus and filtered-out results. Playwright covers real interactions and layout at desktop and 375-pixel mobile widths, with screenshot output in ignored `test-results/`. Browser extraction responses are mocked, so no OpenAI calls are made. Local Playwright uses installed Google Chrome; CI installs and uses bundled Chromium.

## Limits

The optional **Ask about saved menus** section uses `MenuQuestions.tsx` and `/api/ask` for cited answers over existing cached dishes. It shares the private server proxy with summarization. See [RAG notes](../docs/rag.md) for retrieval, cache expiry, API costs and limitations. The existing filters do not apply to questions.

Deployment-tooling verification on 13 December 2026: a clean GitHub Actions install passed frontend lint, types, 45 unit/component tests, production build and four Chromium browser tests. Both Docker images built and started successfully; proxy authentication, browser-asset secret scanning and cache-volume persistence passed. The Python suite now has 100 tests and 34 subtests. Local Docker and a real Azure deployment remain untested.

Verification on 13 December 2026: production build, TypeScript, ESLint, 45 Vitest tests and 4 desktop/mobile Playwright tests passed. The existing 67 Python tests (34 subtests) and 83 legacy Node tests also passed. A real request through Next.js reached FastAPI and returned its expected unsafe-URL validation error; successful extraction displays used mocked data, without paid model calls. The generated browser assets were scanned for the configured backend/OpenAI key values and neither was present. Documentation links and the `npm ci --dry-run` installation plan were checked. A full fresh `npm ci` and public cloud deployment were not exercised.

The first install encountered an npm 11.5.2 resolver error; installation succeeded using npm 11.21.3 via `npx`. The committed lockfile then passed the original npm's `ci --dry-run`. No global npm upgrade was performed. The existing Python TestClient deprecation warning remains unrelated to this frontend.

- The backend reads static HTML. Image/PDF menus, scripts, iframes, missing dates and heuristic detection can prevent extraction; the frontend does not solve those backend limitations.
- The page starts with today's Prague date. A tab left open overnight keeps its selected date until refreshed or edited.
- The proxy waits 100 seconds (FastAPI defaults to 90); the client waits 115 seconds. `maxDuration=110` is a hosting hint, not a guarantee. A host with a shorter request limit will interrupt extraction. If backend timeouts are changed, update these deadlines together.
- Keys are hidden from the browser, but that does not make the proxy a public authorization system. Cross-origin browser submissions are rejected, but direct HTTP clients can still call the local route. Add deployment access/abuse controls before exposing a shared paid key publicly. Do not bind a development server to all network interfaces.
- No frontend test proves AI accuracy, menu freshness or real-world allergy safety. No live paid extraction is needed to verify the proxy's authentication and validation paths.
- Backend and frontend are separate processes. The root npm scripts belong to the legacy TypeScript backend; run frontend npm commands in this directory.
