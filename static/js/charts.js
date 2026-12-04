// Draws the charts with Chart.js (bundled in static/vendor, so it works
// offline in the installed app). Every number arrives already calculated
// by Python (services/spending_analysis.py). This file only converts paisa
// to rupees for the axis labels and draws.

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const rupees = (paisa) => (paisa == null ? null : paisa / 100);
const label = (value) => "Rs " + Math.round(value).toLocaleString("en-US");

function dataFor(canvas) {
  const script = document.querySelector(`script[data-for="${canvas.id}"]`);
  return JSON.parse(script.textContent);
}

function common() {
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? false : { duration: 500 },
    plugins: {
      legend: { labels: { color: css("--muted"), boxWidth: 12, font: { family: css("--font") } } },
      tooltip: { callbacks: { label: (ctx) => `${ctx.dataset.label ?? ctx.label}: ${label(ctx.parsed.y ?? ctx.parsed.x ?? ctx.parsed)}` } },
    },
  };
}

function doughnut(canvas) {
  const d = dataFor(canvas);
  const options = common();
  options.cutout = "68%";
  options.plugins.legend.position = "bottom";
  options.plugins.tooltip.callbacks.label = (ctx) => `${ctx.label}: ${label(ctx.parsed)}`;
  return new Chart(canvas, {
    type: "doughnut",
    data: { labels: d.labels, datasets: [{ data: d.values.map(rupees), backgroundColor: d.colours,
      borderColor: css("--surface"), borderWidth: 2 }] },
    options,
  });
}

function bars(canvas) {
  const d = dataFor(canvas);
  const options = common();
  options.indexAxis = "y";                       // horizontal bars fit long names on phones
  const grid = { color: css("--border") };
  options.scales = {
    x: { grid, ticks: { color: css("--muted"), callback: (v) => label(v) } },
    y: { grid: { display: false }, ticks: { color: css("--text") } },
  };
  // Over-budget bars are drawn in the danger colour (and the table says so).
  const actualColours = d.actual.map((a, i) => (a > d.budget[i] ? css("--danger") : css("--accent")));
  return new Chart(canvas, {
    type: "bar",
    data: { labels: d.labels, datasets: [
      { label: "Budget", data: d.budget.map(rupees), backgroundColor: css("--border"), borderRadius: 4 },
      { label: "Spent", data: d.actual.map(rupees), backgroundColor: actualColours, borderRadius: 4 },
    ] },
    options,
  });
}

function burn(canvas) {
  const d = dataFor(canvas);
  const options = common();
  const grid = { color: css("--border") };
  options.scales = {
    x: { grid: { display: false }, ticks: { color: css("--muted"), maxTicksLimit: 8 } },
    y: { grid, beginAtZero: true, ticks: { color: css("--muted"), callback: (v) => label(v) } },
  };
  options.interaction = { mode: "index", intersect: false };
  const datasets = [{ label: "Spent so far", data: d.actual.map(rupees), borderColor: css("--accent"),
    backgroundColor: css("--accent-soft"), fill: true, tension: 0.25, pointRadius: 0, borderWidth: 2.5 }];
  if (d.ideal.length) {
    datasets.push({ label: "Even pace", data: d.ideal.map(rupees), borderColor: css("--muted"),
      borderDash: [6, 6], pointRadius: 0, borderWidth: 1.5, fill: false });
  }
  return new Chart(canvas, { type: "line", data: { labels: d.labels, datasets }, options });
}

const draw = { doughnut, bars, burn };

function start() {
  if (!window.Chart) { setTimeout(start, 50); return; }  // wait for the vendor script
  for (const canvas of document.querySelectorAll("canvas[data-chart]")) {
    draw[canvas.dataset.chart]?.(canvas);
  }
}
start();
