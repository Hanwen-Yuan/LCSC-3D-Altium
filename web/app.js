(() => {
  "use strict";

  const token = new URLSearchParams(location.search).get("token") || "";
  const $ = id => document.getElementById(id);
  const searchForm = $("searchForm");
  const searchInput = $("searchInput");
  const searchButton = $("searchButton");
  const exportButton = $("exportButton");
  const optionInputs = [...document.querySelectorAll(".export-option input")];
  let currentInfo = null;
  let activeId = null;
  let exportRunning = false;
  let searching = false;
  let pollTimer = null;

  function apiUrl(path) {
    const separator = path.includes("?") ? "&" : "?";
    return `${path}${separator}token=${encodeURIComponent(token)}`;
  }

  async function api(path, options = {}) {
    const response = await fetch(apiUrl(path), {
      cache: "no-store",
      ...options,
      headers: options.body ? { "Content-Type": "application/json", ...(options.headers || {}) } : options.headers
    });
    let value;
    try { value = await response.json(); } catch (_) { value = null; }
    if (!response.ok) throw new Error((value && value.error) || `请求失败 (${response.status})`);
    return value;
  }

  function normalizeId(value) {
    let id = String(value || "").trim().toUpperCase().replace(/\s+/g, "");
    if (/^\d+$/.test(id)) id = `C${id}`;
    if (!/^C\d+$/.test(id)) throw new Error("请输入 C 加数字的立创编号，例如 C2040。");
    return id;
  }

  function setAppStatus(mode, text) {
    $("appStatus").className = `app-status${mode ? ` ${mode}` : ""}`;
    $("appStatusText").textContent = text;
  }

  function toast(message, type = "info", title = "") {
    const element = document.createElement("div");
    element.className = `toast ${type}`;
    const content = document.createElement("div");
    if (title) {
      const strong = document.createElement("strong");
      strong.textContent = title;
      content.appendChild(strong);
    }
    content.appendChild(document.createTextNode(message));
    element.appendChild(content);
    $("toastContainer").appendChild(element);
    setTimeout(() => element.remove(), type === "error" ? 7000 : 4200);
  }

  function formatSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  }

  function setAvailability(element, available) {
    element.classList.remove("available", "unavailable");
    if (available === true) element.classList.add("available");
    if (available === false) element.classList.add("unavailable");
  }

  function selectedOptions() {
    return Object.fromEntries(optionInputs.map(input => [input.value, input.checked && !input.disabled]));
  }

  function updateExportButton() {
    const count = optionInputs.filter(input => input.checked && !input.disabled).length;
    $("exportCount").textContent = String(count);
    exportButton.disabled = !currentInfo || !count || exportRunning || searching;
    $("exportButtonText").textContent = exportRunning ? "正在导出，请稍候" : "导出所选项目";
  }

  function renderComponent(info) {
    currentInfo = info;
    activeId = info.id;
    searchInput.value = info.id;
    $("componentEmpty").hidden = true;
    $("componentCard").hidden = false;
    $("componentId").textContent = info.id;
    $("componentTitle").textContent = info.title;
    $("componentManufacturer").textContent = info.manufacturer || "—";
    $("componentPackage").textContent = info.package || "—";
    $("componentPackage").title = info.package || "";
    $("componentDescription").textContent = info.description || "—";
    setAvailability($("stepAvailability"), info.has_step);
    setAvailability($("symbolAvailability"), info.has_symbol);
    setAvailability($("datasheetAvailability"), info.has_datasheet);

    const step = $("optionStep");
    const schlib = $("optionSchlib");
    const datasheet = $("optionDatasheet");
    step.disabled = !info.has_step;
    schlib.disabled = info.has_symbol === false;
    datasheet.disabled = info.has_datasheet === false;
    if (step.disabled) step.checked = false;
    if (schlib.disabled) schlib.checked = false;
    if (datasheet.disabled) datasheet.checked = false;
    if (!info.has_step && info.has_datasheet !== false) datasheet.checked = true;
    $("openFolder").disabled = false;
    $("outputPath").textContent = `%USERPROFILE%\\LCSC2AD_Output\\${info.id}`;
    updateExportButton();
  }

  async function search(event) {
    if (event) event.preventDefault();
    if (searching || exportRunning) return;
    let id;
    try { id = normalizeId(searchInput.value); }
    catch (error) { showSearchError(error.message); return; }
    searching = true;
    searchButton.disabled = true;
    searchButton.querySelector("span").textContent = "搜索中";
    $("searchMessage").hidden = true;
    setAppStatus("busy", "搜索中");
    updateExportButton();
    try {
      const info = await api(`/api/search?id=${encodeURIComponent(id)}`);
      renderComponent(info);
      $("exportResult").hidden = true;
      setAppStatus("", "已匹配");
      if (!info.has_step) toast("该器件没有官方 STEP，可继续导出封装或其他项目。", "info", "模型不可用");
    } catch (error) {
      showSearchError(error.message);
      setAppStatus("error", "搜索失败");
    } finally {
      searching = false;
      searchButton.disabled = false;
      searchButton.querySelector("span").textContent = "搜索";
      updateExportButton();
    }
  }

  function showSearchError(message) {
    $("searchMessage").textContent = message;
    $("searchMessage").hidden = false;
  }

  function setProgress(state) {
    $("progressArea").hidden = false;
    $("progressMessage").textContent = state.message || "正在处理……";
    $("progressValue").textContent = `${state.progress || 0}%`;
    $("progressBar").style.width = `${state.progress || 0}%`;
  }

  function showExportResult(state) {
    const result = $("exportResult");
    result.hidden = false;
    result.className = `export-result ${state.error ? "error" : "success"}`;
    result.replaceChildren();
    if (state.error) {
      result.textContent = state.error;
      return;
    }
    const title = document.createElement("strong");
    title.textContent = state.message;
    result.appendChild(title);
    if (state.files && state.files.length) {
      const files = document.createElement("div");
      files.className = "result-files";
      for (const file of state.files) {
        const item = document.createElement("span");
        item.textContent = `${file.name} · ${formatSize(file.size)}`;
        files.appendChild(item);
      }
      result.appendChild(files);
    }
    if (state.warnings && state.warnings.length) {
      const warning = document.createElement("div");
      warning.textContent = state.warnings.join("\n");
      result.appendChild(warning);
    }
  }

  async function startExport() {
    if (!currentInfo || exportRunning) return;
    const options = selectedOptions();
    if (!Object.values(options).some(Boolean)) {
      toast("请至少勾选一个导出项目。", "error");
      return;
    }
    exportRunning = true;
    activeId = currentInfo.id;
    $("exportResult").hidden = true;
    $("progressArea").hidden = false;
    $("progressBar").style.width = "0%";
    $("progressValue").textContent = "0%";
    $("progressMessage").textContent = "准备导出……";
    setAppStatus("busy", "导出中");
    optionInputs.forEach(input => { input.disabled = true; });
    searchButton.disabled = true;
    updateExportButton();
    try {
      await api("/api/export", { method: "POST", body: JSON.stringify({ id: currentInfo.id, options }) });
      pollTimer = setTimeout(pollExport, 450);
    } catch (error) {
      finishExport({ error: error.message, progress: 0, message: "导出失败", files: [], warnings: [] });
    }
  }

  async function pollExport() {
    try {
      const state = await api("/api/state");
      setProgress(state);
      if (state.running) {
        pollTimer = setTimeout(pollExport, 550);
      } else {
        finishExport(state);
      }
    } catch (error) {
      pollTimer = setTimeout(pollExport, 1200);
    }
  }

  async function finishExport(state) {
    clearTimeout(pollTimer);
    exportRunning = false;
    optionInputs.forEach(input => { input.disabled = false; });
    searchButton.disabled = false;
    if (currentInfo) renderComponent(currentInfo);
    updateExportButton();
    showExportResult(state);
    await loadHistory();
    if (state.error) {
      setAppStatus("error", "导出失败");
      toast(state.error, "error", "导出未完成");
      return;
    }
    setAppStatus("", "已完成");
    const stepFile = (state.files || []).find(file => file.kind === "step");
    if (stepFile && state.id) {
      toast("STEP 与所选文件已保存，正在打开模型预览。", "success", "导出完成");
      await preview(state.id);
    } else {
      toast(state.message || "导出完成。", "success");
    }
  }

  async function preview(id) {
    activeId = id;
    $("openFolder").disabled = false;
    $("viewerTitle").textContent = `${id} · 3D 模型`;
    $("viewerSubtitle").textContent = "由 OpenCascade 解析的真实 STEP B-rep 几何";
    $("viewerModelBadge").hidden = false;
    $("outputPath").textContent = `%USERPROFILE%\\LCSC2AD_Output\\${id}\\${id}.step`;
    document.querySelectorAll(".history-item").forEach(item => item.classList.toggle("active", item.dataset.id === id));
    try {
      await window.StepViewer.loadStep(apiUrl(`/api/step/${encodeURIComponent(id)}`));
    } catch (error) {
      console.error("STEP preview:", error);
    }
  }

  async function loadHistory() {
    try {
      const value = await api("/api/history");
      const list = $("historyList");
      list.replaceChildren();
      if (!value.items.length) {
        const empty = document.createElement("div");
        empty.className = "history-empty";
        empty.textContent = "导出的器件会显示在这里";
        list.appendChild(empty);
        return;
      }
      for (const item of value.items) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = `history-item${activeId === item.id ? " active" : ""}`;
        button.dataset.id = item.id;
        const icon = document.createElement("span");
        icon.className = "history-icon";
        icon.innerHTML = '<svg viewBox="0 0 20 20"><path d="m10 2 7 4v8l-7 4-7-4V6Zm-7 4 7 4 7-4m-7 4v8" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>';
        const copy = document.createElement("span");
        copy.className = "history-copy";
        const title = document.createElement("strong");
        title.textContent = item.id;
        const detail = document.createElement("small");
        const total = item.files.reduce((sum, file) => sum + file.size, 0);
        const hasStep = item.files.some(file => file.kind === "step");
        detail.textContent = `${item.files.length} 个文件 · ${formatSize(total)}${hasStep ? " · 点击预览" : ""}`;
        copy.append(title, detail);
        const formats = document.createElement("span");
        formats.className = "history-formats";
        for (const file of item.files.slice(0, 3)) {
          const tag = document.createElement("i");
          tag.textContent = { step: "3D", pcblib: "PCB", schlib: "SCH", datasheet: "PDF" }[file.kind];
          formats.appendChild(tag);
        }
        button.append(icon, copy, formats);
        button.addEventListener("click", async () => {
          activeId = item.id;
          $("openFolder").disabled = false;
          $("outputPath").textContent = `%USERPROFILE%\\LCSC2AD_Output\\${item.id}`;
          document.querySelectorAll(".history-item").forEach(entry => entry.classList.toggle("active", entry === button));
          if (hasStep) await preview(item.id);
          else toast("该记录没有 STEP，可点击“打开目录”查看导出文件。", "info");
        });
        list.appendChild(button);
      }
    } catch (error) {
      console.error("History:", error);
    }
  }

  async function openOutputFolder() {
    if (!activeId) return;
    try { await api("/api/open", { method: "POST", body: JSON.stringify({ id: activeId }) }); }
    catch (error) { toast(error.message, "error", "无法打开目录"); }
  }

  optionInputs.forEach(input => input.addEventListener("change", updateExportButton));
  searchForm.addEventListener("submit", search);
  exportButton.addEventListener("click", startExport);
  $("clearSearch").addEventListener("click", () => { searchInput.value = ""; searchInput.focus(); });
  $("selectRecommended").addEventListener("click", () => {
    $("optionStep").checked = !$("optionStep").disabled;
    $("optionPcblib").checked = true;
    $("optionSchlib").checked = false;
    $("optionDatasheet").checked = false;
    updateExportButton();
  });
  $("refreshHistory").addEventListener("click", loadHistory);
  $("openFolder").addEventListener("click", openOutputFolder);
  $("retryPreview").addEventListener("click", () => { if (activeId) preview(activeId); });
  document.addEventListener("keydown", event => {
    if (event.target.tagName === "INPUT") return;
    if (event.key.toLowerCase() === "f") window.StepViewer.fitView();
    if (event.key.toLowerCase() === "w") window.StepViewer.toggleWireframe();
    if (event.key.toLowerCase() === "r") window.StepViewer.toggleRotation();
  });

  updateExportButton();
  loadHistory();
})();
