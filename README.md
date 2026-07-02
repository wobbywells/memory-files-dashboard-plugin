# memory-files-dashboard-plugin

Web dashboard plugin for Hermes Agent.

What it does:
- Adds a dashboard tab at `/memory-files`
- Exposes backend API routes under `/api/plugins/memory-files`
- Allows editing only these files via strict whitelist:
  - `memories/USER.md`
  - `memories/MEMORY.md`

## Structure

- `dashboard/manifest.json` — plugin metadata
- `dashboard/plugin_api.py` — backend FastAPI routes
- `dashboard/dist/index.js` — frontend tab UI bundle

## Endpoints

- `GET /api/plugins/memory-files/files`
- `GET /api/plugins/memory-files/files/{name}`
- `POST /api/plugins/memory-files/files/{name}`

## Companion X/Twitter Memory

For social monitoring profiles, pair this memory-file dashboard with
[Hermes Tweet](https://github.com/Xquik-dev/hermes-tweet). Hermes Tweet can
collect X/Twitter account, post, or trend context inside Hermes, while this
dashboard helps inspect the retained `MEMORY.md` or `USER.md` campaign facts,
audience constraints, and follow-up notes. Hermes Tweet is a third-party
project maintained by Xquik-dev, not by this repository.

## Notes

- This plugin is dashboard-only (no CLI tools).
- Writes are allowlisted, atomic, revision-guarded, and limited to 2MB.
