# IDX Property Search

The original application uses React, Express and MySQL for listings, filters, details, open houses and favorites. This branch adds a natural-language assistant with a FastAPI tool loop, a read-only synthetic demo, deterministic verification and an evaluation harness. **All new measurements use 53,000 generated Michigan listings and an offline rule-based provider.** No proprietary data or paid model is required.

[Browser walkthrough](docs/walkthrough.webm) · [Mobile follow-up](docs/follow-up.png) · [Architecture and API](docs/AGENT.md) · [Evaluation protocol](agent/evaluation/README.md) · [Measured results](agent/evaluation/RESULTS.md) | [Interview guide](docs/INTERVIEW.md)

![Synthetic Ann Arbor search in the local React application](docs/search.png)

## Start the synthetic application

Use Node.js 24, npm, Python 3.13 and [uv](https://docs.astral.sh/uv/). Start in this repository's root. On Windows, use `npm.cmd` if PowerShell blocks npm scripts. These commands work on a fresh checkout. Install with a clean working tree because `npm ci` replaces local dependency folders.

```sh
npm ci --prefix backend
npm ci --prefix frontend
cd frontend
node build-demo.js
cd ../agent
uv sync --frozen --python 3.13
cd ..
npm --prefix backend run seed
npm --prefix backend run demo
```

SQLite is embedded. The seed creates or replaces only the demo tables in `database/synthetic.sqlite` and builds a measured index. Stop the demo before reseeding. The Express process opens the file read-only on 127.0.0.1 port 5051. No Docker daemon, credentials, SQL imports or separate database process are needed.

In a second terminal from the repository root, run the following commands.

```sh
cd agent
uv run python -m uvicorn idx.app:app --host 127.0.0.1 --port 5052 --no-access-log
```

Open [the local assistant](http://127.0.0.1:5051/assistant). The default provider is offline. [Model settings](docs/AGENT.md#model-settings) explain how to use a locally hosted tool model. See [agent/.env.example](agent/.env.example) for all environment variables.

1. Try “Three-bedroom houses in Ann Arbor under $550,000 with two baths and a garage.”
2. Follow up with “Find me something similar but $50,000 cheaper.” Check the new maximum and retained requirements.
3. Start a new search. Try “Under $300000 but above $500000” and then “At least 40000 square feet.” The first asks for clarification. The second asks permission to change the criteria.
4. Run `uv run python -m idx.demo` from `agent` to see an injected string bedroom count fail in baseline B and recover with bounded feedback.

## Test and evaluate

Keep the synthetic Express process running. Start in the repository root. The agent tests use an in-process FastAPI test client. CI runs without a remote inference endpoint.

```sh
npm --prefix backend test -- --runInBand --coverage
npm --prefix frontend test -- --watchAll=false --runInBand --silent
npm --prefix frontend run lint
cd agent
uv run ruff check .
uv run ruff format --check .
uv run python -m pytest -q
uv run python -m evaluation.oracle
uv run python -m evaluation.run
uv run python -m evaluation.check
uv run python -m evaluation.report runs/offline.json --markdown runs/report.md
```

With both services running and Google Chrome installed, refresh the screenshots with `uv run --with playwright python tests/browser_demo.py` from `agent`. For video, first run `uv run --with playwright python -m playwright install ffmpeg`, then append `--video` to the browser test. The browser test blocks nonlocal requests.

The [paid evaluation command](agent/evaluation/README.md#explicit-paid-opt-in) requires a spending limit, explicit charge approval and configured rates. Leave it disabled for ordinary development.

| First offline comparison | Baseline A | Baseline B | Final | Ranking disabled |
|---|---:|---:|---:|---:|
| Task success | 191/200 | 191/200 | 191/200 | 165/200 |
| Exact preference order | 27/28 | 27/28 | 27/28 | 1/28 |
| p50 / p95 ms | 19.54 / 424.37 | 20.72 / 406.69 | 20.95 / 415.36 | 13.04 / 291.39 |

The offline baselines share a parser. Natural invalid-call reduction could not be estimated. See the [fault injection results and metric denominators](agent/evaluation/README.md). External review of the hand-authored labels and live LLM evaluation remain outstanding.

## Original MySQL application

The following reference describes the pre-existing application and an authorized local MySQL setup. The historical listing counts, image and API examples belong to that project. The original SQL dumps are excluded from Git and unused by the synthetic application. Keep the demo and any private data separate.

![Listings page screenshot](frontend/public/screenshot.png)


## Tech Stack

| Layer | Technology | Version |
|---|---|---|
| Frontend | React (Create React App) | 19.2.8 |
| Routing | React Router | 6.30.6 |
| Backend | Node.js + Express | 5.2.1 |
| Database | MySQL (Docker) | 8 |
| DB driver | mysql2 | 3.22.5 |
| Testing (backend) | Jest + Supertest | 30.5.1 / 7.2.2 |
| Testing (frontend) | Jest (via react-scripts) + React Testing Library | 16.3.2 |
| Maps | Google Maps Embed API | — |

**Data flow:** React (port 3000) → Express API (port 5000) → MySQL (port 3306). The frontend never talks to MySQL directly.

## Local Setup

Use a separate, authorized local environment for these legacy instructions. Skip this section for the assistant.

### Prerequisites

- [Node.js](https://nodejs.org) (LTS) and npm
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- Git

### 1. Clone and start the database

```bash
git clone <this-repo-url>
cd IDX-Property-Search-App

docker run --name idx-mysql-local \
  -e MYSQL_ROOT_PASSWORD=<your-password> \
  -e MYSQL_DATABASE=rets \
  -p 3306:3306 \
  -d mysql:8
```

Import the two provided SQL dumps (`rets_property.sql` and `rets_openhouse.sql`) into the `rets` database:

```bash
docker exec -i idx-mysql-local mysql -uroot -p<your-password> rets < database/rets_property.sql
docker exec -i idx-mysql-local mysql -uroot -p<your-password> rets < database/rets_openhouse.sql
```

Verify:

```bash
docker exec idx-mysql-local mysql -uroot -p<your-password> -e "USE rets; SHOW TABLES; SELECT COUNT(*) FROM rets_property; SELECT COUNT(*) FROM rets_openhouse;"
```

On future machine restarts, `docker start idx-mysql-local` brings the same container back up with its data intact.

### 2. Backend

```bash
cd backend
npm install
```

Create `backend/.env`:

```
PORT=5000
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=<your-password>
DB_NAME=rets
```

```bash
npm run dev
```

Confirm it's up: `curl http://localhost:5000/api/health` should return `{"status":"ok","database":"connected"}`.

### 3. Frontend

```bash
cd frontend
npm install
```

Create `frontend/.env` (optional — only needed for the map on the property detail page):

```
REACT_APP_GOOGLE_MAPS_API_KEY=<your-key>
```

To get a key: create a project at [console.cloud.google.com](https://console.cloud.google.com), enable the **Maps Embed API** under APIs & Services → Library, then create a key under APIs & Services → Credentials and restrict it to `localhost:3000` and the Maps Embed API. Without a key, the app still runs fine — the map section just shows a fallback message.

```bash
npm start
```

The app opens at `http://localhost:3000`.

### Running tests

```bash
npm --prefix backend run seed       # Synthetic SQLite integration fixtures
npm --prefix backend test           # Mocked pool and SQLite integration tests
npm --prefix frontend test          # Jest + React Testing Library
npm --prefix frontend run lint      # ESLint
```

## API Reference

All endpoints are mounted under `/api`. All responses are JSON.

### `GET /api/health`

Database connectivity check.

**200 OK**
```json
{ "status": "ok", "database": "connected" }
```
**500** if the database is unreachable.

### `GET /api/properties/filters`

Returns the synthetic flag, city and ZIP pairs, accepted status and type values, numeric filters, sort columns and ranking options.

### `GET /api/properties`

Paginated, filtered, sortable property search.

| Query param | Type | Notes |
|---|---|---|
| `city` | string | Case/whitespace-insensitive exact match |
| `zipcode` | string | Exact US ZIP or ZIP+4 |
| `minPrice`, `maxPrice` | number | Inclusive range |
| `beds` | integer | Minimum (`>=`) |
| `baths` | number | Minimum (`>=`) |
| `propertyType`, `excludeType` | string | House, Condo or Townhouse |
| `status` | string | Active, Pending or Closed |
| `minSqft`, `maxSqft` | integer | Inclusive range, 1 to 1,000,000 |
| `minYear`, `maxYear` | integer | Inclusive built year, 1000 to 2100 |
| `garage` | boolean | true or false |
| `preferCity`, `prefer` | string | Exact city boost, then comma-separated newer, larger, lot, cheaper or garage |
| `sortBy` | string | One of `YearBuilt`, `L_SystemPrice`, `ListingContractDate`, `LM_Int2_3`, `L_Keyword2` |
| `sortOrder` | string | `ASC` or `DESC` (default `ASC`) |
| `limit` | integer | 1–100, default 20 |
| `offset` | integer | ≥ 0, default 0, maximum 10,000,000 |

**Example**
```
GET /api/properties?city=Portland&minPrice=300000&beds=3&sortBy=L_SystemPrice&sortOrder=DESC&limit=20&offset=0
```

**200 OK**
```json
{
  "total": 87,
  "limit": 20,
  "offset": 0,
  "results": [
    {
      "L_ListingID": "1174722031",
      "L_Address": "1101 Bel Air Place",
      "L_City": "Los Angeles",
      "L_State": "CA",
      "L_Zip": "90077",
      "L_SystemPrice": 34850000,
      "L_Keyword2": 5,
      "LM_Dec_3": "17.0",
      "LM_Int2_3": 24920,
      "L_Photos": "[\"https://...\", \"https://...\"]",
      "LMD_MP_Latitude": "34.093612000000000",
      "LMD_MP_Longitude": "-118.444331000000000"
    }
  ]
}
```

Unknown or repeated filters and invalid values return **400 Bad Request**. The listing ID breaks sort ties. An explicit sort takes priority over preferences.
```json
{"code":"invalid_request","error":"Invalid sortBy"}
```

### `GET /api/properties/:id`

Full detail for a single property.

**200 OK** — the property object (adds `L_Remarks`, `YearBuilt`, `LotSizeAcres` to the fields above).
**400** for a malformed or oversized id. **404** if the id doesn't exist.

### `GET /api/properties/:id/openhouses`

Open house events for a property, ordered by date and start time.

**200 OK**
```json
[
  {
    "L_ListingID": "1174722031",
    "OpenHouseDate": "2026-03-14",
    "OH_StartTime": "13:00:00",
    "OH_EndTime": "16:00:00",
    "all_data": "{\"OpenHouseRemarks\":\"Bring an offer!\", ...}"
  }
]
```
Returns `[]` (not an error) when there are none. **404** if the property itself doesn't exist. **400** for a malformed id.

## Database Schema

Two tables, imported from the provided SQL dumps. Column names follow an older RETS convention, not standard MLS/RESO field names.

### `rets_property`

Property listings (~53,000 rows).

| Column | Meaning |
|---|---|
| `L_ListingID` | Primary listing identifier (used in URLs and as the FK from `rets_openhouse`) |
| `L_Address`, `L_City`, `L_State`, `L_Zip` | Address |
| `L_SystemPrice` | List price |
| `L_Keyword2` | Bedrooms |
| `LM_Dec_3` | Bathrooms |
| `LM_Int2_3` | Square footage |
| `L_Photos` | JSON array of photo URLs (stored as text — not always valid JSON) |
| `LMD_MP_Latitude`, `LMD_MP_Longitude` | Coordinates (sometimes missing or `0`) |
| `L_Remarks` | Listing description |
| `YearBuilt`, `LotSizeAcres` | Additional detail-page fields |
| `L_Type_`, `GarageYN`, `StandardStatus` | Property type, garage flag and normalized listing status. Check real feed vocabularies separately. |
| `ListingContractDate` | Date listed (used for the "Newest Listed" sort) |

### `rets_openhouse`

Open house events, one-to-many with `rets_property` via `L_ListingID`.

| Column | Meaning |
|---|---|
| `L_ListingID` | Foreign key to `rets_property` |
| `OpenHouseDate`, `OH_StartTime`, `OH_EndTime` | When |
| `all_data` | JSON blob containing `OpenHouseRemarks` and other fields — parsed on the frontend, not the API |

**Indexes:** see [`backend/src/db/indexes.sql`](backend/src/db/indexes.sql) for the full list and [`backend/docs/PERFORMANCE.md`](backend/docs/PERFORMANCE.md) for the `EXPLAIN` analysis behind them.

## Known Issues in the original MySQL setup

- The city filter's `LOWER(TRIM(L_City))` comparison (needed because the source data has inconsistent casing) prevents MySQL from using the city index — documented in [`backend/docs/PERFORMANCE.md`](backend/docs/PERFORMANCE.md), not yet fixed.
- Image URLs (especially for sold/off-market listings) can expire over time, since they point to an external media host.
- Some listings have `null`/`0` coordinates (map hidden), `null` beds/baths (shown as "unavailable"), or missing photos (placeholder shown) — handled defensively throughout, but the underlying data just doesn't have that information.

## Future Improvements

- Deploy the app (see the project guide's Appendix B for a suggested Render/PlanetScale/Vercel path).
- An open house calendar view across all properties.
- A normalized/generated column for city name to make that filter index-friendly without changing the API contract.
