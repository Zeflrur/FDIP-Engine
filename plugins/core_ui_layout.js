// @visualTitle: Core Ui Layout
// Plugin: core_ui_layout.js — Top-Bar Consolidation, Sidebar Tools & Collapse Handle
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "core_ui_layout",
      version: "1.0.6",
      requires: new Array("addToolbarButton", "openPluginModal")
    },

    validate(api) {
      const missing = this.meta.requires.filter(function(fn) { return typeof api[fn] !== "function"; });
      return { ok: missing.length === 0, missing: missing };
    },

    dryRun() {
      return { ok: true, preview: "Top-bar consolidation, sidebar docking & collapse handle ready." };
    },

    mount(api) {
      if (window._fdipCoreLayoutMounted) return;
      window._fdipCoreLayoutMounted = true;

      let sidebarHidden = false;
      const hiddenSystemBtns = new Array();
      const hiddenResultBtns = new Array();
      let toleranceBtnRef = null;

      function locateSidebar() {
        // The host's control panel has a stable id; prefer it over guessing from the DOM.
        const direct = document.getElementById("sidebar");
        if (direct && direct.parentElement) return { sidebar: direct, grid: direct.parentElement };
        const cvs = document.querySelector("canvas");
        if (!cvs) return { sidebar: null, grid: null };
        let node = cvs.parentElement;
        while (node && node !== document.body) {
          const parent = node.parentElement;
          if (parent && parent !== document.body && parent.children.length >= 2) {
            const side = Array.from(parent.children).find(function(el) {
              return el !== node && el.querySelector("input, select, button");
            });
            if (side) return { sidebar: side, grid: parent };
          }
          node = parent;
        }
        return { sidebar: null, grid: null };
      }

      function uniqueLive(list) {
        const seen = new Set();
        return list.filter(function(btn) {
          const label = (btn.textContent || "").trim();
          if (!btn.isConnected && !btn.dataset.coreCategorized) return false;
          if (seen.has(label)) return false;
          seen.add(label);
          return true;
        });
      }

      function organizeToolbarButtons() {
        const allBtns = Array.from(document.querySelectorAll("button"));
        const sysKeys = new Array("Software Updater", "History & Health", "Bundled Plugins", "Sync New Plugins", "Auto-Sync", "Focus Mode", "Show Controls");
        const resKeys = new Array("Efficiency Graph", "Slow-Motion Replay", "Series & Blueprints");

        allBtns.forEach(function(btn) {
          if (btn.dataset.coreCategorized) return;
          // Never collect buttons that live inside a popup (including this plugin's own menus),
          // otherwise every menu opening would re-add its own buttons to the list.
          if (btn.closest("#pluginModalBackdrop, #updaterModal, #logModal")) return;
          const label = (btn.textContent || "").trim();
          if (label.indexOf("[Toolbar]") === 0) return;

          if (label.indexOf("Tolerance & Clumping") !== -1) {
            btn.dataset.coreCategorized = "1";
            toleranceBtnRef = btn;
            btn.style.display = "none";
          } else if (sysKeys.some(function(k) { return label.indexOf(k) !== -1; })) {
            btn.dataset.coreCategorized = "1";
            hiddenSystemBtns.push(btn);
            btn.style.display = "none";
          } else if (resKeys.some(function(k) { return label.indexOf(k) !== -1; })) {
            btn.dataset.coreCategorized = "1";
            hiddenResultBtns.push(btn);
            btn.style.display = "none";
          }
        });

        const found = locateSidebar();
        if (found.sidebar && toleranceBtnRef && !document.getElementById("sidebarToleranceCard")) {
          const card = document.createElement("div");
          card.id = "sidebarToleranceCard";
          card.style.cssText = "background:#0f172a;border:1px solid #334155;border-radius:8px;padding:10px;margin-top:8px;display:flex;flex-direction:column;gap:6px;";
          card.innerHTML = '<div style="font-size:11px;font-weight:700;color:#38bdf8;text-transform:uppercase;">Spacing &amp; Compaction</div>' +
            '<div style="font-size:11px;color:#94a3b8;">Configure signed overlap/clearance tolerance and inward clumping strength.</div>' +
            '<button id="openSidebarTolBtn" style="width:100%;background:#1e293b;border:1px solid #475569;color:#f8fafc;">Open Tolerance &amp; Clumping</button>';
          found.sidebar.appendChild(card);
          document.getElementById("openSidebarTolBtn").onclick = function() { toleranceBtnRef.click(); };
        }
      }

      function attachSidebarCollapseHandle() {
        if (document.getElementById("fdipSidebarToggleHandle")) return;
        const found = locateSidebar();
        if (!found.sidebar) return;

        // A slim tab on the sidebar's right edge, vertically centred, so it never covers a control.
        const handle = document.createElement("button");
        handle.id = "fdipSidebarToggleHandle";
        handle.textContent = "\u25C0";
        handle.title = "Hide / show controls [H]";
        handle.style.cssText = "position:fixed;top:50%;transform:translateY(-50%);z-index:40;width:16px;height:72px;padding:0;" +
          "background:#1e293b;color:#38bdf8;border:1px solid #38bdf8;border-left:none;border-radius:0 8px 8px 0;" +
          "font-size:10px;line-height:1;cursor:pointer;box-shadow:0 4px 12px rgba(0,0,0,0.45);";

        const placeHandle = function() {
          const right = sidebarHidden ? 0 : Math.max(0, found.sidebar.getBoundingClientRect().right);
          handle.style.left = right + "px";
        };

        const applyVisibility = function() {
          found.sidebar.style.display = sidebarHidden ? "none" : "";
          if (found.grid) {
            if (sidebarHidden) {
              found.grid.dataset.origCols = found.grid.style.gridTemplateColumns || "";
              found.grid.style.gridTemplateColumns = "1fr";
            } else {
              found.grid.style.gridTemplateColumns = found.grid.dataset.origCols || "";
            }
          }
          handle.textContent = sidebarHidden ? "\u25B6" : "\u25C0";
          placeHandle();
          window.dispatchEvent(new Event("resize"));
        };

        handle.onclick = function() { sidebarHidden = !sidebarHidden; applyVisibility(); };
        document.addEventListener("keydown", function(e) {
          const tag = (e.target && e.target.tagName) || "";
          if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
          if (e.key === "h" || e.key === "H") { sidebarHidden = !sidebarHidden; applyVisibility(); }
        });
        window.addEventListener("resize", placeHandle);
        if (window.ResizeObserver) new ResizeObserver(placeHandle).observe(found.sidebar);
        document.body.appendChild(handle);
        placeHandle();
      }

      api.addToolbarButton("Results & Analysis", function() {
        organizeToolbarButtons();
        const primaryBtn = Array.from(document.querySelectorAll("button")).find(function(b) {
          return (b.textContent || "").indexOf("View Test Results") !== -1;
        });
        const resultBtns = uniqueLive(hiddenResultBtns);
        const linksHtml = resultBtns.map(function(btn, idx) {
          return '<button data-res-idx="' + idx + '" style="background:#1e293b;border:1px solid #475569;color:#e2e8f0;padding:8px 12px;">' + btn.textContent.trim() + '</button>';
        }).join("");

        api.openPluginModal(
          '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">' +
          '<h3 style="margin:0;color:#22c55e;font-size:15px;">Test Results &amp; Analysis Suite</h3>' +
          '<button onclick="FDIP.closePluginModal()">Close</button></div>' +
          '<div style="display:flex;flex-direction:column;gap:8px;">' +
          '<button id="launchFullResultsSuiteBtn" style="background:#16a34a;color:#fff;border:none;padding:10px;font-size:13px;font-weight:700;">Open Full Results Dashboard (Steps 2A + 2B + 2C + 3)</button>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px;">' + linksHtml + '</div></div>'
        );

        setTimeout(function() {
          const fullBtn = document.getElementById("launchFullResultsSuiteBtn");
          if (fullBtn) fullBtn.onclick = function() { if (primaryBtn) primaryBtn.click(); };
          document.querySelectorAll("button[data-res-idx]").forEach(function(b) {
            b.onclick = function() {
              const t = resultBtns.at(parseInt(b.getAttribute("data-res-idx"), 10));
              if (t) t.click();
            };
          });
        }, 20);
      });

      api.addToolbarButton("System & Settings", function() {
        organizeToolbarButtons();
        const sysBtns = uniqueLive(hiddenSystemBtns);
        const sysHtml = sysBtns.map(function(btn, idx) {
          return '<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #334155;">' +
            '<span style="font-size:12px;color:#e2e8f0;font-weight:600;">' + btn.textContent.trim() + '</span>' +
            '<button data-sys-idx="' + idx + '" style="background:#0369a1;color:#fff;border:none;padding:5px 12px;font-size:11px;">Open / Toggle</button></div>';
        }).join("") || '<div style="font-size:12px;color:#94a3b8;">All system tools are active.</div>';

        api.openPluginModal(
          '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">' +
          '<h3 style="margin:0;color:#38bdf8;font-size:15px;">System, Plugins &amp; Workspace Settings</h3>' +
          '<button onclick="FDIP.closePluginModal()">Close</button></div>' +
          '<div style="max-height:300px;overflow-y:auto;">' + sysHtml + '</div>'
        );

        setTimeout(function() {
          document.querySelectorAll("button[data-sys-idx]").forEach(function(b) {
            b.onclick = function() {
              const t = sysBtns.at(parseInt(b.getAttribute("data-sys-idx"), 10));
              if (t) { t.click(); b.textContent = t.textContent.trim(); }
            };
          });
        }, 20);
      });

      setTimeout(function() { organizeToolbarButtons(); attachSidebarCollapseHandle(); }, 250);
      setTimeout(organizeToolbarButtons, 900);
    }
  };

  const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);