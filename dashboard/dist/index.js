/* Memory Files dashboard plugin (vanilla JS).
 * API base: /api/plugins/memory-files
 */
(function () {
  const API_BASE = '/api/plugins/memory-files';

  function escapeHtml(input) {
    return String(input ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  async function api(path, opts = {}) {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { 'content-type': 'application/json' },
      ...opts,
    });
    if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
    return res.json();
  }

  function renderModelsTable(models) {
    const rows = (models || []).slice(0, 20).map((m) => {
      const p = m.pricing || {};
      return `<tr>
        <td style="padding:4px 6px; border-bottom:1px solid #333;">${escapeHtml(m.id)}</td>
        <td style="padding:4px 6px; border-bottom:1px solid #333; text-align:right;">${escapeHtml(m.context_length)}</td>
        <td style="padding:4px 6px; border-bottom:1px solid #333; text-align:right;">${escapeHtml(p.prompt)}</td>
        <td style="padding:4px 6px; border-bottom:1px solid #333; text-align:right;">${escapeHtml(p.completion)}</td>
      </tr>`;
    }).join('');

    return `<table style="width:100%; border-collapse:collapse; font-family:monospace; font-size:12px;">
      <thead>
        <tr>
          <th style="text-align:left; padding:4px 6px; border-bottom:1px solid #555;">id</th>
          <th style="text-align:right; padding:4px 6px; border-bottom:1px solid #555;">context</th>
          <th style="text-align:right; padding:4px 6px; border-bottom:1px solid #555;">prompt</th>
          <th style="text-align:right; padding:4px 6px; border-bottom:1px solid #555;">completion</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>`;
  }

  window.HermesPlugins = window.HermesPlugins || [];
  window.HermesPlugins.push({
    id: 'memory-files',
    mount: async (ctx) => {
      const root = ctx.root;
      root.innerHTML = '<div style="padding:16px">Loading...</div>';

      const { files } = await api('/files');
      const fileNames = (files || []).map((f) => (typeof f === 'string' ? f : f.name));
      const initial = fileNames[0] || 'USER.md';
      const first = await api(`/files/${encodeURIComponent(initial)}`);

      root.innerHTML = `
        <div style="padding:16px; display:grid; gap:16px; max-width:1200px;">
          <section style="display:grid; gap:10px;">
            <h2 style="margin:0">Memory Files Editor</h2>
            <div>
              <label for="mf-select">File</label>
              <select id="mf-select">${fileNames
                .map((f) => `<option value="${escapeHtml(f)}">${escapeHtml(f)}</option>`)
                .join('')}</select>
            </div>
            <textarea id="mf-text" style="width:100%; min-height:50vh; font-family:monospace;">${escapeHtml(first.content || '')}</textarea>
            <div style="display:flex; gap:8px; align-items:center;">
              <button id="mf-save">Save</button>
              <span id="mf-status" style="opacity:.8"></span>
            </div>
          </section>

          <section style="display:grid; gap:10px; border-top:1px solid #333; padding-top:12px;">
            <h2 style="margin:0">OpenRouter Models Cache</h2>
            <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
              <button id="mf-models-load">Load models</button>
              <button id="mf-models-refresh">Force refresh</button>
              <span id="mf-models-status" style="opacity:.85"></span>
            </div>
            <div id="mf-models-meta" style="font-family:monospace; font-size:12px; opacity:.9;"></div>
            <div id="mf-models-files" style="font-family:monospace; font-size:12px; opacity:.9;"></div>
            <div id="mf-models-table"></div>
          </section>
        </div>`;

      const select = root.querySelector('#mf-select');
      const text = root.querySelector('#mf-text');
      const status = root.querySelector('#mf-status');
      const save = root.querySelector('#mf-save');

      const modelsLoad = root.querySelector('#mf-models-load');
      const modelsRefresh = root.querySelector('#mf-models-refresh');
      const modelsStatus = root.querySelector('#mf-models-status');
      const modelsMeta = root.querySelector('#mf-models-meta');
      const modelsFiles = root.querySelector('#mf-models-files');
      const modelsTable = root.querySelector('#mf-models-table');

      select.value = initial;
      let currentRevision = first.revision || null;

      select.addEventListener('change', async () => {
        status.textContent = 'Loading...';
        try {
          const data = await api(`/files/${encodeURIComponent(select.value)}`);
          text.value = data.content || '';
          currentRevision = data.revision || null;
          status.textContent = '';
        } catch (e) {
          status.textContent = `Load failed: ${e.message}`;
        }
      });

      save.addEventListener('click', async () => {
        status.textContent = 'Saving...';
        try {
          const out = await api(`/files/${encodeURIComponent(select.value)}`, {
            method: 'POST',
            body: JSON.stringify({ content: text.value, revision: currentRevision }),
          });
          currentRevision = out.revision || currentRevision;
          status.textContent = `Saved ${select.value}`;
        } catch (e) {
          status.textContent = `Save failed: ${e.message}`;
        }
      });

      async function loadModelFilesInfo() {
        try {
          const info = await api('/models/files');
          modelsFiles.innerHTML = `JSON: ${escapeHtml(info.json_path)}<br/>MD: ${escapeHtml(info.markdown_path)}`;
        } catch (e) {
          modelsFiles.textContent = `File-path lookup failed: ${e.message}`;
        }
      }

      function renderModelResponse(data) {
        modelsMeta.innerHTML = [
          `source=${escapeHtml(data.served_from_cache ? 'cache' : 'network')}`,
          `count=${escapeHtml(data.count)}`,
          `generated_at=${escapeHtml(data.generated_at_iso)}`,
          `cache_age_seconds=${escapeHtml(data.cache_age_seconds)}`,
        ].join(' | ');
        modelsTable.innerHTML = renderModelsTable(data.models || []);
      }

      modelsLoad.addEventListener('click', async () => {
        modelsStatus.textContent = 'Loading models...';
        try {
          const data = await api('/models');
          renderModelResponse(data);
          modelsStatus.textContent = 'Loaded';
          await loadModelFilesInfo();
        } catch (e) {
          modelsStatus.textContent = `Load failed: ${e.message}`;
        }
      });

      modelsRefresh.addEventListener('click', async () => {
        modelsStatus.textContent = 'Refreshing models...';
        try {
          const data = await api('/models/refresh', {
            method: 'POST',
            body: JSON.stringify({ write_markdown: true }),
          });
          renderModelResponse(data);
          modelsStatus.textContent = 'Refreshed';
          await loadModelFilesInfo();
        } catch (e) {
          modelsStatus.textContent = `Refresh failed: ${e.message}`;
        }
      });

      await loadModelFilesInfo();
    },
  });
})();
