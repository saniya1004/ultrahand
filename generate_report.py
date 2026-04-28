# generate_report.py
# ULTRAHAND — HTML Report Generator
# Generates a clean visual HTML report with:
#   - Day-by-day session table
#   - Recovery curve chart (Chart.js)
#   - Joint ROM progress bar table
#   - Fatigue/soreness summary
#
# Run: python generate_report.py
# Output: ultrahand_report.html  (open in any browser)

import json
from model_service import predict_progression
from simulator_service import generate_full_plan
from config import JOINT_ANGLE_COLUMNS, JOINT_NORMAL_ROM

# ── Patient to test ───────────────────────────────────────────────────────────
# Change this to test different patients

PATIENT = {
    "name": "Patient C — Post Surgery, Mild",
    "Diagnosis": "Post Surgical Recovery", "Category": "Post_Operative",
    "Hand_Side": "Right", "Therapy_Mode": "Assistive",
    "severity_level": "Mild", "affected_joints": "Wrist",
    "Sessions_per_day": 1, "total_sessions_done": 10,
    "Session_duration_min": 40, "repetitions_completed": 50,
    "pre_session_stiffness": 1,
    "index_mcp": 75, "index_pip": 82, "index_dip": 65,
    "middle_mcp": 72,"middle_pip": 80,"middle_dip": 62,
    "ring_mcp": 70,  "ring_pip": 78,  "ring_dip": 60,
    "little_mcp": 68,"little_pip": 75,"little_dip": 58,
    "thumb_mcp": 48, "thumb_ip": 62,
    "wrist_flexion": 60, "wrist_extension": 52,
    "wrist_radial_dev": 15, "wrist_ulnar_dev": 28,
}

# ── Run plan once ─────────────────────────────────────────────────────────────
print("Generating plan...")
plan          = generate_full_plan(PATIENT)
progress_score = predict_progression(PATIENT)
sessions      = plan["sessions"]
groups        = plan["plan_groups"]
joint_summary = plan["joint_summary"]

# Prepare chart data
days         = [s["day"]           for s in sessions]
avg_rom      = [s["avg_rom_after"] for s in sessions]
actual_prog  = [s["actual_progress"] for s in sessions]
normal_line  = [round(plan["standard_normal_avg_rom"], 2)] * len(sessions)

# Key joints for the curve chart
key_joints   = ["index_mcp", "index_pip", "wrist_flexion", "wrist_extension", "thumb_mcp"]
joint_curves = {}
for j in key_joints:
    joint_curves[j] = [s["joint_rom"].get(j, 0) for s in sessions]

# Colour per mode
MODE_COLORS = {
    "Mechanical Stimulation": "#6366f1",
    "Passive":                "#06b6d4",
    "Assistive":              "#10b981",
    "Active":                 "#f59e0b",
}

def mode_badge(mode):
    color = MODE_COLORS.get(mode, "#94a3b8")
    return f'<span style="background:{color};color:#fff;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600">{mode}</span>'

def trend_icon(trend):
    return {"increasing": "↑", "declining": "↓", "stable": "→"}.get(trend, "–")

def trend_color(trend):
    return {"increasing": "#10b981", "declining": "#ef4444", "stable": "#94a3b8"}.get(trend, "#94a3b8")

# ── Build HTML ────────────────────────────────────────────────────────────────

rows = ""
for s in sessions:
    sore_flag = '<span style="color:#ef4444;font-weight:700"> ⚡SORE</span>' if s["soreness_active"] else ""
    changed   = '<span style="color:#f59e0b;font-size:10px"> ▲MODE CHANGE</span>' if s["settings_changed"] else ""
    tc        = trend_color(s["recovery_trend"])
    ti        = trend_icon(s["recovery_trend"])
    # Show only key joints inline
    joint_vals = " ".join(
        f'<span style="color:#94a3b8;font-size:10px">{j.replace("_"," ")}: <b style="color:#e2e8f0">{s["joint_rom"].get(j,"–")}</b></span>'
        for j in key_joints if j in s["joint_rom"]
    )
    rows += f"""
    <tr>
      <td style="text-align:center;font-weight:700;color:#f1f5f9">{s['day']}</td>
      <td>{mode_badge(s['therapy_mode'])}{changed}</td>
      <td style="text-align:center">{s['speed']}</td>
      <td style="text-align:center;color:#a78bfa;font-weight:600">{s['intensity']}</td>
      <td style="text-align:center">{s['session_duration_min']} min</td>
      <td style="text-align:center">{s['repetitions']}</td>
      <td style="text-align:center;color:#64748b;font-size:11px">{s['recovery_pct']}%</td>
      <td style="text-align:center;color:#10b981;font-weight:600">{s['actual_progress']:.2f}°</td>
      <td style="text-align:center;color:#38bdf8;font-weight:700">{s['avg_rom_after']:.1f}°</td>
      <td style="text-align:center;color:{tc};font-weight:700;font-size:16px">{ti}</td>
      <td style="font-size:10px;color:#94a3b8">{s['session_notes']}{sore_flag}</td>
      <td style="font-size:10px">{joint_vals}</td>
    </tr>"""

# Joint starting ROM bars
joint_bars = ""
for col, info in joint_summary.items():
    pct    = round((info["starting_rom"] / info["normal_rom"]) * 100) if info["normal_rom"] > 0 else 0
    color  = "#ef4444" if pct < 50 else "#f59e0b" if pct < 75 else "#10b981"
    joint_bars += f"""
    <tr>
      <td style="color:#cbd5e1;font-size:12px;padding:4px 8px">{col.replace("_"," ")}</td>
      <td style="padding:4px 8px">
        <div style="background:#1e293b;border-radius:4px;height:12px;width:180px;overflow:hidden">
          <div style="background:{color};height:100%;width:{pct}%;border-radius:4px;transition:width 0.3s"></div>
        </div>
      </td>
      <td style="color:#94a3b8;font-size:11px;padding:4px 8px">{info['starting_rom']}° / {info['normal_rom']}°</td>
      <td style="color:{color};font-size:11px;font-weight:600;padding:4px 8px">{pct}%</td>
      <td style="color:#ef4444;font-size:11px;padding:4px 8px">deficit: {info['deficit']}°</td>
    </tr>"""

# Plan group summary
group_rows = ""
for g in groups:
    group_rows += f"""
    <tr>
      <td style="color:#f1f5f9;font-weight:600;padding:6px 12px">{g['day_range']}</td>
      <td style="padding:6px 12px">{mode_badge(g['therapy_mode'])}</td>
      <td style="color:#94a3b8;padding:6px 12px">{g['speed']}</td>
      <td style="color:#94a3b8;padding:6px 12px">{g['intensity']}</td>
      <td style="color:#94a3b8;padding:6px 12px">{g['session_duration_min']} min</td>
      <td style="color:#94a3b8;padding:6px 12px">{g['repetitions']} reps</td>
      <td style="color:#38bdf8;font-weight:600;padding:6px 12px">{g['avg_rom_at_end']}°</td>
      <td style="color:#64748b;padding:6px 12px">{g.get('recovery_pct_at_end','–')}%</td>
    </tr>"""

# Chart.js datasets as JSON
chart_labels     = json.dumps(days)
chart_avg_rom    = json.dumps(avg_rom)
chart_normal     = json.dumps(normal_line)
chart_progress   = json.dumps(actual_prog)
joint_datasets   = json.dumps([
    {"label": j.replace("_"," "), "data": joint_curves[j],
     "borderColor": c, "backgroundColor": c + "22", "tension": 0.4, "pointRadius": 0}
    for j, c in zip(key_joints, ["#6366f1","#06b6d4","#10b981","#f59e0b","#ec4899"])
])

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ULTRAHAND — Recovery Report</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=DM+Sans:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  :root {{
    --bg:      #0a0f1e;
    --surface: #111827;
    --border:  #1e293b;
    --text:    #e2e8f0;
    --muted:   #64748b;
    --accent:  #38bdf8;
    --green:   #10b981;
    --red:     #ef4444;
    --yellow:  #f59e0b;
  }}
  body {{ background: var(--bg); color: var(--text); font-family: 'DM Sans', sans-serif; padding: 32px; min-height: 100vh; }}
  h1 {{ font-size: 28px; font-weight: 700; letter-spacing: -0.5px; color: #fff; }}
  h2 {{ font-size: 16px; font-weight: 600; color: var(--accent); text-transform: uppercase; letter-spacing: 1px; margin-bottom: 14px; }}
  .tag {{ font-family: 'DM Mono', monospace; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 1px; }}
  .card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 24px; margin-bottom: 24px; }}
  .header {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 32px; padding-bottom: 20px; border-bottom: 1px solid var(--border); }}
  .stats-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }}
  .stat {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px 20px; }}
  .stat-val {{ font-size: 28px; font-weight: 700; color: var(--accent); font-family: 'DM Mono', monospace; }}
  .stat-lbl {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  .charts-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; }}
  .chart-wrap {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 20px; height: 300px; position: relative; }}
  .chart-wrap-wide {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 20px; height: 180px; position: relative; margin-bottom: 24px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th {{ background: #0f172a; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; font-size: 10px; padding: 10px 10px; text-align: left; border-bottom: 1px solid var(--border); position: sticky; top: 0; }}
  td {{ padding: 8px 10px; border-bottom: 1px solid #1a2235; vertical-align: middle; }}
  tr:hover td {{ background: #151f32; }}
  .scroll-table {{ max-height: 480px; overflow-y: auto; border-radius: 8px; border: 1px solid var(--border); }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 20px; font-size: 10px; font-weight: 600; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
</style>
</head>
<body>

<div class="header">
  <div>
    <div class="tag">Ultrahand AI — Recovery Report</div>
    <h1 style="margin-top:6px">{PATIENT['name']}</h1>
  </div>
  <div style="text-align:right">
    <div class="tag">Diagnosis</div>
    <div style="font-size:18px;font-weight:600;color:#fff;margin-top:4px">{PATIENT['Diagnosis']}</div>
    <div style="font-size:13px;color:var(--muted);margin-top:2px">{PATIENT['Hand_Side']} Hand &nbsp;·&nbsp; Severity: {PATIENT['severity_level']}</div>
  </div>
</div>

<!-- Stats -->
<div class="stats-row">
  <div class="stat">
    <div class="stat-val">{plan['total_days_to_recovery']}</div>
    <div class="stat-lbl">Days to Full Recovery</div>
  </div>
  <div class="stat">
    <div class="stat-val">{plan['initial_avg_rom']:.1f}°</div>
    <div class="stat-lbl">Starting Avg ROM</div>
  </div>
  <div class="stat">
    <div class="stat-val">{plan['standard_normal_avg_rom']:.1f}°</div>
    <div class="stat-lbl">Target (Normal) Avg ROM</div>
  </div>
  <div class="stat">
    <div class="stat-val">{progress_score:.2f}°</div>
    <div class="stat-lbl">Predicted Progress / Session</div>
  </div>
</div>

<!-- Charts -->
<div class="charts-grid">
  <div class="chart-wrap">
    <h2>Recovery Curve — Avg ROM per Day</h2>
    <div style="height:220px;position:relative"><canvas id="romChart"></canvas></div>
  </div>
  <div class="chart-wrap">
    <h2>Per-Joint ROM Progress</h2>
    <div style="height:220px;position:relative"><canvas id="jointChart"></canvas></div>
  </div>
</div>
<div class="chart-wrap-wide">
  <h2>Daily Progress Score</h2>
  <div style="height:120px;position:relative"><canvas id="progressChart"></canvas></div>
</div>

<!-- Plan Summary -->
<div class="card">
  <h2>Plan Summary — Settings by Phase</h2>
  <table>
    <thead>
      <tr>
        <th>Day Range</th><th>Mode</th><th>Speed</th><th>Intensity</th>
        <th>Duration</th><th>Reps</th><th>ROM at End</th><th>Recovery %</th>
      </tr>
    </thead>
    <tbody>{group_rows}</tbody>
  </table>
</div>

<!-- Joint ROM at Day 1 -->
<div class="two-col" style="margin-bottom:24px">
  <div class="card" style="margin-bottom:0">
    <h2>Joint ROM at Day 1</h2>
    <table>
      <thead><tr><th>Joint</th><th>Progress Bar</th><th>Current / Normal</th><th>%</th><th>Deficit</th></tr></thead>
      <tbody>{joint_bars}</tbody>
    </table>
  </div>

  <div class="card" style="margin-bottom:0">
    <h2>Fatigue &amp; Soreness Model</h2>
    <div style="font-size:13px;color:var(--muted);line-height:1.8">
      <p style="margin-bottom:12px;color:var(--text)">Settings adapt automatically every session based on patient state.</p>
      <p><span style="color:var(--yellow);font-weight:600">Fatigue</span> — builds over sessions within same mode block.<br>
         Reduces progress by up to <b>25%</b> over 10 sessions.<br>
         Resets on therapy mode upgrade.</p>
      <br>
      <p><span style="color:var(--red);font-weight:600">Soreness ⚡</span> — spikes every 7 days (muscle overload).<br>
         Lasts 2 days. Reduces duration, reps &amp; intensity.<br>
         Day 1 of cycle: <b>–30%</b> intensity · Day 2: <b>–12%</b> intensity.</p>
      <br>
      <p><span style="color:var(--green);font-weight:600">↑ Increasing</span> — recovery accelerating<br>
         <span style="color:var(--muted)">→ Stable</span> — consistent progress<br>
         <span style="color:var(--red)">↓ Declining</span> — review therapy intensity</p>
    </div>
  </div>
</div>

<!-- Full Day-by-Day Table -->
<div class="card">
  <h2>Full Day-by-Day Session Plan</h2>
  <div class="scroll-table">
    <table>
      <thead>
        <tr>
          <th>Day</th><th>Mode</th><th>Speed</th><th>Intensity</th><th>Duration</th><th>Reps</th>
          <th>Recovery%</th><th>Progress</th><th>Avg ROM</th><th>Trend</th><th>Notes</th><th>Key Joints</th>
        </tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
</div>

<div style="text-align:center;color:var(--muted);font-size:11px;margin-top:24px;padding-top:16px;border-top:1px solid var(--border)">
  ULTRAHAND AI · Report auto-generated · For clinical reference only — not a substitute for physiotherapist judgment
</div>

<script>
const chartDefaults = {{
  color: '#94a3b8',
  borderColor: '#1e293b',
  plugins: {{ legend: {{ labels: {{ color: '#94a3b8', font: {{ size: 11 }} }} }} }},
  scales: {{
    x: {{ ticks: {{ color: '#64748b', font: {{ size: 10 }} }}, grid: {{ color: '#1e293b' }} }},
    y: {{ ticks: {{ color: '#64748b', font: {{ size: 10 }} }}, grid: {{ color: '#1e293b' }} }}
  }}
}};

// ROM Recovery Curve
new Chart(document.getElementById('romChart'), {{
  type: 'line',
  data: {{
    labels: {chart_labels},
    datasets: [
      {{ label: 'Avg ROM', data: {chart_avg_rom}, borderColor: '#38bdf8', backgroundColor: '#38bdf822', fill: true, tension: 0.4, pointRadius: 0, borderWidth: 2 }},
      {{ label: 'Normal Target', data: {chart_normal}, borderColor: '#10b981', borderDash: [6,4], pointRadius: 0, borderWidth: 1.5, backgroundColor: 'transparent' }}
    ]
  }},
  options: {{ ...chartDefaults, responsive: true, maintainAspectRatio: false }}
}});

// Per-joint curves
new Chart(document.getElementById('jointChart'), {{
  type: 'line',
  data: {{ labels: {chart_labels}, datasets: {joint_datasets} }},
  options: {{ ...chartDefaults, responsive: true, maintainAspectRatio: false }}
}});

// Daily progress score
new Chart(document.getElementById('progressChart'), {{
  type: 'bar',
  data: {{
    labels: {chart_labels},
    datasets: [{{ label: 'Progress (deg)', data: {chart_progress}, backgroundColor: '#6366f144', borderColor: '#6366f1', borderWidth: 1, borderRadius: 3 }}]
  }},
  options: {{ ...chartDefaults, responsive: true, maintainAspectRatio: false, plugins: {{ legend: {{ display: false }} }} }}
}});
</script>
</body>
</html>"""

output_path = "ultrahand_report.html"
with open(output_path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"\n✅ Report generated: {output_path}")
print("   Open ultrahand_report.html in any browser to view.\n")