"""Live subprocess panel for interactive notebooks (no extra packages required)."""
import collections
import html
import json
import os
import queue
import re
import signal
import subprocess
import threading
import time


def update_status(state, line):
    """Only display measured percentages; parsing is isolated for testing."""
    if line.startswith("MCV_STATUS "):
        state["stage"] = line.removeprefix("MCV_STATUS ").strip()
        state["percent"] = None
        state["detail"] = ""
    elif line.startswith("MCV_PROGRESS "):
        try:
            data = json.loads(line.removeprefix("MCV_PROGRESS "))
            done, total = float(data["done"]), float(data["total"])
            if 0 <= done <= total and total > 0:
                state["percent"] = round(100 * done / total, 1)
                state["detail"] = str(data.get("detail", ""))
        except (KeyError, ValueError, TypeError):
            pass
    elif not state.get("detail"):
        # Library progress is shown as a log line (may refer to one file only).
        match = re.search(r"(?<!\d)(\d{1,3})%\|", line)
        if match:
            state["activity"] = line.strip()


def panel_html(title, state, lines, elapsed, result="running"):
    esc = html.escape
    label, color = {"running": ("⏳ قيد التشغيل", "#60a5fa"),
                    "complete": ("✓ اكتمل", "#34d399"),
                    "failed": ("✗ توقف بخطأ", "#f87171")}[result]
    pct = state.get("percent")
    if result == "complete":
        pct = 100
    width = f"{pct}%" if pct is not None else "100%"
    percent_text = f"{pct:g}%" if pct is not None else "جاري العمل… (المدة غير محددة)"
    bar = (f'<div style="width:{width};height:100%;border-radius:8px;background:{color};">'
           '</div>') if pct is not None else '<progress style="width:100%;height:12px"></progress>'
    timer = f"{int(elapsed)//60:02d}:{int(elapsed)%60:02d}"
    detail = esc(state.get("detail", ""))
    logs = esc("\n".join(lines))
    return f'''<div dir="rtl" style="font:15px system-ui,sans-serif;background:#111827;color:#e5e7eb;padding:16px;border:1px solid #374151;border-radius:12px;max-width:860px">
    <div style="display:flex;justify-content:space-between;gap:12px"><strong>MCV ANIME ENGINE · {esc(title)}</strong><strong style="color:{color}">{label}</strong></div>
    <div style="margin-top:12px;font-size:16px">{esc(state.get("stage",title))}</div>
    <div style="display:flex;justify-content:space-between;margin:8px 0"><span>{percent_text}</span><span dir="ltr">{timer}</span></div>
    <div style="background:#374151;border-radius:8px;height:12px;overflow:hidden">{bar}</div>
    <div dir="auto" style="color:#a7c9f6;margin:8px 0;overflow-wrap:anywhere">{detail}</div>
    <pre dir="ltr" style="background:#030712;padding:10px;border-radius:8px;max-height:200px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;color:#d1d5db">{logs or "Waiting for process output…"}</pre>
    <small style="color:#9ca3af">العداد يعرض وقت التشغيل الفعلي. النسبة لا تظهر إلا عند توفر قياس حقيقي.</small>
    </div>'''


def run_live(args, title, *, env=None, on_update=None):
    """Stream stdout/stderr incl. CR-only tqdm, with timed heartbeat."""
    started = time.monotonic()
    state = {"stage": title, "percent": None, "detail": "", "activity": ""}
    lines = collections.deque(maxlen=12)
    if on_update is None:
        from IPython.display import HTML, display
        handle = display(HTML(panel_html(title, state, lines, 0)), display_id=True)
        def on_update(markup):
            if handle is not None:
                handle.update(HTML(markup))
            else:
                print(markup)
    on_update(panel_html(title, state, lines, 0))
    child_env = dict(os.environ if env is None else env)
    child_env["PYTHONUNBUFFERED"] = "1"
    child_env["HF_HUB_DISABLE_PROGRESS_BARS"] = "0"
    child_env["TQDM_MININTERVAL"] = "0.5"
    child_env["COLUMNS"] = "100"
    p = subprocess.Popen([str(a) for a in args], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", bufsize=1, env=child_env,
                         start_new_session=True)
    q = queue.Queue()
    def reader():
        try:
            for line in p.stdout:
                q.put(line.rstrip())
        finally:
            q.put(None)
    worker = threading.Thread(target=reader, daemon=True)
    worker.start()
    last = 0
    try:
        done = False
        while not done:
            try:
                line = q.get(timeout=0.5)
            except queue.Empty:
                line = ""
            if line is None:
                done = True
            elif line:
                update_status(state, line)
                if not line.startswith("MCV_PROGRESS "):
                    lines.append(line[-1200:])
            now = time.monotonic()
            if now - last >= 0.7 or done:
                on_update(panel_html(title, state, lines, now-started))
                last = now
        code = p.wait()
    except BaseException:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
        on_update(panel_html(title, state, lines, time.monotonic()-started, "failed"))
        raise
    finally:
        p.stdout.close()
        worker.join(timeout=1)
    on_update(panel_html(title, state, lines, time.monotonic()-started,
                         "complete" if code == 0 else "failed"))
    if code:
        raise subprocess.CalledProcessError(code, args)
