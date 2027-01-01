"""The visual face of Linux Disc Doctor: a sector map you can look at.

``build_report`` renders one self-contained HTML page from a sector
scan: the drive's sampled sector map, its latency chart and the scan
summary. No external assets, no scripts — an instrument page that
opens anywhere.
"""

from __future__ import annotations

import html

_BAND_COLORS = {"ok": "#2e7d4f", "slow": "#b8860b", "bad": "#a33327"}


def human_bytes(n: int) -> str:
    value = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{n} B"


def build_report(scan: dict) -> str:
    target = scan["target"]
    summary = scan["summary"]
    samples = scan["samples"]
    title_target = html.escape(str(target.get("path", "target")))
    identity = " · ".join(
        html.escape(str(target[k])) for k in ("vendor", "model", "serial") if target.get(k)
    )
    cells = []
    for s in samples:
        lat = "no answer" if s["latency_ms"] is None else f"{s['latency_ms']} ms"
        cells.append(
            f'<div class="cell" style="background:{_BAND_COLORS[s["band"]]}" '
            f'title="sector sample {s["index"]} · offset {s["offset"]} · {lat}"></div>'
        )
    max_lat = max((s["latency_ms"] or 0) for s in samples) or 1.0
    bars = []
    for s in samples:
        lat = s["latency_ms"]
        width = 0 if lat is None else max(1.0, lat / max_lat * 100)
        shown = "no answer" if lat is None else f"{lat} ms"
        bars.append(
            f'<div class="bar-row"><span class="bar-label">{s["index"]}</span>'
            f'<div class="bar-track"><div class="bar" style="width:{width:.1f}%;'
            f'background:{_BAND_COLORS[s["band"]]}"></div></div>'
            f'<span class="bar-value">{shown}</span></div>'
        )
    avg = summary["avg_ms"]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Linux Disc Doctor — Sector Map — {title_target}</title>
<style>
  body {{ background:#14171c; color:#d7dce2; font-family:ui-monospace, Menlo, Consolas, monospace; margin:0; padding:24px; }}
  h1 {{ font-size:20px; margin:0 0 4px; letter-spacing:.04em; }}
  .sub {{ color:#8b95a1; margin-bottom:20px; }}
  .panel {{ background:#1c2129; border:1px solid #2c333e; border-radius:6px; padding:16px; margin-bottom:16px; }}
  .panel h2 {{ font-size:13px; text-transform:uppercase; letter-spacing:.12em; color:#8b95a1; margin:0 0 12px; }}
  .stats {{ display:flex; gap:24px; flex-wrap:wrap; }}
  .stat b {{ display:block; font-size:18px; color:#fff; }}
  .stat span {{ font-size:11px; text-transform:uppercase; letter-spacing:.1em; color:#8b95a1; }}
  .map {{ display:grid; grid-template-columns:repeat(16, 1fr); gap:3px; }}
  .cell {{ aspect-ratio:1.6; border-radius:2px; }}
  .legend {{ margin-top:10px; font-size:12px; color:#8b95a1; }}
  .dot {{ display:inline-block; width:10px; height:10px; border-radius:2px; margin:0 4px 0 12px; vertical-align:-1px; }}
  .bar-row {{ display:flex; align-items:center; gap:8px; margin:2px 0; font-size:11px; }}
  .bar-label {{ width:28px; text-align:right; color:#8b95a1; }}
  .bar-track {{ flex:1; background:#12151a; height:10px; border-radius:2px; }}
  .bar {{ height:10px; border-radius:2px; }}
  .bar-value {{ width:90px; color:#c8cfd8; }}
  footer {{ color:#69727e; font-size:12px; }}
</style>
</head>
<body>
<h1>LINUX DISC DOCTOR <span style="color:#8b95a1">by AArpotech1</span></h1>
<div class="sub">Sector map for {title_target}{(" — " + identity) if identity else ""} · {human_bytes(summary["size_bytes"])} · sampled read latency, {"direct I/O" if summary["direct_io"] else "buffered I/O"}</div>
<div class="panel"><h2>Scan summary</h2><div class="stats">
  <div class="stat"><b>{summary["points"]}</b><span>points sampled</span></div>
  <div class="stat"><b>{summary["ok"]}</b><span>healthy</span></div>
  <div class="stat"><b>{summary["slow"]}</b><span>slow</span></div>
  <div class="stat"><b>{summary["bad"]}</b><span>bad / no answer</span></div>
  <div class="stat"><b>{summary["min_ms"]} ms</b><span>fastest</span></div>
  <div class="stat"><b>{avg} ms</b><span>average</span></div>
  <div class="stat"><b>{summary["max_ms"]} ms</b><span>slowest</span></div>
</div></div>
<div class="panel"><h2>Sector map</h2><div class="map">{''.join(cells)}</div>
<div class="legend">Each cell is one sampled region of the drive, in order from the first sector to the last.<span class="dot" style="background:#2e7d4f"></span>under 10 ms<span class="dot" style="background:#b8860b"></span>10–50 ms<span class="dot" style="background:#a33327"></span>over 50 ms or no answer</div></div>
<div class="panel"><h2>Latency by sample</h2>{''.join(bars)}</div>
<footer>Linux Disc Doctor by AArpotech1 — sampled reads only; the scanner never writes to the drive. Bands are read latencies at scan time, not a manufacturer's verdict.</footer>
</body>
</html>
"""
