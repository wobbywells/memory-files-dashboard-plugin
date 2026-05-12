(function () {
  "use strict";

  const SDK = window.__HERMES_PLUGIN_SDK__;
  const { React } = SDK;
  const { Card, CardHeader, CardTitle, CardContent, Button, Badge } = SDK.components;
  const { useState, useEffect } = SDK.hooks;

  const API_BASE = "/api/plugins/memory-files";

  async function api(path, opts) {
    const headers = { "content-type": "application/json" };
    const token = window.__HERMES_SESSION_TOKEN__;
    if (token) {
      headers["X-Hermes-Session-Token"] = token;
    }
    const res = await fetch(`${API_BASE}${path}`, {
      headers,
      ...(opts || {}),
    });
  
    if (!res.ok) {
      throw new Error(`${res.status} ${await res.text()}`);
    }
    return res.json();
  }

  function MemoryFilesPage() {
    const [fileName, setFileName] = useState("USER.md");
    const [content, setContent] = useState("");
    const [revision, setRevision] = useState(null);
    const [loading, setLoading] = useState(false);
    const [saving, setSaving] = useState(false);
    const [status, setStatus] = useState("");

    async function loadFile(name) {
      setLoading(true);
      setStatus("Loading...");
      try {
        const data = await api(`/files/${encodeURIComponent(name)}`);
        setContent(data.content || "");
        setRevision(data.revision || null);
        setStatus("");
      } catch (e) {
        setStatus(`Load failed: ${String(e.message || e)}`);
      } finally {
        setLoading(false);
      }
    }

    async function saveFile() {
      setSaving(true);
      setStatus("Saving...");
      try {
        const out = await api(`/files/${encodeURIComponent(fileName)}`, {
          method: "POST",
          body: JSON.stringify({ content, revision }),
        });
        setRevision(out.revision || revision);
        setStatus(`Saved ${fileName}`);
      } catch (e) {
        setStatus(`Save failed: ${String(e.message || e)}`);
      } finally {
        setSaving(false);
      }
    }

    useEffect(() => {
      loadFile(fileName);
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [fileName]);

    return React.createElement("div", { className: "flex flex-col gap-6" },
      React.createElement(Card, null,
        React.createElement(CardHeader, null,
          React.createElement("div", { className: "flex items-center gap-3" },
            React.createElement(CardTitle, { className: "text-lg" }, "Memory Files"),
            React.createElement(Badge, { variant: "outline" }, "dashboard"),
          ),
        ),
        React.createElement(CardContent, { className: "flex flex-col gap-4" },
          React.createElement("p", { className: "text-sm text-muted-foreground" },
            "Edit and save USER.md / MEMORY.md. Changes apply to future sessions.",
          ),

          React.createElement("div", { className: "flex items-center gap-3" },
            React.createElement("label", { className: "text-sm" }, "File"),
            React.createElement("select", {
              value: fileName,
              onChange: function (e) { setFileName(e.target.value); },
              className: "border border-border bg-background px-2 py-1 text-sm font-courier"
            },
              React.createElement("option", { value: "USER.md" }, "USER.md"),
              React.createElement("option", { value: "MEMORY.md" }, "MEMORY.md"),
            ),
            React.createElement(Button, {
              onClick: function () { loadFile(fileName); },
              disabled: loading,
              className: "cursor-pointer"
            }, loading ? "Loading..." : "Reload"),
          ),

          React.createElement("textarea", {
            value: content,
            onChange: function (e) { setContent(e.target.value); },
            className: "w-full border border-border bg-background/40 p-3 font-courier text-sm",
            style: { minHeight: "70vh", height: "70vh" },
          }),

          React.createElement("div", { className: "flex items-center gap-3" },
            React.createElement(Button, {
              onClick: saveFile,
              disabled: saving || loading,
              className: "cursor-pointer"
            }, saving ? "Saving..." : "Save"),
            React.createElement("span", { className: "text-sm text-muted-foreground" }, status),
          ),
        ),
      ),
    );
  }

  window.__HERMES_PLUGINS__.register("memory-files", MemoryFilesPage);
})();
