const API_BASE = document.body.dataset.apiBase || location.origin;

const loginPanel = document.querySelector("#login-panel");
const dashboard = document.querySelector("#dashboard");
const loginForm = document.querySelector("#admin-login-form");
const loginStatus = document.querySelector("#login-status");

loginForm.addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(loginForm).entries());
  loginStatus.textContent = "Signing in...";
  const response = await fetch(`${API_BASE}/api/admin/login`, {
    method:"POST",
    credentials:"include",
    headers:{ "Content-Type":"application/json" },
    body:JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) {
    loginStatus.textContent = result.error || "Sign-in failed";
    return;
  }
  loginPanel.hidden = true;
  dashboard.hidden = false;
  loadDashboard();
});

async function loadDashboard() {
  const response = await fetch(`${API_BASE}/api/admin/analytics`, { credentials:"include" });
  if (response.status === 401) {
    dashboard.hidden = true;
    loginPanel.hidden = false;
    return;
  }
  const data = await response.json();
  const metrics = [
    ["Page events", data.totals.pageEvents],
    ["Unique visitors", data.totals.visitors],
    ["Wishes", data.totals.wishes],
    ["Recipient visits", data.totals.recipientVisits],
    ["Greeting links opened", data.totals.uniqueGreetingLinksOpened],
    ["Goal submissions", data.totals.goals],
    ["WhatsApp share intents", data.totals.whatsappShareIntents],
    ["Card downloads", data.totals.cardDownloads]
  ];
  document.querySelector("#metrics").innerHTML = metrics.map(([label,value]) =>
    `<article class="metric"><strong>${value}</strong><span>${label}</span></article>`
  ).join("");
  document.querySelector("#activity").innerHTML = data.recentActivity.map(item =>
    `<tr><td>${item.eventType}</td><td>${item.pagePath}</td><td>${new Date(item.createdAt).toLocaleString()}</td></tr>`
  ).join("") || "<tr><td colspan=\"3\">No activity yet</td></tr>";
}

document.querySelector("#logout-button").addEventListener("click", async () => {
  await fetch(`${API_BASE}/api/admin/logout`, { method:"POST", credentials:"include" });
  dashboard.hidden = true;
  loginPanel.hidden = false;
});
