/* Tiny dependency-free SVG line/bar charts for progress, exercise and weight data. */
(function () {
  "use strict";

  function parseData(el) {
    try {
      return JSON.parse(el.getAttribute("data-chart") || "{}");
    } catch (error) {
      return {};
    }
  }

  function extractPoints(chart) {
    if (Array.isArray(chart.points) && chart.points.length &&
        typeof chart.points[0] === "object") {
      return chart.points.map(function (p) { return { label: p.date, value: p.value }; });
    }
    var labels = Array.isArray(chart.points) ? chart.points : [];
    var values = Array.isArray(chart.values) ? chart.values : [];
    var points = labels.map(function (label, i) {
      return { label: String(label), value: Number(values[i] || 0) };
    });
    if (!points.length && Array.isArray(chart.series)) {
      points = chart.series.map(function (item) {
        return { label: item.date || item.week_start, value: item.value || item.volume || 0 };
      });
    }
    return points;
  }

  function svgEl(name, attrs) {
    var el = document.createElementNS("http://www.w3.org/2000/svg", name);
    Object.keys(attrs || {}).forEach(function (key) { el.setAttribute(key, attrs[key]); });
    return el;
  }

  function renderChart(el) {
    var chart = parseData(el);
    var points = extractPoints(chart);
    el.textContent = "";
    if (!points.length) {
      var empty = document.createElement("p");
      empty.className = "empty small";
      empty.textContent = "No data yet.";
      el.appendChild(empty);
      return;
    }
    var width = 640, height = 230;
    var padL = 46, padR = 16, padT = 18, padB = 34;
    var values = points.map(function (p) { return Number(p.value); });
    var max = Math.max.apply(null, values);
    var min = Math.min.apply(null, values);
    if (max === min) { max = max + 1; min = min > 0 ? min - 1 : 0; }
    if (min > 0) min = min - (max - min) * 0.1;
    if (min < 0) min = 0;
    var span = max - min || 1;
    var innerW = width - padL - padR, innerH = height - padT - padB;
    var svg = svgEl("svg", {
      viewBox: "0 0 " + width + " " + height,
      class: "chart-svg",
      role: "img",
      "aria-label": "Chart with " + points.length + " points",
    });
    for (var g = 0; g <= 4; g++) {
      var gy = padT + (innerH / 4) * g;
      var val = max - (span / 4) * g;
      svg.appendChild(svgEl("line", {
        x1: padL, y1: gy, x2: width - padR, y2: gy, class: "chart-grid",
      }));
      var label = svgEl("text", { x: 6, y: gy + 4, class: "chart-axis-label" });
      label.textContent = Math.round(val * 10) / 10;
      svg.appendChild(label);
    }
    var coords = points.map(function (p, i) {
      var x = padL + (points.length === 1 ? innerW / 2 : (innerW / (points.length - 1)) * i);
      var y = padT + innerH - ((Number(p.value) - min) / span) * innerH;
      return [x, y, p];
    });
    var pathParts = coords.map(function (c, i) {
      return (i === 0 ? "M" : "L") + c[0].toFixed(1) + " " + c[1].toFixed(1);
    });
    if (coords.length > 1) {
      var areaPath = pathParts.join(" ") + " L" + coords[coords.length - 1][0].toFixed(1) +
        " " + (padT + innerH).toFixed(1) + " L" + coords[0][0].toFixed(1) + " " +
        (padT + innerH).toFixed(1) + " Z";
      svg.appendChild(svgEl("path", { d: areaPath, class: "chart-area" }));
    }
    svg.appendChild(svgEl("path", { d: pathParts.join(" "), class: "chart-line" }));
    coords.forEach(function (c) {
      svg.appendChild(svgEl("circle", { cx: c[0], cy: c[1], r: 3.2, class: "chart-dot" }));
      var title = svgEl("title", {});
      title.textContent = c[2].label + ": " + c[2].value;
      c.node = svg.appendChild(title);
    });
    var first = svgEl("text", { x: padL, y: height - 8, class: "chart-axis-label", "text-anchor": "start" });
    first.textContent = String(points[0].label).slice(0, 10);
    svg.appendChild(first);
    if (points.length > 1) {
      var mid = coords[Math.floor(coords.length / 2)][2].label;
      var midLabel = svgEl("text", { x: width / 2, y: height - 8, class: "chart-axis-label", "text-anchor": "middle" });
      midLabel.textContent = String(mid).slice(0, 10);
      svg.appendChild(midLabel);
      var last = svgEl("text", { x: width - padR, y: height - 8, class: "chart-axis-label", "text-anchor": "end" });
      last.textContent = String(points[points.length - 1].label).slice(0, 10);
      svg.appendChild(last);
    }
    el.appendChild(svg);
  }

  function init() {
    document.querySelectorAll(".chart[data-chart]").forEach(renderChart);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
