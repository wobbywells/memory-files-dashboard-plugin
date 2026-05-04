/* Memory Files dashboard plugin skeleton (vanilla JS).
 * API base: /api/plugins/memory-files
 */
(function () {
  const API_BASE = '/api/plugins/memory-files';

  function escapeHtml(input) {
    return input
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

  window.HermesPlugins = window.HermesPlugins || [];
  window.HermesPlugins.push({
    id: 'memory-files',
    mount: async (ctx) => {
      const root = ctx.root;
      root.innerHTML = '<div style="padding:16px">Loading...</div>';

      const { files } = await api('/files');
      const initial = files[0] || 'USER.md';
      const first = await api(`/files/${encodeURIComponent(initial)}`);

      root.innerHTML = `
        <div style="padding:16px; display:grid; gap:12px; max-width:1100px;">
          <h2 style="margin:0">Memory Files Editor (Skeleton)</h2>
          <div>
            <label for="mf-select">File</label>
            <select id="mf-select">${files
              .map((f) => `<option value="${escapeHtml(f)}">${escapeHtml(f)}</option>`)
              .join('')}</select>
          </div>
          <textarea id="mf-text" style="width:100%; min-height:60vh; font-family:monospace;">${escapeHtml(first.content || '')}</textarea>
          <div style="display:flex; gap:8px; align-items:center;">
            <button id="mf-save">Save</button>
            <span id="mf-status" style="opacity:.8"></span>
          </div>
        </div>`;

      const select = root.querySelector('#mf-select');
      const text = root.querySelector('#mf-text');
      const status = root.querySelector('#mf-status');
      const save = root.querySelector('#mf-save');

      select.value = initial;

      select.addEventListener('change', async () => {
        status.textContent = 'Loading...';
        const data = await api(`/files/${encodeURIComponent(select.value)}`);
        text.value = data.content || '';
        status.textContent = '';
      });

      save.addEventListener('click', async () => {
        status.textContent = 'Saving...';
        await api(`/files/${encodeURIComponent(select.value)}`, {
          method: 'POST',
          body: JSON.stringify({ content: text.value }),
        });
        status.textContent = `Saved ${select.value}`;
      });
    },
  });
})();
