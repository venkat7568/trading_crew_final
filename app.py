#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app.py — Flask UI wrapper for your CLI trading system
=====================================================

Copy-paste version with in-memory HTML templates (no separate templates folder).

This exposes:
- /           → dashboard with forms (live trade / backtest) + recent runs
- /start      → POST create job
- /run/<id>   → job live view (logs + summary)
- /stream/<id>→ SSE stream for that job's logs
- /status/<id>→ JSON status (used by front-end JS)
- /download/<id> → download result json
- /runs       → debug list of files in runs/

It imports your real logic:
- TradingCrew from trading_crew.py
- BacktestEngine from backtesting.py
- is_trading_day from position_settlement.py

IMPORTANT: keep those files in same folder as this file.
"""

from __future__ import annotations
import os
import io
import json
import uuid
import queue
import threading
from datetime import datetime
from contextlib import redirect_stdout, redirect_stderr

from flask import (
    Flask, request, redirect, url_for, render_template,
    Response, jsonify, send_file, abort
)
from jinja2 import DictLoader  # <-- this is the important part

# -----------------------------------------------------------------------------
# Flask setup
# -----------------------------------------------------------------------------
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

RUNS_DIR = os.path.abspath(os.path.join(os.getcwd(), 'runs'))
os.makedirs(RUNS_DIR, exist_ok=True)

# -----------------------------------------------------------------------------
# In-memory job registry
# -----------------------------------------------------------------------------
# jobs[job_id] = {
#   'id': str,
#   'mode': 'live'|'backtest',
#   'params': dict,
#   'status': 'pending'|'running'|'done'|'error',
#   'created_at': iso,
#   'started_at': iso|None,
#   'finished_at': iso|None,
#   'log_queue': queue.Queue,
#   'log_path': str,
#   'result_path': str|None,
#   'summary': dict|None,
#   'error_msg': str|None
# }
jobs = {}

# -----------------------------------------------------------------------------
# Inline HTML templates that will live in memory
# -----------------------------------------------------------------------------

BASE_HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>AI Trading Console</title>
  <style>
    :root {
      --bg:#0f172a;
      --panel:#111827;
      --card:#0b1220;
      --text:#e5e7eb;
      --muted:#94a3b8;
      --acc:#22c55e;
      --warn:#f59e0b;
      --err:#ef4444;
      --border:#1f2937;
    }
    html,body {
      margin:0;
      padding:0;
      background:var(--bg);
      color:var(--text);
      font-family:ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, Noto Sans, Helvetica, Arial, "Apple Color Emoji","Segoe UI Emoji";
    }
    a { color:#60a5fa; text-decoration:none; }
    .wrap { max-width:1100px; margin:24px auto; padding:0 16px; }
    .title { font-size:26px; font-weight:700; letter-spacing:.3px; margin-bottom:12px; display:flex; align-items:center; gap:8px;}
    .sub { color:var(--muted); margin-bottom:24px; font-size:14px; line-height:1.4; }
    .grid { display:grid; grid-template-columns:1fr 1fr; gap:18px; }
    .card {
      background:linear-gradient(180deg,#0b1220,#0a0f1a);
      border:1px solid var(--border);
      border-radius:16px;
      padding:18px;
      box-shadow:0 8px 30px rgba(0,0,0,.25);
    }
    .card h2 { margin:0 0 10px; font-size:18px; font-weight:600; display:flex; align-items:center; gap:8px; }
    .row { display:flex; gap:12px; align-items:center; margin:8px 0; font-size:14px; }
    label { width:140px; color:var(--muted); font-size:14px; }
    input[type="text"],input[type="number"],input[type="date"] {
      background:#0b1220;
      border:1px solid #233146;
      color:var(--text);
      border-radius:10px;
      padding:10px 12px;
      width:100%;
      font-size:14px;
    }
    input[type="checkbox"] { transform:scale(1.2); }
    .btn {
      appearance:none;
      cursor:pointer;
      background:var(--acc);
      color:#041014;
      border:none;
      border-radius:12px;
      padding:10px 14px;
      font-weight:700;
      font-size:14px;
      line-height:1.2;
    }
    .btn:disabled { opacity:.6; cursor:not-allowed; }
    .btn-secondary {
      background:#0b1220;
      color:#e5e7eb;
      border:1px solid #243146;
      font-weight:600;
    }
    .pill {
      display:inline-block;
      padding:4px 10px;
      border-radius:999px;
      font-size:12px;
      line-height:1.2;
      font-weight:600;
    }
    .pill.ok { background:#064e3b; color:#a7f3d0; }
    .pill.warn { background:#3b2c07; color:#fde68a; }
    .pill.err { background:#3b0a0a; color:#fecaca; }
    .pill.neutral { background:#1f2937; color:#e5e7eb; }
    .list { margin-top:24px; }
    .list table { width:100%; border-collapse:collapse; }
    .list th,.list td {
      text-align:left;
      padding:10px 8px;
      border-bottom:1px solid var(--border);
      font-size:14px;
      vertical-align:top;
    }
    .muted { color:var(--muted); }
    .footer {
      margin-top:34px;
      color:var(--muted);
      font-size:12px;
      text-align:left;
      line-height:1.4;
    }
    .mono {
      font-family:ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas,
        "Liberation Mono","Courier New", monospace;
    }
    pre {
      font-size:12px;
      line-height:1.4;
      color:#e5e7eb;
    }
  </style>
</head>
<body>
  <div class="wrap">
    {% block content %}{% endblock %}
    <div class="footer">
      v1 — Flask UI wrapper for your intraday AI trading system
    </div>
  </div>
</body>
</html>
"""

INDEX_HTML = r"""
{% extends "base.html" %}
{% block content %}
  <div class="title">
    <span>🤖 AI Trading Console</span>
  </div>
  <div class="sub">
    Run your engine from browser.<br>
    Results and logs get saved in <span class="mono">runs/</span>.
  </div>

  <div class="grid">
    <!-- LIVE TRADING CARD -->
    <div class="card">
      <h2>Live Trading <span class="pill ok">paper mode</span></h2>
      <form method="post" action="{{ url_for('start_job') }}">
        <input type="hidden" name="mode" value="live" />
        <div class="row">
          <label>Capital (₹)</label>
          <input name="capital" type="number" step="0.01"
                 value="100000" required />
        </div>
        <div class="row">
          <label>Verbose logs</label>
          <input name="verbose" type="checkbox" />
        </div>
        <div class="row">
          <label></label>
          <button class="btn" type="submit">Start Live (Paper)</button>
        </div>
        <div class="row">
          <span class="muted" style="font-size:12px;line-height:1.3;">
            Entry @ open • Exit at target / stop / close<br>
            Auto-skip non-trading days.
          </span>
        </div>
      </form>
    </div>

    <!-- BACKTEST CARD -->
    <div class="card">
      <h2>Backtest <span class="pill warn">historical</span></h2>
      <form method="post" action="{{ url_for('start_job') }}">
        <input type="hidden" name="mode" value="backtest" />
        <div class="row">
          <label>Start</label>
          <input name="start" type="date" required />
        </div>
        <div class="row">
          <label>End</label>
          <input name="end" type="date" required />
        </div>
        <div class="row">
          <label>Capital (₹)</label>
          <input name="capital" type="number" step="0.01"
                 value="100000" required />
        </div>
        <div class="row">
          <label>Output file (optional)</label>
          <input name="output" type="text"
                 placeholder="backtest_YYYY-MM-DD_to_YYYY-MM-DD.json" />
        </div>
        <div class="row">
          <label>Verbose logs</label>
          <input name="verbose" type="checkbox" />
        </div>
        <div class="row">
          <label></label>
          <button class="btn" type="submit">Run Backtest</button>
        </div>
        <div class="row">
          <span class="muted" style="font-size:12px;line-height:1.3;">
            OHLC settlement • Brokerage cost • Capital protection.
          </span>
        </div>
      </form>
    </div>
  </div>

  <!-- JOB LIST -->
  <div class="list card">
    <h2>Recent Runs</h2>
    <table>
      <thead>
        <tr>
          <th style="width:180px">Created</th>
          <th>Job ID</th>
          <th>Mode</th>
          <th>Status</th>
          <th>Result</th>
        </tr>
      </thead>
      <tbody>
        {% for j in jobs %}
          <tr>
            <td class="muted">{{ j.created_at }}</td>
            <td>
              <a href="{{ url_for('view_job', job_id=j.id) }}" class="mono">
                {{ j.id }}
              </a>
            </td>
            <td class="muted">{{ j.mode }}</td>
            <td>
              {% if j.status == 'done' %}
                <span class="pill ok">done</span>
              {% elif j.status == 'error' %}
                <span class="pill err">error</span>
              {% elif j.status == 'running' %}
                <span class="pill warn">running</span>
              {% else %}
                <span class="pill neutral">pending</span>
              {% endif %}
            </td>
            <td>
              {% if j.result_path %}
                <a href="{{ url_for('download_result', job_id=j.id) }}">
                  download
                </a>
              {% else %}
                <span class="muted">—</span>
              {% endif %}
            </td>
          </tr>
        {% else %}
          <tr><td colspan="5" class="muted">
            No runs yet. Start one above.
          </td></tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
{% endblock %}
"""

RUN_HTML = r"""
{% extends "base.html" %}
{% block content %}
  <div class="title">
    <span>Run</span>
    <span class="mono">{{ job.id }}</span>
  </div>
  <div class="sub">
    Mode: <b>{{ job.mode }}</b> • Status:
    {% if job.status == 'done' %}
      <span class="pill ok">done</span>
    {% elif job.status == 'error' %}
      <span class="pill err">error</span>
    {% elif job.status == 'running' %}
      <span class="pill warn">running</span>
    {% else %}
      <span class="pill neutral">pending</span>
    {% endif %}
  </div>

  <div class="grid">
    <!-- live log panel -->
    <div class="card" style="height:520px;overflow:hidden;">
      <h2>Live Logs</h2>
      <pre id="log"
           class="mono"
           style="background:#05080f;border:1px solid #1f2937;border-radius:12px;
                  padding:12px;height:450px;overflow:auto;white-space:pre-wrap;">
Connecting…
      </pre>
    </div>

    <!-- summary panel -->
    <div class="card">
      <h2>Summary</h2>
      <div id="summary">
        <div class="muted">Will populate when the run finishes…</div>
      </div>
      <div style="margin-top:14px;display:flex;gap:10px;flex-wrap:wrap;">
        <a class="btn-secondary"
           style="padding:8px 12px;border-radius:10px;text-decoration:none;"
           href="{{ url_for('index') }}">← Back</a>

        {% if job.result_path %}
          <a class="btn"
             style="padding:8px 12px;border-radius:10px;text-decoration:none;"
             href="{{ url_for('download_result', job_id=job.id) }}">
            Download Result
          </a>
        {% endif %}
      </div>
    </div>
  </div>

  <script>
    const logEl = document.getElementById('log');
    const summaryEl = document.getElementById('summary');

    function autoscroll() {
      logEl.scrollTop = logEl.scrollHeight;
    }

    // Open SSE stream for logs
    const es = new EventSource("{{ url_for('stream_logs', job_id=job.id) }}");
    es.onmessage = (ev) => {
      try {
        const payload = JSON.parse(ev.data);
        if (payload.type === 'line') {
          logEl.textContent += payload.data + "\n";
          autoscroll();
        } else if (payload.type === 'end') {
          es.close();
          fetchStatus();
        }
      } catch (e) {
        // ignore parse errors
      }
    };

    async function fetchStatus() {
      try {
        const r = await fetch("{{ url_for('job_status', job_id=job.id) }}");
        const js = await r.json();
        let html = '';
        if (js.status === 'done' && js.summary) {
          html += `<div><b>Outcome:</b> Completed</div>`;
          if (js.summary.mode === 'live') {
            html += `<div style="margin-top:10px">
              <b>Capital</b><br>
              Start: ₹${fmt(js.summary.initial_capital)}<br>
              End: ₹${fmt(js.summary.final_capital)}<br>
              P&L: ₹${fmt(js.summary.total_pnl)}<br>
              Win rate: ${js.summary.win_rate}%
            </div>`;
          } else if (js.summary.mode === 'backtest') {
            const p = js.summary.performance || {};
            html += `<div style="margin-top:10px">
              <b>Performance</b><br>
              Total Return: ${num(p.total_return_pct)}%<br>
              Total P&L: ₹${fmt(p.total_pnl)}<br>
              Win Rate: ${num(p.win_rate)}%<br>
              Max Drawdown: ${num(p.max_drawdown)}%<br>
              Sharpe: ${num(p.sharpe_ratio)}<br>
              Total Trades: ${p.total_trades || 0}
            </div>`;
          }
          if (js.result_path) {
            html += `<div style="margin-top:14px">
              <a class="btn"
                 style="padding:8px 12px;border-radius:10px;text-decoration:none;"
                 href="{{ url_for('download_result', job_id=job.id) }}">
                Download Result
              </a>
            </div>`;
          }
        } else if (js.status === 'error') {
          html += `<div class="pill err">Error</div>
                   <div style="margin-top:10px" class="mono">
                     ${(js.error_msg||'').replaceAll('<','&lt;')}
                   </div>`;
        } else {
          html += `<div class="muted">Status: ${js.status}</div>`;
        }
        summaryEl.innerHTML = html;
      } catch {
        // ignore
      }
    }

    function fmt(x) {
      try {
        return Number(x).toLocaleString('en-IN', {maximumFractionDigits:2});
      } catch { return x; }
    }
    function num(x) {
      try { return Number(x).toFixed(2); } catch { return x; }
    }

    // poll as fallback
    setInterval(fetchStatus, 2500);
    fetchStatus();
  </script>
{% endblock %}
"""

# attach templates to flask using DictLoader
app.jinja_loader = DictLoader({
    'base.html': BASE_HTML,
    'index.html': INDEX_HTML,
    'run.html': RUN_HTML,
})

# -----------------------------------------------------------------------------
# Helpers for capturing output
# -----------------------------------------------------------------------------
class QueueWriter(io.TextIOBase):
    """
    file-like object that:
    - pushes each printed line into a Queue (for live streaming to browser)
    - ALSO appends that line to a log file for later viewing
    """
    def __init__(self, q: queue.Queue, file_handle: io.TextIOBase):
        super().__init__()
        self.q = q
        self.file_handle = file_handle
        self._buf = ''

    def writable(self):
        return True

    def write(self, s: str):
        # collect output until newline, then flush a "line"
        self._buf += s
        while '\n' in self._buf:
            line, self._buf = self._buf.split('\n', 1)
            safe_line = line.rstrip('\r')
            self.q.put(safe_line)
            self.file_handle.write(safe_line + '\n')
        return len(s)

    def flush(self):
        self.file_handle.flush()

def _safe_iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec='seconds') if dt else None

# -----------------------------------------------------------------------------
# Job exec logic
# -----------------------------------------------------------------------------
def spawn_job(mode: str, params: dict) -> str:
    job_id = uuid.uuid4().hex[:12]
    log_path = os.path.join(RUNS_DIR, f"{mode}_{job_id}.log")

    q = queue.Queue()

    jobs[job_id] = {
        'id': job_id,
        'mode': mode,
        'params': params,
        'status': 'pending',
        'created_at': _safe_iso(datetime.now()),
        'started_at': None,
        'finished_at': None,
        'log_queue': q,
        'log_path': log_path,
        'result_path': None,
        'summary': None,
        'error_msg': None,
    }

    t = threading.Thread(target=_run_job_thread, args=(job_id,), daemon=True)
    t.start()
    return job_id

def _run_job_thread(job_id: str):
    job = jobs[job_id]
    job['status'] = 'running'
    job['started_at'] = _safe_iso(datetime.now())

    with open(job['log_path'], 'a', encoding='utf-8') as fh:
        writer = QueueWriter(job['log_queue'], fh)

        try:
            with redirect_stdout(writer), redirect_stderr(writer):
                print("\n======================================================================")
                print(f"Job {job['id']} | Mode: {job['mode']} | Started: {job['started_at']}")
                print("======================================================================\n")

                if job['mode'] == 'live':
                    _execute_live(job)
                else:
                    _execute_backtest(job)

            job['status'] = 'done'

        except Exception as e:
            job['status'] = 'error'
            job['error_msg'] = f"{type(e).__name__}: {e}"

        finally:
            job['finished_at'] = _safe_iso(datetime.now())
            # Tell the SSE stream to end
            job['log_queue'].put(None)

# -----------------------------------------------------------------------------
# Core logic for each mode
# -----------------------------------------------------------------------------
def _execute_live(job: dict):
    params = job['params']
    capital = float(params.get('capital', 100000))
    verbose = bool(params.get('verbose', False))

    print("🟢 LIVE TRADING (PAPER)")
    print(f"📅 Today: {datetime.now().date().isoformat()}")
    print(f"💰 Capital: ₹{capital:,.2f}")
    print("")

    # lazy import so app starts even if these modules aren't there yet
    try:
        from position_settlement import is_trading_day
        from trading_crew import TradingCrew
    except Exception as e:
        raise RuntimeError(f"Import error (TradingCrew / is_trading_day missing?): {e}")

    today_str = datetime.now().date().isoformat()
    if not is_trading_day(today_str):
        print("⚠️ Not a trading day. Aborting live run.")
        raise RuntimeError("Non-trading day")

    print("🚀 Starting trading cycle…\n")
    crew = TradingCrew(capital=capital, today=None)
    result = crew.run_daily_cycle()

    # Dump final summary to log (compact if not verbose)
    print("\n📊 FINAL SUMMARY")
    if verbose:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        mini = {
            'initial_capital': result.get('initial_capital'),
            'final_capital': result.get('final_capital'),
            'total_pnl': result.get('total_pnl'),
            'trades_executed': result.get('trades_executed'),
            'trades_rejected': result.get('trades_rejected'),
            'win_rate': result.get('win_rate'),
        }
        print(json.dumps(mini, indent=2, ensure_ascii=False))

    # Save output JSON under runs/
    out_path = os.path.join(
        RUNS_DIR,
        f"live_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    # Store summary for UI right panel
    job['result_path'] = out_path
    job['summary'] = {
        'mode': 'live',
        'initial_capital': result.get('initial_capital'),
        'final_capital': result.get('final_capital'),
        'total_pnl': result.get('total_pnl'),
        'win_rate': result.get('win_rate'),
    }

def _execute_backtest(job: dict):
    p = job['params']
    start = p.get('start')
    end = p.get('end')
    capital = float(p.get('capital', 100000))
    output = p.get('output')
    verbose = bool(p.get('verbose', False))

    print("🔵 BACKTEST")
    print(f"📅 Period: {start} → {end}")
    print(f"💰 Capital: ₹{capital:,.2f}")
    print("")

    # Validate date range
    try:
        sdt = datetime.fromisoformat(start)
        edt = datetime.fromisoformat(end)
        if sdt >= edt:
            raise ValueError("start date must be before end date")
    except Exception as e:
        raise RuntimeError(f"Invalid dates: {e}")

    try:
        from backtesting import BacktestEngine
    except Exception as e:
        raise RuntimeError(f"Import error (BacktestEngine missing?): {e}")

    print("🚀 Running backtest…\n")
    bt = BacktestEngine(start_date=start, end_date=end, capital=capital)
    results = bt.run()

    # figure output file path
    if not output:
        output = os.path.join(RUNS_DIR, f"backtest_{start}_to_{end}.json")
    else:
        # if they only gave filename, drop it into runs/
        if not os.path.isabs(output):
            output = os.path.join(RUNS_DIR, output)

    os.makedirs(os.path.dirname(output), exist_ok=True)

    # try engine's save_results() first
    try:
        bt.save_results(output)  # if defined in your BacktestEngine
    except Exception:
        with open(output, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)

    perf = results.get('performance', {})

    print("\n📊 SUMMARY")
    if verbose:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        short = {
            'performance': {
                'total_return_pct': perf.get('total_return_pct'),
                'total_pnl': perf.get('total_pnl'),
                'win_rate': perf.get('win_rate'),
                'max_drawdown': perf.get('max_drawdown'),
                'sharpe_ratio': perf.get('sharpe_ratio'),
                'total_trades': perf.get('total_trades'),
            },
            'config': results.get('config', {}),
        }
        print(json.dumps(short, indent=2, ensure_ascii=False))

    job['result_path'] = output
    job['summary'] = {
        'mode': 'backtest',
        'performance': perf,
    }

# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------
@app.route("/")
def index():
    # sort newest first
    ordered = sorted(
        jobs.values(),
        key=lambda j: j['created_at'] or '',
        reverse=True
    )
    return render_template("index.html", jobs=ordered)

@app.route("/start", methods=["POST"])
def start_job():
    mode = request.form.get("mode")
    if mode not in ("live", "backtest"):
        abort(400, "invalid mode")

    if mode == "live":
        params = {
            "capital": request.form.get("capital", type=float),
            "verbose": bool(request.form.get("verbose")),
        }
    else:
        params = {
            "start": request.form.get("start"),
            "end": request.form.get("end"),
            "capital": request.form.get("capital", type=float),
            "output": request.form.get("output", "").strip() or None,
            "verbose": bool(request.form.get("verbose")),
        }

    jid = spawn_job(mode, params)
    return redirect(url_for("view_job", job_id=jid))

@app.route("/run/<job_id>")
def view_job(job_id):
    job = jobs.get(job_id)
    if not job:
        abort(404)
    return render_template("run.html", job=job)

@app.route("/stream/<job_id>")
def stream_logs(job_id):
    job = jobs.get(job_id)
    if not job:
        abort(404)

    def gen():
        q = job["log_queue"]
        while True:
            item = q.get()
            if item is None:
                yield f"data: {json.dumps({'type':'end'})}\n\n"
                break
            payload = json.dumps({'type': 'line', 'data': item})
            yield f"data: {payload}\n\n"

    return Response(
        gen(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # helpful if behind nginx / reverse proxy
        },
    )

@app.route("/status/<job_id>")
def job_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "not found"}), 404

    return jsonify({
        "id": job["id"],
        "mode": job["mode"],
        "status": job["status"],
        "created_at": job["created_at"],
        "started_at": job["started_at"],
        "finished_at": job["finished_at"],
        "result_path": bool(job["result_path"]),
        "summary": job["summary"],
        "error_msg": job["error_msg"],
    })

@app.route("/download/<job_id>")
def download_result(job_id):
    job = jobs.get(job_id)
    if not job:
        abort(404)
    path = job.get("result_path")
    if not path or not os.path.isfile(path):
        abort(404)
    return send_file(path, as_attachment=True)

@app.route("/runs")
def list_runs():
    files = []
    for name in sorted(os.listdir(RUNS_DIR)):
        p = os.path.join(RUNS_DIR, name)
        if os.path.isfile(p):
            files.append({
                "name": name,
                "size": os.path.getsize(p),
            })
    return jsonify({"runs_dir": RUNS_DIR, "files": files})

# -----------------------------------------------------------------------------
# main
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    # if you want LAN access, change host="0.0.0.0"
    app.run(host="127.0.0.1", port=5000, debug=True)
