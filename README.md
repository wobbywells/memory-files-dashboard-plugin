# memory-files-dashboard-plugin

Web dashboard plugin for Hermes Agent.

What it does:
- Adds a dashboard tab at `/memory-files`
- Exposes backend API routes under `/api/plugins/memory-files`
- Allows editing only these files via whitelist:
  - `memories/USER.md`
  - `SOUL.md`
  - `memories/MEMORY.md`
- Fetches user-filtered OpenRouter models from `/api/v1/models/user`
- Applies plugin-side filters and caches results for 24 hours
- Saves filtered models to JSON (and Markdown summary)

## Structure

- `dashboard/manifest.json` — plugin metadata
- `dashboard/plugin_api.py` — backend FastAPI routes
- `dashboard/dist/index.js` — frontend tab UI bundle
- `docs/plans/2026-05-04-openrouter-model-cache-plan.md` — implementation plan

## Requirements

- `OPENROUTER_API_KEY` must be set in the Hermes dashboard backend environment.

## Memory File Endpoints

- `GET /api/plugins/memory-files/files`
- `GET /api/plugins/memory-files/files/{name}`
- `POST /api/plugins/memory-files/files/{name}`

## Models Cache Endpoints

- `GET /api/plugins/memory-files/models`
  - returns cached data if cache is fresh (<24h)
  - refreshes from OpenRouter if stale/missing
- `POST /api/plugins/memory-files/models/refresh`
  - force refresh regardless of TTL
  - optional body: `{ "write_markdown": true }`
- `GET /api/plugins/memory-files/models/status`
  - cache age, TTL, generated timestamp, next refresh window
- `GET /api/plugins/memory-files/models/files`
  - absolute JSON/Markdown output paths and existence flags

## 24-hour Refresh Semantics

- Cache TTL is fixed at 24h (`86400` seconds).
- Automatic refresh only occurs when:
  - no cache file exists, or
  - existing cache is older than 24h.
- Manual refresh endpoint bypasses TTL.

## Output Files

Written under Hermes home:
- `plugins/memory-files/openrouter_models.filtered.json`
- `plugins/memory-files/openrouter_models.filtered.md`

Exact absolute paths are returned by:
- `GET /api/plugins/memory-files/models/files`

## Install as a plugin repo

This repo includes Hermes plugin schema files (`plugin.yaml` + `__init__.py`) plus dashboard assets (`dashboard/manifest.json`).

1. Commit this folder to GitHub.
2. Install plugin: `hermes plugins install <owner>/<repo>`
3. Start dashboard: `hermes dashboard`
4. Rescan dashboard plugins if needed.
5. Open tab: `/memory-files`

## Quick test flow

1. Open `/memory-files` tab.
2. Click `Load models`.
3. Confirm metadata shows source (`cache`/`network`), count, generated time.
4. Click `Force refresh` and verify timestamps update.
5. Confirm output file paths are displayed in the UI.

## Notes

- The plugin intentionally uses a strict whitelist for editable files.
- Add additional auth/authorization checks in `plugin_api.py` if you need stricter controls.
