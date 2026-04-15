const state = {
  events: [],
  selectedEventId: null,
};

async function getJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json();
}

function scoreTone(score) {
  if (score >= 80) return "high";
  if (score >= 60) return "medium";
  return "low";
}

function impactBars(impacts) {
  return Object.entries(impacts)
    .map(
      ([key, value]) => `
        <div class="impact-row">
          <span>${key}</span>
          <div class="impact-track"><div class="impact-fill" style="width:${value}%"></div></div>
          <strong>${value}</strong>
        </div>
      `,
    )
    .join("");
}

function renderMetrics(overview) {
  const metrics = [
    ["Active events", overview.active_events],
    ["Ingested articles", overview.ingested_articles],
    ["Official sources", overview.official_sources],
    ["Avg evidence", overview.average_evidence_score],
  ];
  document.getElementById("metrics").innerHTML = metrics
    .map(
      ([label, value]) => `
        <article class="metric-card">
          <span>${label}</span>
          <strong>${value}</strong>
        </article>
      `,
    )
    .join("");
}

function renderEvents(events) {
  state.events = events;
  const container = document.getElementById("eventsList");
  if (!events.length) {
    container.innerHTML = `<div class="empty">No events match the current filter.</div>`;
    return;
  }

  container.innerHTML = events
    .map(
      (event) => `
        <button class="event-card ${state.selectedEventId === event.id ? "active" : ""}" data-event-id="${event.id}">
          <div class="event-card-top">
            <span class="pill ${scoreTone(event.evidence_score)}">${event.confidence_label} evidence</span>
            <span class="severity">severity ${event.severity}</span>
          </div>
          <h3>${event.title}</h3>
          <p>${event.summary}</p>
          <div class="event-meta">
            <span>${event.category}</span>
            <span>${event.geography}</span>
            <span>${event.article_count} articles</span>
          </div>
        </button>
      `,
    )
    .join("");

  container.querySelectorAll("[data-event-id]").forEach((button) => {
    button.addEventListener("click", async () => {
      state.selectedEventId = button.dataset.eventId;
      renderEvents(state.events);
      await loadEventDetail(button.dataset.eventId);
    });
  });
}

function renderSources(sources) {
  const container = document.getElementById("sourceList");
  container.innerHTML = sources
    .map(
      (source) => `
        <article class="source-card">
          <div>
            <strong>${source.name}</strong>
            <span>${source.source_type}</span>
          </div>
          <div class="source-meta">
            <span class="pill tier-${source.reliability_tier.toLowerCase()}">tier ${source.reliability_tier}</span>
            <span>${source.is_official ? "official" : "media"}</span>
          </div>
        </article>
      `,
    )
    .join("");
}

function renderRuns(runs) {
  const container = document.getElementById("runList");
  if (!runs.length) {
    container.innerHTML = `<div class="empty">No pipeline runs yet.</div>`;
    return;
  }
  container.innerHTML = runs
    .map(
      (run) => `
        <article class="run-card">
          <div class="run-head">
            <strong>${run.provider}</strong>
            <span>${run.status}</span>
          </div>
          <p>${run.articles_stored}/${run.articles_discovered} new or updated articles, ${run.events_built} events built.</p>
          <small>${new Date(run.finished_at).toLocaleString()}</small>
        </article>
      `,
    )
    .join("");
}

function renderAskResult(payload) {
  const container = document.getElementById("askResult");
  if (!payload.matched_events.length) {
    container.className = "ask-result empty";
    container.innerHTML = payload.answer;
    return;
  }
  container.className = "ask-result";
  container.innerHTML = `
    <p class="ask-answer">${payload.answer}</p>
    <div class="citation-block">
      <h3>Matched Events</h3>
      ${payload.matched_events
        .map(
          (event) => `
            <button class="linked-event" data-linked-event="${event.id}">
              <span>${event.title}</span>
              <strong>${event.evidence_score}</strong>
            </button>
          `,
        )
        .join("")}
    </div>
    <div class="citation-block">
      <h3>Citations</h3>
      ${payload.citations
        .map(
          (article) => `
            <a class="citation" href="${article.url}" target="_blank" rel="noreferrer">
              <strong>${article.source_name}</strong>
              <span>${article.title}</span>
            </a>
          `,
        )
        .join("")}
    </div>
  `;

  container.querySelectorAll("[data-linked-event]").forEach((button) => {
    button.addEventListener("click", async () => {
      state.selectedEventId = button.dataset.linkedEvent;
      renderEvents(state.events);
      await loadEventDetail(button.dataset.linkedEvent);
    });
  });
}

async function loadEventDetail(eventId) {
  const event = await getJson(`/api/events/${eventId}`);
  document.getElementById("eventDetail").innerHTML = `
    <div class="detail-header">
      <div>
        <span class="pill ${scoreTone(event.evidence_score)}">${event.confidence_label} evidence</span>
        <h2>${event.title}</h2>
        <p>${event.summary}</p>
      </div>
      <div class="detail-score">
        <span>Evidence</span>
        <strong>${event.evidence_score}</strong>
      </div>
    </div>
    <div class="detail-grid">
      <div>
        <h3>Event profile</h3>
        <ul class="detail-list">
          <li><strong>Category</strong><span>${event.category}</span></li>
          <li><strong>Actors</strong><span>${event.actor_summary}</span></li>
          <li><strong>Geography</strong><span>${event.geography}</span></li>
          <li><strong>Window</strong><span>${new Date(event.started_at).toLocaleString()} - ${new Date(event.updated_at).toLocaleString()}</span></li>
        </ul>
      </div>
      <div>
        <h3>Impact vector</h3>
        <div class="impact-grid">${impactBars(event.impacts)}</div>
      </div>
    </div>
    <div class="detail-columns">
      <div>
        <h3>Claims</h3>
        <div class="claim-list">
          ${event.claims
            .map(
              (claim) => `
                <article class="claim-card">
                  <div class="claim-head">
                    <strong>${claim.actor}</strong>
                    <span>${claim.action}</span>
                  </div>
                  <p>${claim.sentence}</p>
                  <small>${claim.location || "Regional"} | confidence ${claim.confidence}</small>
                </article>
              `,
            )
            .join("")}
        </div>
      </div>
      <div>
        <h3>Supporting articles</h3>
        <div class="article-list">
          ${event.articles
            .map(
              (article) => `
                <a class="article-card" href="${article.url}" target="_blank" rel="noreferrer">
                  <div class="article-head">
                    <strong>${article.source_name}</strong>
                    <span>tier ${article.source_tier}</span>
                  </div>
                  <p>${article.title}</p>
                  <small>${new Date(article.published_at).toLocaleString()}</small>
                </a>
              `,
            )
            .join("")}
        </div>
      </div>
    </div>
  `;
}

async function loadDashboard() {
  const [overview, events, sources, runs] = await Promise.all([
    getJson("/api/overview"),
    getJson("/api/events?limit=20"),
    getJson("/api/sources"),
    getJson("/api/pipeline/runs"),
  ]);
  renderMetrics(overview);
  renderEvents(events);
  renderSources(sources);
  renderRuns(runs);
  document.getElementById("refreshStatus").textContent = overview.brief;
  if (events.length && !state.selectedEventId) {
    state.selectedEventId = events[0].id;
    renderEvents(events);
    await loadEventDetail(events[0].id);
  }
}

async function applyFilters() {
  const category = document.getElementById("categoryFilter").value;
  const q = document.getElementById("searchInput").value.trim();
  const params = new URLSearchParams({ limit: "20" });
  if (category) params.set("category", category);
  if (q) params.set("q", q);
  const events = await getJson(`/api/events?${params.toString()}`);
  renderEvents(events);
}

document.getElementById("searchInput").addEventListener("input", () => {
  applyFilters().catch(console.error);
});

document.getElementById("categoryFilter").addEventListener("change", () => {
  applyFilters().catch(console.error);
});

document.getElementById("askForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = document.getElementById("questionInput").value.trim();
  if (!question) return;
  document.getElementById("askResult").textContent = "Querying grounded intelligence...";
  const payload = await getJson("/api/ask", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
  renderAskResult(payload);
});

document.getElementById("refreshBootstrap").addEventListener("click", async () => {
  const status = document.getElementById("refreshStatus");
  status.textContent = "Refreshing bootstrap dataset...";
  await getJson("/api/pipeline/refresh-bootstrap", { method: "POST" });
  await loadDashboard();
});

document.getElementById("refreshLive").addEventListener("click", async () => {
  const status = document.getElementById("refreshStatus");
  status.textContent = "Running live providers...";
  const result = await getJson("/api/pipeline/refresh-live", { method: "POST" });
  await loadDashboard();
  if (result.failures.length) {
    status.textContent = `Live ingest completed with warnings: ${result.failures.join(" | ")}`;
    return;
  }
  status.textContent = "Live ingest completed successfully.";
});

loadDashboard().catch((error) => {
  document.getElementById("refreshStatus").textContent = error.message;
});
