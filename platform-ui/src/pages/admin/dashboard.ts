import { api } from "../../api";
import { renderAdminLayout, type Me } from "../../layouts/AdminLayout";
import { el } from "../../ui/helpers";

interface Stats {
  totals: {
    tenants: number;
    users: number;
    conversations: number;
    messages: number;
    documents: number;
    documents_ready: number;
    documents_failed: number;
    connected_data_sources: number;
    active_tenants_7d: number;
  };
  messages_per_day: Array<{ date: string; count: number }>;
  signups_per_day: Array<{ date: string; count: number }>;
}

export async function renderAdminDashboard(me: Me) {
  const stats = await api("/platform/stats") as Stats;
  const content = el("div");
  content.append(el("h1", "page-title", "Platform dashboard"));

  const grid = el("div", "stat-grid");
  const cards = [
    ["Tenants", stats.totals.tenants],
    ["Users", stats.totals.users],
    ["Messages", stats.totals.messages],
    ["Conversations", stats.totals.conversations],
    ["Documents", stats.totals.documents],
    ["Ready docs", stats.totals.documents_ready],
    ["Failed docs", stats.totals.documents_failed],
    ["DB connected", stats.totals.connected_data_sources],
    ["Active tenants (7d)", stats.totals.active_tenants_7d],
  ];
  cards.forEach(([label, value]) => {
    const card = el("div", "stat-card card");
    card.append(el("div", "stat-label", String(label)), el("div", "stat-value", String(value)));
    grid.appendChild(card);
  });
  content.appendChild(grid);

  content.append(el("h2", "section-title", "Messages (last 30 days)"));
  content.appendChild(buildBarChart(stats.messages_per_day));

  content.append(el("h2", "section-title", "New tenants (last 30 days)"));
  content.appendChild(buildBarChart(stats.signups_per_day));

  return renderAdminLayout(me, content, "/admin");
}

function buildBarChart(series: Array<{ date: string; count: number }>) {
  const wrap = el("div", "card chart-card");
  if (!series.length) {
    wrap.append(el("p", "empty-state", "No data yet"));
    return wrap;
  }
  const max = Math.max(...series.map((s) => s.count), 1);
  const bars = el("div", "bar-chart");
  series.forEach((point) => {
    const col = el("div", "bar-col");
    const bar = el("div", "bar");
    bar.style.height = `${Math.max(4, (point.count / max) * 120)}px`;
    bar.title = `${point.date}: ${point.count}`;
    col.append(bar, el("span", "bar-label", point.date.slice(5)));
    bars.appendChild(col);
  });
  wrap.appendChild(bars);
  return wrap;
}
