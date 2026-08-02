const REFRESH_MS = 3000;

const fmtMs = (n) => `${n.toFixed(1)}ms`;
const fmtUsd = (n) => `$${n.toFixed(6)}`;

let latencyChart = null;

function average(samples) {
  if (!samples.length) return 0;
  return samples.reduce((a, b) => a + b, 0) / samples.length;
}

function renderSummary(summary) {
  document.getElementById("hit-rate").textContent = `${summary.hit_rate_pct.toFixed(1)}%`;
  document.getElementById("total-requests").textContent = summary.total_requests;
  document.getElementById("exact-hits").textContent = summary.exact_hits;
  document.getElementById("semantic-hits").textContent = summary.semantic_hits;
  document.getElementById("misses").textContent = summary.misses;
  document.getElementById("cost-saved").textContent = fmtUsd(summary.estimated_cost_saved_usd);
  document.getElementById("pruner-count").textContent = summary.pruner
    ? summary.pruner.pruned_count
    : "—";
}

function renderTopQueries(rows) {
  const tbody = document.querySelector("#top-queries-table tbody");
  const empty = document.getElementById("top-queries-empty");
  tbody.innerHTML = "";
  if (!rows.length) {
    empty.style.display = "block";
    return;
  }
  empty.style.display = "none";
  for (const row of rows) {
    const tr = document.createElement("tr");
    const query = document.createElement("td");
    query.textContent = row.query;
    const count = document.createElement("td");
    count.textContent = row.count;
    tr.append(query, count);
    tbody.appendChild(tr);
  }
}

function renderLatencyChart(samples) {
  const labels = ["Exact (L1)", "Semantic (L2)", "Miss (LLM)"];
  const data = [
    average(samples.exact || []),
    average(samples.semantic || []),
    average(samples.none || []),
  ];

  if (!latencyChart) {
    const ctx = document.getElementById("latency-chart");
    latencyChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Avg latency (ms)",
            data,
            backgroundColor: ["#4f9dff", "#3fd68e", "#ffb454"],
            borderRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, ticks: { color: "#8b98a5" }, grid: { color: "#232d38" } },
          x: { ticks: { color: "#8b98a5" }, grid: { display: false } },
        },
      },
    });
  } else {
    latencyChart.data.datasets[0].data = data;
    latencyChart.update();
  }
}

async function refresh() {
  try {
    const [summary, topQueries, latency] = await Promise.all([
      fetch("/api/stats/summary").then((r) => r.json()),
      fetch("/api/stats/top-queries?limit=10").then((r) => r.json()),
      fetch("/api/stats/latency-comparison").then((r) => r.json()),
    ]);
    renderSummary(summary);
    renderTopQueries(topQueries);
    renderLatencyChart(latency);
  } catch (err) {
    console.error("dashboard refresh failed", err);
  }
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function describeResult(data) {
  if (data.cache_hit === "exact") {
    return { label: "Redis — L1 exact match", cls: "badge-exact" };
  }
  if (data.cache_hit === "semantic") {
    return { label: "Semantic search — L2 vector match", cls: "badge-semantic" };
  }
  if (data.source === "coalesced") {
    return { label: "Coalesced — piggybacked on a concurrent request", cls: "badge-semantic" };
  }
  const model = (data.source || "").replace("llm_", "");
  return { label: `Cache miss — called ${model || "the LLM"}`, cls: "badge-miss" };
}

function renderTryResult(data) {
  const badge = describeResult(data);
  const similarity =
    data.similarity_score != null ? ` · similarity ${data.similarity_score.toFixed(3)}` : "";
  const costLine =
    data.cost_saved_usd > 0
      ? `<strong>${fmtUsd(data.cost_saved_usd)} saved</strong> by not calling the LLM`
      : "No LLM call avoided this time.";

  const tryResult = document.getElementById("try-result");
  tryResult.innerHTML = `
    <span class="badge ${badge.cls}">${badge.label}</span>
    <div class="try-answer">${escapeHtml(data.answer)}</div>
    <div class="try-meta">${fmtMs(data.latency_ms)}${similarity} · ${costLine}</div>
  `;
  tryResult.style.display = "block";
}

function renderTryError(message) {
  const tryResult = document.getElementById("try-result");
  tryResult.innerHTML = `<span class="badge badge-miss">Error</span><div class="try-answer">${escapeHtml(message)}</div>`;
  tryResult.style.display = "block";
}

document.getElementById("try-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.getElementById("try-input");
  const submitButton = document.getElementById("try-submit");
  const query = input.value.trim();
  if (!query) return;

  submitButton.disabled = true;
  submitButton.textContent = "Asking…";
  try {
    const res = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    const data = await res.json();
    if (!res.ok) {
      renderTryError(data.detail || `Request failed (${res.status})`);
    } else {
      renderTryResult(data);
      refresh(); // reflect this query in the stats panels immediately
    }
  } catch (err) {
    renderTryError(err.message);
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Ask";
  }
});

refresh();
setInterval(refresh, REFRESH_MS);
