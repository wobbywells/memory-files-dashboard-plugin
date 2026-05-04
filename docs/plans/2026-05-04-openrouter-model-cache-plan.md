# OpenRouter Filtered Models Cache + Dashboard Integration Plan

> For Hermes: Use subagent-driven-development skill to implement this plan task-by-task.

Goal: Add a plugin feature that fetches user-filtered OpenRouter models, applies plugin-side filtering, saves results to disk (JSON and optional MD), and refreshes only once per 24 hours unless manually forced.

Architecture:
- Backend-only source of truth in `dashboard/plugin_api.py`.
- Cache file persisted under Hermes home (plugin data dir).
- Dashboard UI reads from backend endpoint, never calls OpenRouter directly.
- A 24-hour TTL gate controls refresh; stale cache triggers one fetch, fresh cache serves immediately.

Tech Stack:
- FastAPI router (existing plugin backend)
- Python stdlib (`json`, `time`, `pathlib`, `datetime`)
- `requests` (or `urllib` fallback if needed)
- Existing vanilla JS dashboard bundle (`dashboard/dist/index.js`)

---

## Requirements to lock before coding

1) OpenRouter endpoint:
- Use `GET https://openrouter.ai/api/v1/models/user` (single slash before `models`).

2) Auth:
- Header: `Authorization: Bearer <OPENROUTER_API_KEY>`
- Read token from env var in backend process (`OPENROUTER_API_KEY`).

3) Refresh policy:
- Auto-refresh only if cache age >= 24h.
- If cache age < 24h, return cached results with metadata.
- Manual override endpoint supports force refresh.

4) Output files:
- JSON cache file (authoritative)
- Optional markdown summary file generated from JSON

5) Plugin scope:
- Keep existing memory-file editor functionality untouched.
- Add a new models section in the same dashboard tab.

---

## Task 1: Add cache config/constants to backend

Objective: Define stable paths, TTL, and helper constants.

Files:
- Modify: `dashboard/plugin_api.py`

Step 1: Add constants near top of file
- `CACHE_TTL_SECONDS = 24 * 60 * 60`
- `PLUGIN_DATA_DIR = Path(get_hermes_home()) / "plugins" / "memory-files"`
- `MODELS_JSON_PATH = PLUGIN_DATA_DIR / "openrouter_models.filtered.json"`
- `MODELS_MD_PATH = PLUGIN_DATA_DIR / "openrouter_models.filtered.md"`

Step 2: Add helper to ensure directories exist.

Step 3: Commit
- `git add dashboard/plugin_api.py`
- `git commit -m "feat: add model cache constants and paths"`

---

## Task 2: Add OpenRouter fetch + normalization layer

Objective: Fetch `/models/user` and normalize into compact records.

Files:
- Modify: `dashboard/plugin_api.py`

Step 1: Add fetch helper
- `def _fetch_openrouter_models_user() -> dict:`
- Reads `OPENROUTER_API_KEY`
- Raises HTTP 500 with clear message if missing
- Calls API with timeout (e.g., 20s)
- Validates response has `data` list

Step 2: Add normalize helper
- `def _normalize_model(m: dict) -> dict:`
- Keep fields needed by UI + file:
  - `id`, `name`, `context_length`, `pricing.prompt`, `pricing.completion`
  - `architecture.input_modalities`, `architecture.output_modalities`
  - `supported_parameters`, `top_provider.max_completion_tokens`

Step 3: Add commit
- `git add dashboard/plugin_api.py`
- `git commit -m "feat: add OpenRouter models fetch and normalization"`

---

## Task 3: Add plugin-side filter policy

Objective: Apply deterministic filter on top of OpenRouter user-filtered list.

Files:
- Modify: `dashboard/plugin_api.py`

Filter v1 (explicit and simple):
- Include only models that:
  1. support text input (`"text" in architecture.input_modalities`)
  2. support text output (`"text" in architecture.output_modalities`)
  3. expose context length >= 32000
  4. have both prompt+completion pricing fields present

Step 1: Implement:
- `def _apply_filters(models: list[dict]) -> list[dict]:`

Step 2: Sort output deterministically:
- by `id` ascending (or by prompt price ascending, then id)

Step 3: Commit
- `git add dashboard/plugin_api.py`
- `git commit -m "feat: add deterministic model filtering policy"`

---

## Task 4: Add cache read/write + TTL logic

Objective: Write filtered output and enforce 24-hour refresh window.

Files:
- Modify: `dashboard/plugin_api.py`

Step 1: Cache schema
- Save JSON object:
  - `generated_at` (unix seconds)
  - `generated_at_iso`
  - `ttl_seconds`
  - `source` (`openrouter/models/user`)
  - `count`
  - `models` (filtered list)

Step 2: Helpers
- `_read_cache() -> dict | None`
- `_cache_age_seconds(cache) -> int`
- `_is_cache_fresh(cache) -> bool`
- `_write_cache(payload) -> None`

Step 3: Markdown writer helper
- `_write_markdown(payload) -> None`
- Render simple table: id | name | context | prompt price | completion price

Step 4: Commit
- `git add dashboard/plugin_api.py`
- `git commit -m "feat: add cache persistence and 24h TTL enforcement"`

---

## Task 5: Add API endpoints for models cache lifecycle

Objective: Expose read/refresh endpoints for dashboard and automation.

Files:
- Modify: `dashboard/plugin_api.py`

Endpoints:
1. `GET /models`
- Returns cached payload if fresh
- If stale/missing, refreshes then returns new payload
- Adds metadata: `served_from_cache`, `cache_age_seconds`

2. `POST /models/refresh`
- Force refresh regardless of TTL
- Body optional: `{ "write_markdown": true }`

3. `GET /models/status`
- Returns:
  - cache exists?
  - file paths
  - age seconds
  - next refresh timestamp

4. `GET /models/files`
- Returns absolute paths to JSON/MD outputs for user visibility

Step 1: Implement endpoint handlers with robust errors.
Step 2: Validate forced refresh path with and without existing cache.
Step 3: Commit
- `git add dashboard/plugin_api.py`
- `git commit -m "feat: add models cache API endpoints"`

---

## Task 6: Extend dashboard frontend UI

Objective: Add models section to view status, trigger refresh, and inspect saved file path.

Files:
- Modify: `dashboard/dist/index.js`

Step 1: Add UI block below editor:
- "OpenRouter Models Cache"
- Buttons:
  - Load models
  - Force refresh
- Status text:
  - source (cache/network)
  - generated time
  - age
  - count

Step 2: Add small table preview (first 20 models)
- columns: id, context, prompt $, completion $

Step 3: Add "Output files" row showing JSON/MD absolute paths.

Step 4: Commit
- `git add dashboard/dist/index.js`
- `git commit -m "feat: add dashboard UI for models cache and refresh"`

---

## Task 7: Add README docs for new feature

Objective: Document setup, endpoint usage, and refresh semantics.

Files:
- Modify: `README.md`

Add sections:
- Required env var: `OPENROUTER_API_KEY`
- 24-hour refresh semantics
- API endpoints examples
- Output file locations
- Manual refresh example with curl

Commit:
- `git add README.md`
- `git commit -m "docs: document OpenRouter model cache feature"`

---

## Task 8: Add backend tests (recommended minimum)

Objective: Prove TTL behavior and file persistence.

Files:
- Create: `tests/test_plugin_models_cache.py`

Tests:
1) stale/missing cache triggers fetch
2) fresh cache avoids fetch
3) forced refresh bypasses TTL
4) JSON/MD files are written
5) missing token returns clear error

Run:
- `pytest -q tests/test_plugin_models_cache.py`

Commit:
- `git add tests/test_plugin_models_cache.py`
- `git commit -m "test: cover models cache TTL and refresh behavior"`

---

## Task 9: Wire GitHub + push + install

Objective: Publish and test in Hermes dashboard.

Files:
- No code changes required unless fixes found.

Steps:
1) Verify auth:
- `gh auth status`

2) Create repo (if needed):
- `gh repo create <repo-name> --public --source . --remote origin --push`

3) If repo exists:
- `git branch -m main`
- `git remote add origin https://github.com/<user>/<repo>.git`
- `git push -u origin main`

4) Install plugin:
- `hermes plugins install <user>/<repo>`

5) Start dashboard:
- `hermes dashboard`

6) Verify:
- load plugin tab `/memory-files`
- click "Load models"
- confirm JSON exists and timestamp metadata present

---

## Acceptance criteria

- Plugin writes filtered models to JSON file.
- JSON updates at most once per 24h unless forced.
- Backend returns source metadata (cache/network).
- Optional markdown summary file is generated.
- Dashboard provides manual refresh and status visibility.
- Existing memory-file editor remains functional.

---

## Suggested follow-up enhancements (after MVP)

- Add user-selectable filter presets in UI.
- Add provider/privacy/guardrail fields to rendered table.
- Add cron-based background refresh (optional) in addition to request-driven refresh.
- Add ETag/conditional fetch support if OpenRouter exposes compatible headers.
