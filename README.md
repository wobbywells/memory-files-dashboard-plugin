# memory-files-dashboard-plugin

Web dashboard plugin skeleton for Hermes Agent.

What it does:
- Adds a dashboard tab at `/memory-files`
- Exposes backend API routes under `/api/plugins/memory-files`
- Allows editing only these files via whitelist:
  - `memories/USER.md`
  - `SOUL.md`
  - `memories/MEMORY.md`

Structure:
- `dashboard/manifest.json` — plugin metadata
- `dashboard/plugin_api.py` — backend FastAPI routes
- `dashboard/dist/index.js` — frontend tab UI bundle (skeleton)

Install as a plugin repo:
1. Commit this folder to GitHub.
2. Run: `hermes plugins install <owner>/<repo>`
3. Start dashboard: `hermes dashboard`
4. In dashboard settings, rescan plugins if needed.

Notes:
- This is a skeleton, intentionally minimal and unstyled.
- Add auth/permissions checks in `plugin_api.py` if you need stricter controls.
