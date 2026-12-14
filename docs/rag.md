# Questions over saved menus (RAG)

This feature answers questions using menus that the summarizer has already extracted. It does not browse for new restaurants or recommend where to eat.

**RAG means retrieval-augmented generation:** first find relevant data, then ask a language model to answer using that data. Here, a question such as “What soups are listed?” retrieves matching dish excerpts and returns an answer with links to their restaurant pages.

## How it works

1. **Existing extraction:** summarizing a URL saves the original, unfiltered menu in SQLite. No changes were made to the summarization API contract.
2. **Retrieval:** `/api/ask` loads non-expired menus for the requested date. Each dish becomes a small text excerpt containing the restaurant, date, name, category, price, allergens and portion. An embedding model converts these excerpts and the question into numeric vectors. Cosine similarity compares their direction to find related text. The five highest-scoring excerpts above a minimum score are selected.
3. **Generation:** the answer model receives only those excerpts, the question and instructions to stay within the evidence. It must either return an answer with source IDs or decline to answer. The server verifies that every citation belongs to a retrieved excerpt, then attaches the original URLs itself.

The embedding model is `text-embedding-3-small` with 256 dimensions. The answer model uses the existing `OPENAI_MODEL` setting. Both use the server's `OPENAI_API_KEY`.

The implementation deliberately uses plain Python for vector comparison. At this scale, a vector database and a RAG framework would add more setup than value. SQLite persists the menus; a bounded in-memory dictionary reuses dish embeddings during the current process. The content hash changes when a dish or price changes. Each question still needs its own embedding.

## Use it

Start the backend and frontend using the existing README commands. No new packages, database tables or credentials are required.

1. Summarize one or more restaurant URLs for the same date.
2. Open **Ask about saved menus** below the form/results.
3. Choose that date and ask a question in Czech or English.
4. Follow the source links to check the original menu.

Insomnia: send `POST http://127.0.0.1:3000/api/ask` with the existing `x-api-key` and a JSON body:

```json
{
  "question": "Jaké polévky jsou v uložených menu?",
  "date": "2026-12-14"
}
```

Illustrative response:

```json
{
  "status": "answered",
  "answer": "V menu je uveden vývar za 45 Kč [S1].",
  "sources": [{
    "id": "S1",
    "restaurant_name": "Example restaurant",
    "url": "https://example.com/menu",
    "date": "2026-12-14",
    "meal_name": "Vývar"
  }]
}
```

`no_menus` means nothing suitable is cached for that date. It returns without calling OpenAI. `insufficient_context` means retrieval or generation could not establish an answer; it returns no citations. Validation, provider and timeout errors use the existing error envelope.

The Next.js `/api/ask` route validates input/output and adds the backend key on the server. It shares proxy code with `/api/summarize`, including request limits, timeouts and safe error handling. Origin checks use the browser's Host header rather than Next.js's internal bind address, so Docker and the documented SSH tunnel work. Forwarded-host headers are not trusted.

## Files

| File | Responsibility |
| --- | --- |
| `menu_api/rag_models.py` | Question, answer and source validation |
| `menu_api/services/rag.py` | Excerpts, embeddings, retrieval and cited generation |
| `menu_api/services/cache.py` | Read fresh unfiltered menus for one date |
| `menu_api/api/questions.py` | Authenticated endpoint and deadline |
| `frontend/components/MenuQuestions.tsx` | Question form, loading, errors, answers and links |
| `frontend/lib/rag.ts` | Frontend boundary schemas and types |
| `frontend/lib/server-proxy.ts` | Shared private-key backend communication |

## Limits and costs

- This is a small demo: at most 20 usable menus and 120 dishes for one query date. Larger corpora return a clear error rather than silently dropping data. The corpus is shared by this single-user app; there is no user isolation.
- “Saved” means the existing daily cache, not a permanent archive. Entries expire at Prague midnight, even for a different requested menu date. Summarize again after expiry. Restarting the process also clears embeddings, so the first question embeds the current dishes again.
- Asking questions adds paid embedding and generation calls. Extraction alone does not create embeddings. Automated tests mock those calls; no real extraction or RAG evaluation is necessary to run the test suite.
- The answer uses up to five retrieved dishes. It cannot prove an exhaustive list, the cheapest meal or a complete comparison of all restaurants. The similarity cutoff of 0.3 is a starting heuristic, not a calibrated confidence score.
- Sources are extracted data, not independently verified facts. Incorrect extraction can produce an incorrect cited answer. Citation checks prove that IDs exist, not that every generated claim is supported. Never infer allergy safety, unlisted ingredients or current availability.
- The question feature searches unfiltered menus; the maximum-price and allergen controls above apply only to summarization results. Use the existing form for deterministic filtering.
- No chat history, agents, recommendations, PDF ingestion or separate vector database. Vector search is linear and embeddings are not persisted; revisit this design only if the corpus grows.
- Public deployment still needs access/usage controls and network-enforced SSRF protection. Hiding an API key alone does not protect a public paid proxy.

## Verification

Run the normal Python and frontend test commands from the root README. Tests cover date/expiry boundaries, vector reuse and invalidation, top-five retrieval, insufficient evidence, invalid embeddings/citations, provider failure, authentication, deadlines, UI states and proxy validation. Container CI sends browser-like Origin/Host headers and verifies the empty-corpus endpoint without an OpenAI key. Browser tests mock successful RAG responses on desktop and mobile.

Mocked vectors verify the pipeline, not the quality of a real embedding model. Live semantic accuracy and extraction quality have not been evaluated. Suggested manual checks, after loading a known menu, are a relevant dish question, an unrelated question, a question about an unknown price/allergen and a date with no cached menu.
