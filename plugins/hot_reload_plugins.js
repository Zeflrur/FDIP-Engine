// @visualTitle: Hot Reload Plugins
// Plugin: hot_reload_plugins.js — Live Hot-Reload for Newly Pushed Plugins
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "hot_reload_plugins",
      version: "1.0.0",
      requires: new Array("addToolbarButton")
    },

    validate(api) {
      const missing = this.meta.requires.filter(fn => typeof api[fn] !== "function");
      return { ok: missing.length === 0, missing };
    },

    dryRun() {
      return { ok: true, preview: "Live plugin hot-reloader & code-hash tracker ready." };
    },

    mount(api) {
      const codeHashes = new Map();
      let autoSyncTimer = null;

      function quickHash(str) {
        let h = 0;
        for (let i = 0; i < str.length; i++) {
          h = ((h << 5) - h + str.charCodeAt(i)) | 0;
        }
        return h;
      }

      async function syncPluginsFromDisk(quiet) {
        try {
          const res = await fetch("/api/plugins?t=" + Date.now());
          const list = await res.json();
          let loadedCount = 0;

          list.forEach(p => {
            if (!p || !p.code || p.code.trim().startsWith("// Deleted")) return;
            const nextHash = quickHash(p.code);
            const prevHash = codeHashes.get(p.name);

            if (prevHash === undefined || prevHash !== nextHash) {
              codeHashes.set(p.name, nextHash);
              // Skip re-running self on initial scan if already mounted
              if (p.name === "hot_reload_plugins" && prevHash === undefined) return;
              try {
                new Function("FDIP", p.code)(window.FDIP || api);
                loadedCount++;
              } catch (err) {
                console.error("Hot-reload error in " + p.name + ":", err);
              }
            }
          });

          const countSpan = document.getElementById("pluginCount");
          if (countSpan) countSpan.textContent = list.length;

          if (!quiet) {
            const toast = document.createElement("div");
            toast.style.cssText = "position:fixed;bottom:16px;right:16px;background:#14532d;color:#86efac;border:1px solid #22c55e;padding:8px 14px;border-radius:8px;font-size:12px;z-index:9999;box-shadow:0 4px 12px rgba(0,0,0,0.4);";
            toast.textContent = loadedCount > 0
              ? `Hot-loaded ${loadedCount} new/updated plugin(s)!`
              : `Plugins up to date (${list.length} active).`;
            document.body.appendChild(toast);
            setTimeout(() => toast.remove(), 2600);
          }
        } catch (err) {
          if (!quiet) console.error("Plugin sync failed:", err);
        }
      }

      // Seed initial hashes so existing startup plugins aren't executed twice
      fetch("/api/plugins").then(r => r.json()).then(list => {
        list.forEach(p => codeHashes.set(p.name, quickHash(p.code || "")));
      }).catch(() => {});

      api.addToolbarButton("Sync New Plugins", () => syncPluginsFromDisk(false));

      api.addToolbarButton("Auto-Sync: OFF", (ev) => {
        const btn = ev && ev.target;
        if (autoSyncTimer) {
          clearInterval(autoSyncTimer);
          autoSyncTimer = null;
          if (btn) {
            btn.textContent = "Auto-Sync: OFF";
            btn.style.background = "";
          }
        } else {
          autoSyncTimer = setInterval(() => syncPluginsFromDisk(true), 2500);
          if (btn) {
            btn.textContent = "Auto-Sync: ON";
            btn.style.background = "#0369a1";
          }
          syncPluginsFromDisk(false);
        }
      });
    }
  };

  const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);