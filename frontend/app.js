/**
 * Frontend Application Logic for Secure IoT Blockchain Monitoring Dashboard
 * Pure Vanilla JavaScript (zero external build dependencies).
 */

// Application State
let chainBlocks = [];
let alertsHistory = [];
let rejectedHistory = [];
let registeredDevices = [];
let isSimRunning = false;
let ws = null;
let validationReport = { is_valid: true, invalid_block_index: null };

// Multi-color palette for device lines on the chart
const DEVICE_COLORS = {
  "TEMP-LIVINGROOM": "#3b82f6",
  "TEMP-KITCHEN": "#f59e0b",
  "TEMP-FRIDGE": "#8b5cf6",
  "SIMULATOR-01": "#10b981",
  "CSV-IMPORT": "#ec4899",
  "DEFAULT": "#06b6d4"
};

// --- INITIALIZATION ---
document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDragAndDrop();
  initWebSocket();
  fetchInitialData();
  window.addEventListener("resize", drawChart);
});

// --- THEME SWITCHER ---
function initTheme() {
  const savedTheme = localStorage.getItem("iotchain-theme") || "dark";
  document.documentElement.setAttribute("data-theme", savedTheme);
}

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme");
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("iotchain-theme", next);
  drawChart();
}

// --- WEBSOCKET CONNECTION ---
function initWebSocket() {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${proto}//${window.location.host}/ws`;
  const indicator = document.getElementById("ws-indicator");

  try {
    ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      indicator.className = "badge badge-valid";
      indicator.textContent = "● WS Live Connected";
    };

    ws.onclose = () => {
      indicator.className = "badge badge-danger";
      indicator.textContent = "○ WS Disconnected (Reconnecting...)";
      setTimeout(initWebSocket, 3000);
    };

    ws.onerror = (err) => {
      console.warn("WebSocket error:", err);
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        handleWsEvent(msg);
      } catch (e) {
        console.error("Failed to parse WS message", e);
      }
    };
  } catch (e) {
    console.error("WS init exception", e);
  }
}

function handleWsEvent(msg) {
  const event = msg.event;
  const data = msg.data;

  if (event === "init_state") {
    isSimRunning = data.simulator_running;
    updateSimButtonText();
    fetchChain();
    fetchAlerts();
    fetchRejected();
    loadDevices();
    checkConsensus();
  } else if (event === "new_block") {
    chainBlocks.push(data);
    showMiningIndicator(data.nonce, data.mining_duration_ms);
    auditChain();
    renderBlocksTable();
    updateStatCards();
    drawChart();
    loadDevices();
  } else if (event === "rejected") {
    rejectedHistory.unshift(data);
    renderRejectedList();
    updateStatCards();
  } else if (event === "alert") {
    alertsHistory.unshift(data);
    renderAlertsList();
    updateStatCards();
  } else if (event === "tampered") {
    auditChain();
    fetchChain();
  } else if (event === "repaired") {
    auditChain();
    fetchChain();
  } else if (event === "chain_status") {
    validationReport = data;
    renderStatusBanner();
  }
}

// Temporary banner animation for mining
function showMiningIndicator(nonces, durationMs) {
  const bar = document.getElementById("mining-indicator");
  const stats = document.getElementById("mining-stats");
  bar.style.display = "flex";
  stats.textContent = `Mined with nonce #${nonces} in ${durationMs || 10} ms`;
  setTimeout(() => {
    bar.style.display = "none";
  }, 2200);
}

// --- API DATA FETCHING ---
async function fetchInitialData() {
  await Promise.all([
    fetchChain(),
    auditChain(),
    fetchAlerts(),
    fetchRejected(),
    loadDevices(),
    checkConsensus(),
    checkSimStatus()
  ]);
}

async function fetchChain() {
  try {
    const res = await fetch("/api/v1/chain");
    const json = await res.json();
    chainBlocks = json.chain || [];
    renderBlocksTable();
    updateStatCards();
    drawChart();
  } catch (e) {
    console.error("Failed to fetch chain", e);
  }
}

async function auditChain() {
  try {
    const res = await fetch("/api/v1/validate");
    validationReport = await res.json();
    renderStatusBanner();
    renderBlocksTable(); // Update invalid status rows
  } catch (e) {
    console.error("Failed to audit chain", e);
  }
}

async function fetchAlerts() {
  try {
    const res = await fetch("/api/v1/alerts");
    const json = await res.json();
    alertsHistory = (json.alerts || []).reverse();
    renderAlertsList();
  } catch (e) {
    console.error("Failed to fetch alerts", e);
  }
}

async function fetchRejected() {
  try {
    const res = await fetch("/api/v1/rejected");
    const json = await res.json();
    rejectedHistory = (json.rejected || []).reverse();
    renderRejectedList();
  } catch (e) {
    console.error("Failed to fetch rejected messages", e);
  }
}

async function loadDevices() {
  try {
    const res = await fetch("/api/v1/devices");
    const json = await res.json();
    registeredDevices = json.devices || [];
    renderDevicesList();
    updateStatCards();
  } catch (e) {
    console.error("Failed to fetch devices", e);
  }
}

async function checkSimStatus() {
  try {
    const res = await fetch("/api/v1/simulate/status");
    const json = await res.json();
    isSimRunning = json.running;
    updateSimButtonText();
  } catch (e) {
    console.error("Failed to check simulator status", e);
  }
}

// --- RENDER FUNCTIONS ---

function renderStatusBanner() {
  const banner = document.getElementById("status-banner");
  const icon = document.getElementById("banner-icon");
  const text = document.getElementById("banner-text");
  const meta = document.getElementById("banner-meta");

  if (validationReport.is_valid) {
    banner.className = "banner-valid";
    icon.textContent = "✔";
    text.textContent = `BLOCKCHAIN INTEGRITY VALID — All ${chainBlocks.length} blocks verified cryptographically`;
    meta.textContent = "No discrepancies detected";
  } else {
    banner.className = "banner-invalid";
    icon.textContent = "🚨";
    const idx = validationReport.invalid_block_index;
    const errType = validationReport.error_type || "HASH_MISMATCH";
    text.textContent = `BLOCKCHAIN INTEGRITY COMPROMISED at Block #${idx}! [${errType}]: ${validationReport.error_message || "Data mismatch"}`;
    meta.textContent = "Action Required: Re-mine or restore consensus";
  }
}

function updateStatCards() {
  document.getElementById("stat-blocks").textContent = chainBlocks.length;
  
  const onlineCount = registeredDevices.filter(d => d.is_online).length;
  document.getElementById("stat-devices").textContent = onlineCount;
  document.getElementById("stat-devices-sub").textContent = `${registeredDevices.length} registered total`;

  document.getElementById("stat-alerts").textContent = alertsHistory.length;
  document.getElementById("stat-rejected").textContent = rejectedHistory.length;

  // Temperature calculations
  const temps = chainBlocks
    .map(b => b.data && b.data.temperature !== undefined ? parseFloat(b.data.temperature) : null)
    .filter(t => t !== null && !isNaN(t));

  if (temps.length > 0) {
    const min = Math.min(...temps).toFixed(1);
    const max = Math.max(...temps).toFixed(1);
    const avg = (temps.reduce((a, b) => a + b, 0) / temps.length).toFixed(1);
    document.getElementById("stat-temp").textContent = `${min}° / ${max}° / ${avg}°C`;
  } else {
    document.getElementById("stat-temp").textContent = "-- / -- / --";
  }

  document.getElementById("ledger-count-badge").textContent = `${chainBlocks.length} Blocks`;
  document.getElementById("alerts-count-badge").textContent = alertsHistory.length;
  document.getElementById("rejected-count-badge").textContent = rejectedHistory.length;
}

function renderBlocksTable() {
  const tbody = document.getElementById("blocks-tbody");
  tbody.innerHTML = "";

  const filterHash = document.getElementById("filter-hash").value.toLowerCase().trim();
  const filterDev = document.getElementById("filter-device").value;
  const filterStatus = document.getElementById("filter-status").value;
  const minTemp = parseFloat(document.getElementById("filter-min-temp").value);
  const maxTemp = parseFloat(document.getElementById("filter-max-temp").value);

  const invalidIndex = validationReport.is_valid ? -1 : validationReport.invalid_block_index;

  // Render in reverse chronological order (newest first)
  const displayList = [...chainBlocks].reverse();

  displayList.forEach(block => {
    const data = block.data || {};
    const dev = data.device_id || (block.index === 0 ? "SYSTEM" : "UNKNOWN");
    const temp = data.temperature !== undefined ? `${data.temperature} °C` : "--";
    const hum = data.humidity !== undefined ? `${data.humidity} %` : "--";

    const isTampered = (!validationReport.is_valid && block.index >= invalidIndex) || data.TAMPERED;

    // Apply Filter conditions
    if (filterHash && !block.hash.toLowerCase().includes(filterHash) && !block.previous_hash.toLowerCase().includes(filterHash)) {
      return;
    }
    if (filterDev && dev !== filterDev) {
      return;
    }
    if (filterStatus === "valid" && isTampered) return;
    if (filterStatus === "tampered" && !isTampered) return;

    if (!isNaN(minTemp) && data.temperature !== undefined && parseFloat(data.temperature) < minTemp) return;
    if (!isNaN(maxTemp) && data.temperature !== undefined && parseFloat(data.temperature) > maxTemp) return;

    const tr = document.createElement("tr");
    if (isTampered) {
      tr.className = "tampered-row";
    }

    const shortPrev = block.previous_hash === "0".repeat(64) ? "000... (Genesis)" : `${block.previous_hash.slice(0, 8)}...${block.previous_hash.slice(-4)}`;
    const shortHash = `${block.hash.slice(0, 8)}...${block.hash.slice(-4)}`;

    const statusBadge = isTampered
      ? '<span class="badge badge-tampered">TAMPERED</span>'
      : '<span class="badge badge-valid">VALID</span>';

    const sigStatus = block.source === "csv"
      ? '<span class="badge badge-info">CSV Import</span>'
      : block.index === 0
      ? '<span class="badge badge-info">Genesis</span>'
      : '<span class="badge badge-valid">HMAC-SHA256</span>';

    tr.innerHTML = `
      <td><strong>#${block.index}</strong></td>
      <td><span style="color: ${DEVICE_COLORS[dev] || DEVICE_COLORS.DEFAULT}; font-weight: 600;">${dev}</span></td>
      <td>${temp}</td>
      <td>${hum}</td>
      <td title="${block.previous_hash}">${shortPrev}</td>
      <td title="${block.hash}"><code class="hash-link">${shortHash}</code></td>
      <td>${block.nonce}</td>
      <td><span class="badge badge-info">${block.source || "sensor"}</span></td>
      <td>${statusBadge}</td>
      <td>
        ${block.index > 0 ? `<button class="btn btn-sm btn-danger" onclick="tamperBlock(${block.index})">Tamper</button>` : `<span style="color:var(--text-muted);font-size:0.75rem;">Genesis</span>`}
      </td>
    `;
    tbody.appendChild(tr);
  });
}

function renderAlertsList() {
  const container = document.getElementById("alerts-list");
  if (alertsHistory.length === 0) {
    container.innerHTML = '<div style="color: var(--text-muted); font-size: 0.85rem; text-align: center; padding: 20px;">No alerts triggered yet.</div>';
    return;
  }
  container.innerHTML = "";
  alertsHistory.slice(0, 30).forEach(alert => {
    const div = document.createElement("div");
    const sevClass = alert.severity === "critical" ? "event-danger" : "event-warning";
    div.className = `event-item ${sevClass}`;
    const dateStr = new Date(alert.timestamp * 1000).toLocaleTimeString();
    div.innerHTML = `
      <div class="event-meta">
        <span><strong>${alert.rule_name}</strong> (${alert.device_id})</span>
        <span>${dateStr} (Block #${alert.block_index})</span>
      </div>
      <div>${alert.message}</div>
    `;
    container.appendChild(div);
  });
}

function renderRejectedList() {
  const container = document.getElementById("rejected-list");
  if (rejectedHistory.length === 0) {
    container.innerHTML = '<div style="color: var(--text-muted); font-size: 0.85rem; text-align: center; padding: 20px;">No unauthorized or invalid messages detected.</div>';
    return;
  }
  container.innerHTML = "";
  rejectedHistory.slice(0, 30).forEach(rej => {
    const div = document.createElement("div");
    div.className = "event-item event-danger";
    const dateStr = new Date(rej.timestamp * 1000).toLocaleTimeString();
    div.innerHTML = `
      <div class="event-meta">
        <span><strong>${rej.device_id}</strong> <span class="badge badge-tampered">${rej.error_code}</span></span>
        <span>${dateStr}</span>
      </div>
      <div>${rej.reason}</div>
    `;
    container.appendChild(div);
  });
}

function renderDevicesList() {
  const container = document.getElementById("devices-list");
  container.innerHTML = "";
  if (registeredDevices.length === 0) {
    container.innerHTML = '<div style="color: var(--text-muted); font-size: 0.85rem; text-align: center; padding: 20px;">No registered devices.</div>';
    return;
  }
  registeredDevices.forEach(dev => {
    const div = document.createElement("div");
    div.className = "event-item event-info";
    const isOnline = dev.is_online;
    const statusBadge = isOnline ? '<span class="badge badge-valid">ONLINE</span>' : '<span class="badge badge-warning">OFFLINE</span>';
    const lastSeenText = dev.last_seen_timestamp ? new Date(dev.last_seen_timestamp * 1000).toLocaleTimeString() : "Never";
    
    div.innerHTML = `
      <div class="event-meta">
        <strong style="color: ${DEVICE_COLORS[dev.device_id] || DEVICE_COLORS.DEFAULT};">${dev.device_id}</strong>
        ${statusBadge}
      </div>
      <div style="font-size: 0.8rem; color: var(--text-muted);">
        Location: ${dev.metadata?.location || "Unspecified"} | Last Seen: ${lastSeenText}
      </div>
    `;
    container.appendChild(div);
  });
}

// --- CANVAS TELEMETRY CHART ---
function drawChart() {
  const canvas = document.getElementById("telemetryChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  // Handle HiDPI displays
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.scale(dpr, dpr);

  const width = rect.width;
  const height = rect.height;

  // Background
  const isDark = document.documentElement.getAttribute("data-theme") === "dark";
  ctx.clearRect(0, 0, width, height);

  // Group readings by device
  const series = {};
  const validBlocks = chainBlocks.filter(b => b.data && b.data.temperature !== undefined);

  if (validBlocks.length === 0) {
    ctx.fillStyle = isDark ? "#64748b" : "#94a3b8";
    ctx.font = "14px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Waiting for telemetry readings...", width / 2, height / 2);
    return;
  }

  // Get last 40 readings
  const recent = validBlocks.slice(-40);
  let minT = 0, maxT = 40;
  recent.forEach(b => {
    const t = parseFloat(b.data.temperature);
    if (!isNaN(t)) {
      minT = Math.min(minT, t);
      maxT = Math.max(maxT, t);
    }
    const dev = b.data.device_id || "CSV-IMPORT";
    if (!series[dev]) series[dev] = [];
    series[dev].push({
      index: b.index,
      temp: t,
      time: b.timestamp,
      isTampered: b.data.TAMPERED || false
    });
  });

  minT = Math.floor(minT - 2);
  maxT = Math.ceil(maxT + 2);
  const padding = { top: 20, right: 30, bottom: 30, left: 45 };
  const graphWidth = width - padding.left - padding.right;
  const graphHeight = height - padding.top - padding.bottom;

  // Grid lines
  ctx.strokeStyle = isDark ? "#334155" : "#e2e8f0";
  ctx.lineWidth = 1;
  ctx.font = "10px monospace";
  ctx.fillStyle = isDark ? "#94a3b8" : "#64748b";
  ctx.textAlign = "right";

  const ySteps = 4;
  for (let i = 0; i <= ySteps; i++) {
    const val = minT + (i * (maxT - minT) / ySteps);
    const y = padding.top + graphHeight - (i * (graphHeight / ySteps));
    ctx.beginPath();
    ctx.moveTo(padding.left, y);
    ctx.lineTo(width - padding.right, y);
    ctx.stroke();
    ctx.fillText(`${val.toFixed(0)}°C`, padding.left - 6, y + 3);
  }

  // Draw series for each device
  Object.keys(series).forEach(dev => {
    const pts = series[dev];
    if (pts.length === 0) return;

    const color = DEVICE_COLORS[dev] || DEVICE_COLORS.DEFAULT;
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.5;
    ctx.beginPath();

    pts.forEach((p, idx) => {
      const x = padding.left + (idx * (graphWidth / Math.max(1, pts.length - 1)));
      const normY = (p.temp - minT) / (maxT - minT);
      const y = padding.top + graphHeight - (normY * graphHeight);

      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();

    // Data points & highlight alerts/tampered
    pts.forEach((p, idx) => {
      const x = padding.left + (idx * (graphWidth / Math.max(1, pts.length - 1)));
      const normY = (p.temp - minT) / (maxT - minT);
      const y = padding.top + graphHeight - (normY * graphHeight);

      ctx.beginPath();
      if (p.isTampered) {
        ctx.fillStyle = "#ef4444";
        ctx.arc(x, y, 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#ffffff";
        ctx.stroke();
      } else {
        ctx.fillStyle = color;
        ctx.arc(x, y, 3.5, 0, Math.PI * 2);
        ctx.fill();
      }
    });
  });
}

// --- CSV IMPORT LOGIC ---
function initDragAndDrop() {
  const dropzone = document.getElementById("csv-dropzone");
  ['dragenter', 'dragover'].forEach(name => {
    dropzone.addEventListener(name, (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });
  });
  ['dragleave', 'drop'].forEach(name => {
    dropzone.addEventListener(name, (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
    });
  });
  dropzone.addEventListener('drop', (e) => {
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      document.getElementById('csv-file-input').files = files;
      uploadCsvFile();
    }
  });
}

function handleFileSelect(e) {
  if (e.target.files.length > 0) {
    uploadCsvFile();
  }
}

async function uploadCsvFile() {
  const fileInput = document.getElementById("csv-file-input");
  const devInput = document.getElementById("csv-device-id");
  const deviceId = devInput.value.trim() || "CSV-IMPORT";

  if (!fileInput.files || fileInput.files.length === 0) {
    alert("Please select or drop a CSV file first.");
    return;
  }

  const file = fileInput.files[0];
  const formData = new FormData();
  formData.append("file", file);
  formData.append("device_id", deviceId);

  try {
    const res = await fetch("/api/v1/import-csv", {
      method: "POST",
      body: formData
    });
    const json = await res.json();
    if (res.ok) {
      alert(`Success! Imported and blockchained ${json.imported_rows} sensor rows under '${json.device_id}'.`);
      fileInput.value = "";
      fetchChain();
    } else {
      alert(`Import error: ${json.detail}`);
    }
  } catch (e) {
    alert(`Failed to upload CSV: ${e}`);
  }
}

// Load pre-packaged sample CSV data
async function loadSampleCsvData() {
  const sampleCsv = `timestamp;temperature;humidity;counter;sensor
1700000000;21,4;48,2;101;CSV-SAMPLE
1700000005;22,1;47,8;102;CSV-SAMPLE
1700000010;22,8;46,5;103;CSV-SAMPLE
1700000015;23,5;45,0;104;CSV-SAMPLE
1700000020;31,2;42,1;105;CSV-SAMPLE`;

  const formData = new FormData();
  formData.append("csv_raw_text", sampleCsv);
  formData.append("device_id", "CSV-SAMPLE");

  try {
    const res = await fetch("/api/v1/import-csv", {
      method: "POST",
      body: formData
    });
    const json = await res.json();
    if (res.ok) {
      alert(`Loaded 5 sample sensor rows (with European decimals and semicolons) into the blockchain!`);
      fetchChain();
    } else {
      alert(`Error loading sample data: ${json.detail}`);
    }
  } catch (e) {
    alert(`Request error: ${e}`);
  }
}

// --- ATTACK SIMULATION & REPAIR LAB ---
async function tamperBlock(index) {
  try {
    const res = await fetch(`/api/v1/tamper/${index}`, { method: "POST" });
    const json = await res.json();
    if (res.ok) {
      alert(`🚨 Attacked Block #${index}! The payload was altered without updating the Proof-of-Work hash. Check the top banner and table.`);
      auditChain();
      fetchChain();
    } else {
      alert(`Tamper error: ${json.detail}`);
    }
  } catch (e) {
    alert(`Request failed: ${e}`);
  }
}

function tamperTargetBlock() {
  const idx = parseInt(document.getElementById("tamper-target-input").value);
  if (isNaN(idx) || idx <= 0) {
    alert("Please enter a valid block index > 0.");
    return;
  }
  tamperBlock(idx);
}

function updateDifficultyDisplay(val) {
  document.getElementById("difficulty-val").textContent = val;
}

async function repairBlockchain() {
  const fromIdx = parseInt(document.getElementById("tamper-target-input").value) || 1;
  const diff = parseInt(document.getElementById("difficulty-slider").value) || 3;
  const output = document.getElementById("repair-stats-output");

  output.style.display = "block";
  output.innerHTML = `<em>Re-mining chain from Block #${fromIdx} with difficulty ${diff} (${'0'.repeat(diff)})...</em>`;

  try {
    const res = await fetch("/api/v1/repair", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ from_index: fromIdx, difficulty: diff })
    });
    const json = await res.json();
    if (res.ok) {
      output.innerHTML = `
        <strong>✔ Repair Completed Successfully!</strong><br>
        • Repaired Blocks: <strong>${json.repaired_blocks}</strong><br>
        • Total Nonce Iterations: <strong>${json.total_nonces.toLocaleString()} hashes</strong><br>
        • Elapsed Mining Time: <strong>${json.elapsed_ms} ms</strong><br>
        • Difficulty Target: <strong>${json.difficulty} zeros</strong><br>
        <span style="color: var(--text-muted);">Conclusion: As difficulty rises, forging historical blocks becomes mathematically and computationally prohibitive.</span>
      `;
      auditChain();
      fetchChain();
    } else {
      output.textContent = `Repair failed: ${json.detail}`;
    }
  } catch (e) {
    output.textContent = `Repair error: ${e}`;
  }
}

// --- MULTI-NODE CONSENSUS SIMULATION ---
async function checkConsensus() {
  try {
    const res = await fetch("/api/v1/consensus");
    const json = await res.json();
    renderConsensus(json);
  } catch (e) {
    console.error("Failed to check consensus", e);
  }
}

function renderConsensus(data) {
  const container = document.getElementById("consensus-nodes-container");
  container.innerHTML = "";

  (data.nodes || []).forEach(node => {
    const isRogue = (data.rogue_nodes || []).includes(node.node_name) || !node.is_valid;
    const box = document.createElement("div");
    box.className = `node-box ${isRogue ? 'rogue' : ''}`;
    const statusPill = isRogue
      ? '<span class="badge badge-tampered">ROGUE / DIVERGENT</span>'
      : '<span class="badge badge-valid">AGREES WITH MAJORITY</span>';

    const shortHash = node.tip_hash ? `${node.tip_hash.slice(0, 10)}...` : "Empty";

    box.innerHTML = `
      <div style="display: flex; justify-content: space-between; margin-bottom: 6px;">
        <strong>${node.node_name}</strong>
        ${statusPill}
      </div>
      <div>Blocks: <strong>${node.block_count}</strong></div>
      <div>Tip Hash: <code>${shortHash}</code></div>
      ${isRogue ? `<div style="color:var(--danger);font-size:0.75rem;margin-top:4px;">Error: ${node.error_message || "Hash mismatch"}</div>` : ""}
    `;
    container.appendChild(box);
  });
}

async function tamperConsensusNode(nodeIdx) {
  try {
    const res = await fetch(`/api/v1/consensus/tamper-node/${nodeIdx}`, { method: "POST" });
    const json = await res.json();
    checkConsensus();
    alert(`Tampered with Replica Node ${nodeIdx}! Notice the consensus status.`);
  } catch (e) {
    alert(`Error: ${e}`);
  }
}

async function resolveConsensus() {
  try {
    const res = await fetch("/api/v1/consensus/resolve", { method: "POST" });
    const json = await res.json();
    checkConsensus();
    alert(json.message);
  } catch (e) {
    alert(`Error: ${e}`);
  }
}

// --- VIRTUAL BUILT-IN SENSOR TOGGLE ---
async function toggleVirtualSensor() {
  const endpoint = isSimRunning ? "/api/v1/simulate/stop" : "/api/v1/simulate/start";
  try {
    const res = await fetch(endpoint, { method: "POST" });
    const json = await res.json();
    isSimRunning = json.running;
    updateSimButtonText();
  } catch (e) {
    alert(`Simulator toggle failed: ${e}`);
  }
}

function updateSimButtonText() {
  const btn = document.getElementById("btn-toggle-sim");
  if (isSimRunning) {
    btn.className = "btn btn-danger";
    btn.textContent = "⏹ Stop Built-in Sensor";
  } else {
    btn.className = "btn btn-primary";
    btn.textContent = "▶ Start Built-in Sensor";
  }
}

// --- UTILITY & EXPORTS ---
function applyFilters() {
  renderBlocksTable();
}

function resetFilters() {
  document.getElementById("filter-hash").value = "";
  document.getElementById("filter-device").value = "";
  document.getElementById("filter-status").value = "";
  document.getElementById("filter-min-temp").value = "";
  document.getElementById("filter-max-temp").value = "";
  renderBlocksTable();
}

async function exportChainJson() {
  try {
    const res = await fetch("/api/v1/export");
    const json = await res.json();
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(json, null, 2));
    const dlAnchor = document.createElement("a");
    dlAnchor.setAttribute("href", dataStr);
    dlAnchor.setAttribute("download", `iotchain_export_${Date.now()}.json`);
    dlAnchor.click();
  } catch (e) {
    alert(`Export failed: ${e}`);
  }
}

async function exportChainCsv() {
  try {
    const res = await fetch("/api/v1/export/csv");
    if (res.status === 409) {
      const err = await res.json();
      alert(`⚠️ Export blocked: Blockchain integrity verification failed.\n\n${err.detail || "Tampering detected in chain."}`);
      return;
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      alert(`Export failed (${res.status}): ${err.detail || res.statusText}`);
      return;
    }

    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const dlAnchor = document.createElement("a");
    dlAnchor.setAttribute("href", url);
    dlAnchor.setAttribute("download", "recovered_sensor_data.csv");
    document.body.appendChild(dlAnchor);
    dlAnchor.click();
    dlAnchor.remove();
    window.URL.revokeObjectURL(url);

    alert("✅ Success: Sensor CSV recovered and downloaded as 'recovered_sensor_data.csv'!");
  } catch (e) {
    alert(`Export failed: ${e}`);
  }
}
