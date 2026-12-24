# Agent design and operating limits

## Boundaries

```mermaid
flowchart LR
  R[React assistant] -->|POST /api/agent| E[Express demo on 5051]
  E -->|fixed loopback proxy| F[FastAPI on 5052]
  F --> S[Expiring session state]
  F --> L[Bounded tool loop]
  L <-->|schema and feedback| P[Offline rules or local tool model]
  L -->|allowlisted GET via HTTPX| E
  E --> Q[Existing RETS routes and validated SQL builder]
  Q --> D[(Read-only synthetic SQLite)]
  L --> V[Verify each row and rank]
  V --> F
  B[Evaluation runner] --> L
  B --> O[Independent SQL reference]
  O --> D
```

The original React listings, detail, open house and favorites routes remain available. The original MySQL pool still serves the ordinary Express entry point. The new demo entry point ignores backend dotenv, binds loopback and opens a fixed SQLite file read-only. Only the seed and profiling setup write that file. Node 24 includes the SQLite module. The synchronous driver is for local reproducibility and blocks the event loop during each query. The agent and CI use only synthetic records.

The app has no pre-existing end-user authentication layer. The demo adds neither a production endpoint for the agent nor a way to select a database or URL from model output. A random per-session bearer token lives in React memory. A fresh page starts a new conversation. FastAPI rejects unknown tokens, simultaneous requests for the same session and excess capacity. Sessions expire after 30 idle minutes, with lazy cleanup and a cap of 1,000. Keep a single worker. Multiple workers would require a shared store, authenticated user binding, concurrency controls and per-user rate limits.

## Repository map

| Path | Responsibility |
|---|---|
| `backend/src/routes/properties.js` and `search.js` | Existing API, validated expressions, deterministic order and catalog |
| `backend/scripts/` | Synthetic generation, measured index and query profiler |
| `backend/src/demo*.js` and `db/demo.js` | Loopback demo, UI, read-only driver |
| `agent/idx/app.py` | HTTP validation, session ownership and lifecycle |
| `agent/idx/schema.py` and `policy.py` | Typed calls, conflicts, explicit edits and geography |
| `agent/idx/offline.py` and `provider.py` | Development rules and Chat Completions adapters |
| `agent/idx/engine.py`, `backend.py`, `verify.py` | Limits, recovery, data access, evidence and ordering |
| `agent/evaluation/` | Labeled scenarios, independent SQL reference, metrics and CI checks |
| `frontend/src/pages/AssistantPage.js` | Natural-language input, retained filters and detail links |

## HTTP contract

Use `http://127.0.0.1:5051` for the browser and API. Direct FastAPI schema documentation is at `http://127.0.0.1:5052/docs`. POST one JSON field named `message` to `/api/agent`. It must contain non-whitespace text and at most 1,000 characters. Omit `X-Session` on the first request, copy the response header to continue, or omit it again to reset. Do not log this token.

```powershell
$uri = "http://127.0.0.1:5051/api/agent"
$first = Invoke-WebRequest -UseBasicParsing -Uri $uri -Method Post -ContentType application/json -Body '{"message":"Three-bedroom houses in Ann Arbor under $550000 with two baths and a garage"}'
$first.Content | ConvertFrom-Json
Invoke-RestMethod -Uri $uri -Method Post -ContentType application/json -Headers @{"X-Session"=$first.Headers["X-Session"]} -Body '{"message":"Try $50,000 cheaper"}'
```

The first response includes these fields, abbreviated to the first match and selected facts.

```json
{
  "action": "results",
  "synthetic": true,
  "total": 1415,
  "results": [{
    "property": {"L_ListingID":"SYN000017","L_SystemPrice":372000,"YearBuilt":1973},
    "matched": {"city":"Ann Arbor","beds":3,"baths":2,"garage":1,"propertyType":"House","maxPrice":372000},
    "preferences": {}
  }]
}
```

`matched` holds actual attribute values for each predicate. `state.hard` contains requested bounds. The price cap starts at 549999 and becomes 499999. `total` counts backend matches before verification. Up to five verified results are returned. `unverified` identifies assumptions such as backyard size and distance. Ask for a specific synthetic ID to retrieve details, or ask which cities are available to inspect the catalog.

| Response | Meaning |
|---|---|
| HTTP 200 with `results`, `filters` or `details` | Grounded result or catalog |
| HTTP 200 with `empty` | Valid zero, state retained for explicit edits |
| HTTP 200 with `clarify` | See `reason` for ambiguity, unsupported criteria, contradiction, missing budget or location |
| HTTP 200 with `error` or `not_found` | Execution failed or explicit listing absent, previous state retained |
| 401, 409, 422, 429 | Unknown session, concurrent turn, invalid input or capacity |
| 503 from Express | Agent unavailable |

## Decisions

1. The provider selects search, details, inventory or clarification through typed JSON. Inventory may be a terminal response or an observation before search. A validation failure returns a field path and type code to the provider. A repeated identical proposal stops the loop. A provider never receives listing remarks, result text or an SQL tool. Free-form model answers do not supply property IDs. Details require an ID in the request and an exact API match.
2. The agent merges a patch into the last accepted state. It checks changed fields and explicit removal cues, validates city and ZIP against inventory, and tests inclusive ranges before executing. Bedrooms and bathrooms are minima. Strict price and year boundaries become whole-unit inclusive bounds. There is no implicit active status. An out-of-catalog city asks for clarification. A supported search with no matches asks before relaxing anything.
3. The backend applies soft priorities to the entire matching set before pagination. Exact preferred city comes first, then lexicographic preferences, then ascending listing ID. Higher build year, area, garage availability and acreage rank first. Lower price ranks first. Unknown numeric values rank last for descending soft attributes. The verifier checks every returned row independently using typed facts and comparison operators. It discards mismatches and duplicate IDs, reorders the survivors, and may read another ten-row page if fewer than five survive. All rejected rows yield an error. No model can unilaterally relax a zero-result query. Lot area is only a proxy for yard size, and city is only a proxy for proximity. No embeddings are used.
4. Defaults per turn are three provider proposals, five backend attempts including pagination and retries, and a 15-second deadline. The ceilings are five, ten and 120 seconds. The backend has a three-second client timeout. Transport failures, 408, 429 and selected 5xx responses may get two retries after 50 and 100 ms. Other failures fail closed. Provider transport errors return a fallback. Each request records a random ID, version, mode, tool events, HTTP statuses and times, counts, error codes, tokens, estimated spend and latency. Express logs route templates instead of query strings. Neither logger records raw buyer text, session tokens or listings.
5. Filters target listing attributes. The application does not offer demographic search, protected-trait inference, school rankings or neighborhood steering. An input guard and the model instructions decline common requests in those categories. Review the [DOJ Fair Housing Act overview](https://www.justice.gov/crt/fair-housing-act-1) and local rules before any real use. Keyword checks can miss indirect requests and overblock benign descriptions. No legal or compliance review has been performed.

## Model settings

The UI uses `IDX_PROVIDER=offline` by default. To use an **already running, unmetered local** Chat Completions server with tool calling, set these variables before starting FastAPI. Replace the model identifier with the one served locally.

```powershell
$env:IDX_PROVIDER="local"
$env:IDX_LOCAL_PORT="8080"
$env:IDX_MODEL="your-local-tool-model"
uv run python -m uvicorn idx.app:app --host 127.0.0.1 --port 5052 --no-access-log
```

The adapter pins the host to 127.0.0.1 and uses `/v1/chat/completions`. Do not point it at a relay. Reset `IDX_PROVIDER` to `offline` for tests. The optional paid adapter is restricted to explicitly invoked evaluation. Both protocols were tested with mock HTTP transports. Live inference has not been validated.

## Limitations

- The offline parser covers a limited grammar. It can misinterpret conflicting categorical requests, compound units and priority ordering. A valid structured request can omit part of the buyer's intent. The verifier proves consistency with the extracted request only. Inspect the displayed filters.
- Location matching is limited to ten synthetic Michigan cities, one ZIP each. No radius, parcel geometry, commute, actual backyard size, photo inference or live MLS availability is represented. The synthetic addresses are invented. The UI's standard detail links open synthetic rows on the demo server.
- The catalog and verification types assume normalized synthetic fields. Confirm the local feed's type/status codes, decimal encodings, missing values, authorization and data-sharing policy before any future integration. No new index was applied to MySQL.
- Offset pagination preserves existing clients. Deep offsets, synchronous SQLite, the two-query count/page design, and full scans for some non-city searches limit throughput. Keyset pagination and a consistent read snapshot would be candidates for a changing production dataset.
