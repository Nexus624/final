# AGRI INTELLIGENCE

**SMART AGRICULTURE. SMARTER DECISIONS.**
Agricultural Supply-Demand Mismatch & Price Volatility Prediction Engine · HackIgnite 1.0 · PS02

A decision-support platform that helps farmers, traders and FPOs decide **where and when to sell**:
it ingests historical market records, forecasts prices with measured accuracy, detects surplus and
shortage, ranks markets by **net revenue after transport**, and runs what-if scenarios. Observed,
forecast, simulated and synthetic values are always labelled.

Scope: **Tomato, Onion** × **Hubballi, Bengaluru, Belagavi** markets (plus 7 nearby towns as selling
origins). Units: **₹ / quintal**, **quintals**. Interface in **English and ಕನ್ನಡ**, with a simple
**Farmer view** and an **Advanced view**.

---

## Features (all backed by real backend logic)

| # | Feature | What it does | Where |
|---|---------|--------------|-------|
| 1 | Historical data ingestion & normalisation | CSV upload → **preview before import** → row-level error report (line, column, problem) → import. Detects units from headers (kg / tonne → quintal), removes exact duplicates, rejects or keeps-first conflicting duplicates (your choice), optional interpolation of short gaps (flagged as *filled*), outlier warnings that never change data. Dataset history, activate/delete, **cleaned-CSV download**. Invalid data is never silently modified. | Data Management |
| 2 | Price forecasting | Five methods (last price baseline, same-day-last-week, 7-day average, ARIMA, Random Forest) are **backtested on held-out dates** (rolling origin); the lowest-MAE method is used. Shows history + forecast + 80 % range, MAE / RMSE / MAPE vs the naive baseline, a plain-language explanation and limitations. 7 or 14 days; compares all 3 markets. | Price Prediction, Advanced Analytics |
| 3 | Supply-demand mismatch | Arrivals vs demand (your configured demand, else normal arrivals for the same season last year). Alerts: **excess supply, price-crash risk, wastage risk (shelf life × storage), shortage**, each with severity, explanation and the rule that fired. Thresholds are editable. | Supply & Demand, Alerts |
| 4 | Net-revenue recommendation | `Net = expected price × quantity − transport cost per quintal × quantity`. Ranks markets by net, never by price alone; explains why, flags close calls (overlapping ranges) and quantities large vs daily arrivals. | Best Market, Home |
| 5 | What-if simulation | Change arrivals %, demand %, storage %, transport cost %; one-click **+30 % arrivals** and **+20 % demand**. Shows original vs simulated prices, imbalance, alerts and whether the best market changes. Price response uses elasticity estimated from the data (or a labelled assumption). Everything marked **SIMULATED**. | What-if |

Also: Market Prices (history, arrivals, latest records), Reports (print / PDF, CSV), Advanced Analytics
(volatility, seasonality, price-vs-arrival scatter, model comparison, regional market map), Settings
(all assumptions are stored server-side and used by every calculation), My Crops (saved on the device).

**Not implemented (optional items):** live Agmarknet / eNAM connection (use the CSV workflow instead),
weather / rainfall indicators, a redistribution planner. Nothing in the UI pretends otherwise.

---

## Architecture

```
React 19 + TS (Vite)  ──Axios──▶  FastAPI  ──▶  services (pandas, statsmodels, scikit-learn)
                                     │
                                     ▼
                     SQLAlchemy  ──▶  Supabase Postgres (DATABASE_URL)  or local SQLite (default)
```

* One database, chosen by `DATABASE_URL`. Tables (`datasets`, `observations`, `app_settings`) are
  created on start-up; the equivalent SQL for Supabase is in [docs/supabase_schema.sql](docs/supabase_schema.sql).
* The browser never talks to the database and never sees a secret.
* Errors use one envelope: `{"error": {"code", "message", "details?"}}`; the UI translates the code.

### API (prefix `/api/v1`)

`GET /health` · `GET /catalog` · `GET /datasets` · `GET /datasets/template.csv` · `POST /datasets/preview` ·
`POST /datasets` · `POST /datasets/synthetic` · `GET|DELETE /datasets/{id}` · `POST /datasets/{id}/activate` ·
`GET /datasets/{id}/cleaned.csv` · `GET /markets/prices` · `GET /markets/history` · `GET /forecasts` ·
`GET /forecasts/compare` · `GET /intelligence` · `POST /recommendations` · `POST /simulations` ·
`GET /analytics` · `GET /reports/summary(.csv)` · `GET|PUT|DELETE /settings`. Interactive docs at `/docs`.

### Repository layout

```
backend/app/
  core/        config (env), catalog (crops, markets, coordinates), errors, logging
  db/          SQLAlchemy models + session
  services/    ingestion, datasets (+ synthetic generator), forecasting, supply_demand,
               engine (recommendation, simulation, analytics), settings_service, health
  api/routes/  health, datasets, analytics, reports
backend/tests/ pytest (ingestion, forecasting, rules, API, health)
frontend/src/
  pages/       one page per navigation entry (12)
  components/  ui primitives, layout, common (DataGate, AlertCard, pickers…), charts
  context/     ModeContext (farmer/advanced), DatasetContext (active dataset)
  lib/api.ts   the single API client;  locales/en.json, kn.json (identical keys, tested)
design/generate_assets.py   generates the logo, favicon and illustrations
```

---

## Running locally

Prerequisites: **Node 20.19+ / 22.12+** and **Python 3.12+**. On Windows you can double-click
`start-windows.bat`; on macOS/Linux run `./start-mac-linux.sh`. Manually:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open http://localhost:5173. With an empty database the app offers **Upload CSV** or **Load demo data**
(clearly labelled *SYNTHETIC DEMO DATA*, never presented as real prices).

### Using Supabase

Set `DATABASE_URL` in `backend/.env` to the Postgres connection string from Supabase
(Project → Connect → *Session pooler*), e.g.
`postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres`.
It contains the database password: keep it in the backend environment only.

### Live Agmarknet prices (data.gov.in)

1. On Windows, copy the key on data.gov.in (Ctrl+C), then double-click **`set-api-key.bat`** in
   the project folder and press Enter: it reads the key from the clipboard (or lets you type or
   right-click paste it), writes it into `backend/.env` and runs the connection check. Or edit `backend/.env`
   yourself (this file is in `.gitignore`; never commit it): `DATA_GOV_IN_API_KEY=your-key`.
   Restart `start-windows.bat` afterwards — the server reads `.env` only when it starts.
2. Test the connection without saving anything:
   `cd backend` then `.venv\Scripts\python scripts\check_ogd.py` (Windows) or `python scripts/check_ogd.py`.
   It prints the real HTTP status, data.gov.in's own error message if there is one, the returned
   fields, sample records and how they map to the app's fields. The key is never printed.
3. Start the app, open **Data Sources** and press **Refresh now**. Records are stored without
   duplicates; the page shows the connection status, stored record count and last refresh time.

data.gov.in may refuse connections from servers outside India, so run the check and the refresh
from a computer in India.

### Tests

```bash
cd backend && pytest && ruff check . && ruff format --check .
cd frontend && npm test && npm run lint && npm run build
```

Backend tests run on a temporary SQLite file; set `TEST_DATABASE_URL` to a Postgres URL to run them
against Postgres too. Frontend page tests use JSON responses captured from the real backend on synthetic
data (`frontend/src/test/fixtures/`).

---

## Environment variables

| Where | Variable | Purpose |
|-------|----------|---------|
| backend | `DATABASE_URL` | **Secret.** Supabase Postgres connection string; default local SQLite file |
| backend | `APP_ENV`, `LOG_LEVEL` | Environment name, log level |
| backend | `DATA_GOV_IN_API_KEY` | **Secret.** data.gov.in API key for live Agmarknet prices |
| backend | `MARKET_SYNC_INTERVAL_MINUTES` | Automatic refresh interval (0 = off) |
| backend | `CORS_ORIGINS` | Comma-separated browser origins allowed to call the API |
| backend | `MIN_HISTORY_DAYS`, `BACKTEST_WINDOWS` | Forecast settings |
| frontend | `VITE_API_BASE_URL` | Backend URL including `/api/v1` (public) |

## Deployment

* **Backend → Render:** Blueprint from `render.yaml`; set `CORS_ORIGINS` and `DATABASE_URL` in the dashboard.
* **Frontend → Vercel:** root directory `frontend`; set `VITE_API_BASE_URL=https://<service>.onrender.com/api/v1`.

---

## Data-integrity rules

1. Every dataset records its type (**observed** or **synthetic**), source note, file name and date range; the
   active dataset is shown above every analysis. Synthetic data is labelled on every page, card, CSV and report.
2. Invalid rows are rejected with a reason, never silently fixed. Filled values are flagged and only created
   when you choose that option.
3. Forecasts are estimates with ranges; accuracy is measured on held-out dates and compared to the naive
   baseline. Too little history returns `insufficient_history` instead of a number.
4. No live prices are invented. Simulated results are labelled **SIMULATED**.
5. Model limitations: future arrivals are assumed to stay at recent levels; transport cost is an estimate
   from straight-line distance × a road factor; demand defaults to normal arrivals when not configured.

---

## Troubleshooting (Windows)

* **"An Application Control policy has blocked this file"** — Windows *Smart App Control* blocks some
  compiled Python files. The launcher handles this: SQLAlchemy runs in its pure-Python mode, and if
  scikit-learn or statsmodels are blocked, the Random Forest / ARIMA methods are skipped (shown as
  unavailable, with a note under the prediction) while every other feature keeps working.
  `backend\check_install.py` lists exactly which library is blocked.
* **"Server offline"** — look at the window *AGRI INTELLIGENCE - API :8000*; the website reconnects by
  itself once the backend is running.
