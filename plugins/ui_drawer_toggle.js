// @visualTitle: Ui Drawer Toggle
// Plugin: ui_drawer_toggle.js — Smart Collapsible Controls & Focus Mode
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "ui_drawer_toggle",
      version: "1.0.4",
      requires: new Array("addToolbarButton")
    },

    validate(api) {
      const missing = this.meta.requires.filter(fn => typeof api[fn] !== "function");
      return { ok: missing.length === 0, missing };
    },

    dryRun() {
      return { ok: true, preview: "Smart layout detector & Focus Mode [H] ready." };
    },

    mount(api) {
      let focusMode = false;

      // Find the control panel by locating the container sibling next to the main canvas area
      function findPanels() {
        const sandboxStage = document.getElementById("mountStage");
        if (sandboxStage) {
          let mockPanel = document.getElementById("sbMockSidebar");
          if (!mockPanel) {
            mockPanel = document.createElement("div");
            mockPanel.id = "sbMockSidebar";
            mockPanel.style.cssText = "margin-top:8px;padding:8px;background:#0f172a;border:1px solid #334155;border-radius:6px;font-size:11px;color:#94a3b8;";
            mockPanel.textContent = "[Preview Control Panel] Formula, Radius, & Sweep Settings";
            sandboxStage.appendChild(mockPanel);
          }
          return { sidebar: mockPanel, logPanel: null, workspace: null };
        }

        const firstCanvas = document.querySelector("canvas");
        let sidebar = null;
        let workspace = null;

        // The host's control panel has a stable id; prefer it over guessing from the DOM.
        const direct = document.getElementById("sidebar");
        if (direct && direct.parentElement) { sidebar = direct; workspace = direct.parentElement; }

        if (firstCanvas && !sidebar) {
          let node = firstCanvas.parentElement;
          while (node && node !== document.body) {
            const parent = node.parentElement;
            if (parent && parent !== document.body && parent.children.length >= 2) {
              const siblings = Array.from(parent.children);
              const candidate = siblings.find(el => el !== node && el.querySelector("input, select, textarea"));
              if (candidate) {
                sidebar = candidate;
                workspace = parent;
                break;
              }
            }
            node = parent;
          }
        }

        const logEl = Array.from(document.querySelectorAll("div, section, pre")).find(el => {
          const txt = (el.textContent || "").slice(0, 120);
          return (txt.includes("Attempt & Breach Log") || txt.includes("Checkpoint Log")) && el.offsetHeight > 40 && el.offsetHeight < 350;
        });

        return { sidebar, logPanel: logEl, workspace };
      }

      // Make cards inside the detected sidebar into clickable accordions
      function initAccordions() {
        const { sidebar } = findPanels();
        if (!sidebar) return;
        // Only the sidebar's own top-level sections count; nested divs must not shift the numbering.
        const cards = Array.from(sidebar.children).filter(el => el.classList.contains("card") || /^(FIELDSET|SECTION)$/.test(el.tagName));
        cards.forEach((card, idx) => {
          if (card.dataset.accordionReady) return;
          const header = card.querySelector(".card-title, h3, h4, legend, strong");
          if (!header || card.children.length < 2) return;

          card.dataset.accordionReady = "1";
          header.style.cursor = "pointer";
          header.style.userSelect = "none";
          header.style.display = "flex";
          header.style.justifyContent = "space-between";
          header.style.alignItems = "center";

          const arrow = document.createElement("span");
          arrow.textContent = "▼";
          arrow.style.cssText = "font-size:10px;color:#64748b;margin-left:6px;";
          header.appendChild(arrow);

          let collapsed = window.innerHeight < 860 && idx >= 3;
          const applyState = (closed) => {
            Array.from(card.children).forEach(ch => {
              if (ch !== header) ch.style.display = closed ? "none" : "";
            });
            arrow.textContent = closed ? "▶" : "▼";
          };
          if (collapsed) applyState(true);

          header.addEventListener("click", () => {
            collapsed = !collapsed;
            applyState(collapsed);
          });
        });
      }

      function toggleFocusMode(btnEl) {
        focusMode = !focusMode;
        const { sidebar, logPanel, workspace } = findPanels();

        if (sidebar) sidebar.style.display = focusMode ? "none" : "";
        if (logPanel && logPanel !== sidebar) logPanel.style.display = focusMode ? "none" : "";
        if (workspace) {
          if (focusMode) {
            workspace.dataset.prevCols = workspace.style.gridTemplateColumns || "";
            workspace.style.gridTemplateColumns = "1fr";
          } else {
            workspace.style.gridTemplateColumns = workspace.dataset.prevCols || "";
          }
        }

        if (btnEl) {
          btnEl.textContent = focusMode ? "Show Controls [H]" : "Focus Mode [H]";
          btnEl.style.background = focusMode ? "#0369a1" : "";
        }
        window.dispatchEvent(new Event("resize"));
      }

      setTimeout(initAccordions, 120);

      let toggleBtnRef = null;
      api.addToolbarButton("Focus Mode [H]", (ev) => {
        toggleBtnRef = ev && ev.target ? ev.target : toggleBtnRef;
        toggleFocusMode(toggleBtnRef);
      });

      document.addEventListener("keydown", (e) => {
        const tag = (e.target && e.target.tagName) || "";
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
        // core_ui_layout owns the H hotkey when it is loaded; two handlers would cancel each other out.
        if (window._fdipCoreLayoutMounted) return;
        if (e.key === "h" || e.key === "H") {
          const btn = toggleBtnRef || Array.from(document.querySelectorAll("button")).find(b => b.textContent.includes("Focus Mode") || b.textContent.includes("Show Controls"));
          toggleFocusMode(btn);
        }
      });
    }
  };

  const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);