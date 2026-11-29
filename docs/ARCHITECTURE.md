# Architecture (owner of system design)

Principles: rules before AI; measured before modelled; one code path for both modes; fail to cached, labelled data; only derived AI context leaves the device.

```mermaid
flowchart LR
  B[React SPA] -->|/api/v1| F[FastAPI]
  F --> R[Rules engine]
  F --> Q[AQI service]
  F --> A[AI gateway]
  F --> D[(SQLite)]
  Q --> C[CPCB]
  Q --> O[Open-Meteo]
  A --> G[Gemini]
  A --> K[Groq]
```

## Execution modes
| | Local (persistent) | Hosted demo (temporary) |
|---|---|---|
| Runs on | localhost:8000 | Cloud Run asia-south1, max 1 instance |
| SQLite | `data/purvai.db`, survives restarts | `/tmp/purvai.db` in memory, lost on restart |
| Households | One | One per browser (UUID in localStorage) |
| Retention | Until deleted | 24 h or restart |
| DB backup | Yes | Disabled; JSON export allowed |
This is option A plus a temporary option B. Option C (browser storage) is rejected because it needs a second storage path. SQLite-WASM/OPFS not verified. Litestream unnecessary for MVP.

## Modules
Backend: `api`, `providers`, `aqi`, `rules`, `ai`, `impact`, `reports`, `db`. Routers call services; services never import routers. Frontend: feature folders today, plan, ask, home-air, impact, reports, settings; TanStack Query; CSS-variable themes.

## AQI pipeline
```mermaid
flowchart TD
  L[lat, lon] --> S{CPCB station within 10 km, fresh?}
  S -- yes --> M[Measured]
  S -- no --> MO[Modelled: Open-Meteo CAMS]
  M --> N[Normalise, sub-indices]
  MO --> N
  N --> V{3+ pollutants incl. PM2.5 or PM10?}
  V -- no --> E[Estimated or unavailable]
  V -- yes --> AQ[AQI = max sub-index]
  AQ --> ST{Over 2 h old?} --> BAN[Stale banner]
```
Sub-index I = ((Ihi - Ilo) / (Bhi - Blo)) x (C - Blo) + Ilo, rounded to the nearest integer. Before band lookup, truncate concentrations to the table's precision: whole numbers for PM2.5, PM10, NO2, O3, and SO2; one decimal place for CO (mg/m³). Any pollutant in the unbounded Severe band yields sub-index `401` and sets `aqi_is_floor: true` ("401+" in UI). With PM2.5 or PM10 present but fewer than 3 pollutants, compute AQI and label `source_label: "Estimated"`; with neither PM2.5 nor PM10, that source yields no AQI. Purvai supports locations within India (lat 6 to 38, lon 68 to 98; else 422 `UNSUPPORTED_REGION`). Averaging: 24 h for PM, NO2, SO2; 8 h for CO, O3. Real-time windows are shorter, so `indicative: true`.

| Band | AQI | PM2.5 | PM10 | NO2 | O3 8h | CO mg/m³ 8h | SO2 |
|---|---|---|---|---|---|---|---|
| Good | 0-50 | 0-30 | 0-50 | 0-40 | 0-50 | 0-1.0 | 0-40 |
| Satisfactory | 51-100 | 31-60 | 51-100 | 41-80 | 51-100 | 1.1-2.0 | 41-80 |
| Moderate | 101-200 | 61-90 | 101-250 | 81-180 | 101-168 | 2.1-10 | 81-380 |
| Poor | 201-300 | 91-120 | 251-350 | 181-280 | 169-208 | 10.1-17 | 381-800 |
| Very Poor | 301-400 | 121-250 | 351-430 | 281-400 | 209-748 | 17.1-34 | 801-1600 |
| Severe | 401-500 | 250+ | 430+ | 400+ | 748+ | 34+ | 1600+ |
PM rows are baseline-verified. Gas rows come from the CPCB 2014 NAQI table and were not re-fetched; re-check in Phase 2. US EPA (2024 PM2.5 Good 0-9.0) is for outside India only. Never mix or convert scales. WHO 2021 reference lines: PM2.5 15 (24 h), 5 (annual); PM10 45, 15.

## Rules engine
| Category | General | Sensitive (child, over 65, heart or lung) |
|---|---|---|
| Good / Satisfactory | Normal | Normal; watch symptoms at Satisfactory |
| Moderate | Reduce long exertion | Limit prolonged outdoor exertion |
| Poor | Exercise indoors; windows closed at peaks | Mostly indoors; mask outdoors |
| Very Poor | No outdoor exercise; N95 outdoors | Stay indoors; purifier on |
| Severe | Avoid going out | Stay indoors; doctor if symptoms |
Sensitive members escalate one level earlier (capped at Severe). Outdoor workers get `mask_and_breaks` from Poor. Household verdict = strictest member. GRAP from `config/grap.json` `{region, stage, order_date, source_url, cities}`, edited by hand; included when either the chosen CPCB station's city or the primary household location's `city`, `admin2`, or `admin1` matches `cities` (case-insensitive; never inferred from AQI; invalid file logs an error and yields `grap: null`). Stages: I 201-300, II 301-400, III 401-450, IV above 450.

Daily Protection Plan periods use IST (`Asia/Kolkata`) windows: `morning` (06:00–12:00), `afternoon` (12:00–17:00), `evening` (17:00–21:00), and `night` (21:00–06:00 next day). Each period uses the worst-hour AQI within its window (`today` overrides the current active period when live `/air` AQI is worse) and runs the deterministic rules engine (`generated_by: "rules"`).

For automated E2E tests without external network calls, `PURVAI_FAKE_PROVIDERS=true` switches providers to recorded JSON fixtures (`cpcb_noida_synthetic.json`, `open_meteo_noida.json`, `open_meteo_forecast_noida.json`, `geocoding_noida.json`) in `local` mode only; enabling it in `demo` mode refuses startup.

Action catalogue and deterministic mapping (order: sensitive actions when any of `child_u12`, `adult_65p`, `heart_lung` is present, then `mask_and_breaks` for `outdoor_worker` at Poor or worse, then general actions; deduplicated, `SUPERSEDES = {"stay_indoors": ["no_outdoor_exercise"]}` applied, and capped at 3; `headline` joins the first two texts):

| Category | General `action_id`s | Sensitive `action_id`s |
|---|---|---|
| Good | `normal_activity` | `normal_activity` |
| Satisfactory | `normal_activity` | `normal_activity`, `watch_symptoms` |
| Moderate | `reduce_long_exertion` | `limit_outdoor_exertion` |
| Poor | `exercise_indoors`, `windows_closed_peaks` | `mostly_indoors`, `mask_outdoors` |
| Very Poor | `no_outdoor_exercise`, `n95_if_out` | `stay_indoors`, `purifier_on` |
| Severe | `avoid_going_out` | `stay_indoors`, `doctor_if_symptoms` |

Catalogue texts: `normal_activity` ("Normal outdoor activity is fine."), `watch_symptoms` ("Sensitive members: watch for symptoms."), `reduce_long_exertion` ("Cut down long, hard outdoor exercise."), `limit_outdoor_exertion` ("Sensitive members: limit long outdoor exertion."), `exercise_indoors` ("Move exercise indoors."), `windows_closed_peaks` ("Keep windows closed at peak hours."), `mostly_indoors` ("Sensitive members: stay mostly indoors."), `mask_outdoors` ("Sensitive members: wear a well-fitted mask outdoors."), `no_outdoor_exercise` ("Avoid outdoor exercise."), `n95_if_out` ("Wear a well-fitted N95 if you go out."), `stay_indoors` ("Stay indoors today."), `purifier_on` ("Run the purifier."), `avoid_going_out` ("Avoid going out."), `doctor_if_symptoms` ("If symptoms appear, contact a doctor."), `mask_and_breaks` ("Outdoor work: wear a well-fitted mask and take indoor breaks.").

## Recommendation and AI pipeline
Rules pick action IDs from a fixed catalogue. AI may only reword them and explain. Gateway flow: skip AI when `settings.ai_enabled` is false or no provider keys exist; otherwise call primary (`GeminiProvider`, timeout `AI_TIMEOUT_S`), validate schema (`extra="forbid"`) + guard (`ai/guard.py`), fall back once to `GroqProvider` (treating `400` including `json_validate_failed` and `429` as failure), and fall back to deterministic rule-catalogue templates (`generated_by: "template"`, note `"AI unavailable, showing standard advice"`). Replies enforce `needs_doctor_note` server-side for respiratory/chest symptoms. `forecast_trend` compares current AQI category against the worst category across the next 6 forecast hours (`worsening`, `improving`, or `steady`). Stored AI plan wording is reused for 30 minutes when period levels and rule action IDs match unless `"rebuild": true` is requested.

## Caching, errors, offline
Failure order for `/air`: (1) fresh CPCB station within 10 km and `<= 2 h` old; (2) Open-Meteo current at requested coordinates; (3) most recent cached observation for that rounded location (`served_from_cache: true`, `stale` from age); (4) 502 `PROVIDER_UNAVAILABLE`. CPCB station list and Open-Meteo (per lat/lon rounded to 2 decimals) are cached in SQLite for 30 min; observations older than 8 days are purged on startup and daily. After a CPCB timeout or error, an in-memory `CpcbCircuitBreaker` skips CPCB for 15 minutes and routes directly to Open-Meteo before probing again (`half_open` after 15 minutes). `/chat`, `/plan`, and `/home-air/tips` reuse any fresh 30-min cached `/air` observation without refetching while fresh. Offline shows the cached view with "Offline, data from HH:MM". Error format: [API.md](API.md#errors).

## Deployment
Multi-stage `Dockerfile`: Node 22 builds `frontend/dist`; Python 3.12-slim serves API and static files under a non-root user with `--workers 1 --proxy-headers --forwarded-allow-ips='*'`. Render free (`render.yaml`, `PURVAI_MODE=demo`, `TRUST_PROXY_HEADERS=true`) is the primary demo host because Cloud Run billing was unavailable (`OR_BACR2_59`); Cloud Run stays an option with the same image (`--max-instances=1 --region=asia-south1`).

## Extensibility
New AI providers implement `LLMProvider`. Auth maps users to `household_id`. A desktop package can bundle local mode.
