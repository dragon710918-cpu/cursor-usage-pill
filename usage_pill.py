# -*- coding: utf-8 -*-
from __future__ import annotations
import json, os, sqlite3, ssl, subprocess, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
USAGE_URL = 'https://cursor.com/api/usage-summary'
USAGE_URL_ALT = 'https://cursor.com/api/usage'
def db_path() -> Path:
    return Path(os.environ.get('APPDATA', '')) / 'Cursor' / 'User' / 'globalStorage' / 'state.vscdb'
def read_token() -> str:
    con = sqlite3.connect(str(db_path()))
    try:
        key = 'cursorAuth/' + 'accessToken'
        row = con.execute('SELECT value FROM ItemTable WHERE key = ?', (key,)).fetchone()
    finally:
        con.close()
    token = ((row[0] if row else '') or '').strip()
    if not token:
        raise RuntimeError('Cursor login not found. Sign in to Cursor first.')
    return token
def user_id_from_jwt(token: str) -> str:
    import base64
    payload = token.split('.')[1]
    pad = '=' * ((4 - len(payload) % 4) % 4)
    data = json.loads(base64.urlsafe_b64decode(payload + pad).decode('utf-8'))
    return str(data.get('sub') or '').split('|')[-1]
def fetch_json(url: str, token: str) -> dict:
    uid = user_id_from_jwt(token)
    req = urllib.request.Request(url, headers={'Cookie': f'WorkosCursorSessionToken={uid}::{token}', 'Content-Type': 'application/json', 'User-Agent': 'UsagePill/1.0'})
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        return json.loads(resp.read().decode('utf-8'))
def zh_reset(reset_at: str | None) -> str:
    if not reset_at:
        return 'No reset time'
    end = datetime.fromisoformat(str(reset_at).replace('Z', '+00:00'))
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    seconds = (end - datetime.now(timezone.utc)).total_seconds()
    if seconds <= 0:
        return 'Resetting soon'
    hours = int(seconds // 3600)
    days, rem_h = divmod(hours, 24)
    if days > 0:
        return f'{days}d {rem_h}h until reset'
    minutes = int((seconds % 3600) // 60)
    if hours > 0:
        return f'{hours}h {minutes}m until reset'
    return f'{max(1, minutes)}m until reset'
def metric_percent(metric):
    if not isinstance(metric, dict):
        return None
    for key in ('totalPercentUsed', 'autoPercentUsed', 'apiPercentUsed'):
        val = metric.get(key)
        if isinstance(val, (int, float)):
            return float(val)
    used, limit = metric.get('used'), metric.get('limit')
    if isinstance(used, (int, float)) and isinstance(limit, (int, float)) and limit > 0:
        return used / limit * 100
    return None
def parse_message_percent(text):
    if not text:
        return None
    import re
    m = re.search(r'(\d+(?:\.\d+)?)\s*%', text)
    return float(m.group(1)) if m else None
def summarize(summary: dict):
    iu = summary.get('individualUsage') if isinstance(summary, dict) else None
    iu = iu if isinstance(iu, dict) else {}
    percent = None
    for key in ('plan', 'overall', 'onDemand'):
        percent = metric_percent(iu.get(key))
        if percent is not None:
            break
    if percent is None:
        percent = parse_message_percent(summary.get('autoModelSelectedDisplayMessage')) or parse_message_percent(summary.get('namedModelSelectedDisplayMessage')) or 0.0
    reset_at = summary.get('billingCycleEnd') or summary.get('billingCycleResetAt') or (iu.get('plan') or {}).get('resetAt') or (iu.get('onDemand') or {}).get('resetAt') or (iu.get('overall') or {}).get('resetAt')
    return round(percent), zh_reset(reset_at)
def load_usage():
    token = read_token()
    try:
        return summarize(fetch_json(USAGE_URL, token))
    except Exception:
        usage = fetch_json(USAGE_URL_ALT, token)
        start = usage.get('startOfMonth')
        nums = []
        for val in usage.values():
            if isinstance(val, dict) and isinstance(val.get('numRequests'), (int, float)):
                cap = val.get('maxRequestUsage')
                if isinstance(cap, (int, float)) and cap > 0:
                    nums.append(val.get('numRequests') / cap * 100)
        return (round(max(nums)) if nums else 0), zh_reset(start)
def muse_usage_file() -> Path:
    return Path(__file__).with_name('muse-usage.json')
def load_muse_usage():
    """Read Muse usage from muse-usage.json beside this program.

    Muse has no API for external programs, so Muse itself writes this
    small file periodically. Returns (used_pct, reset_text, stale) or None.
    """
    try:
        data = json.loads(muse_usage_file().read_text(encoding='utf-8-sig'))
        pct = round(float(data['weekly_used_percent']))
        reset = zh_reset(data.get('weekly_reset_at'))
        stale = False
        updated = data.get('updated_at')
        if updated:
            when = datetime.fromisoformat(str(updated).replace('Z', '+00:00'))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            stale = (datetime.now(timezone.utc) - when).total_seconds() > 3600
        return pct, reset, stale
    except Exception:
        return None
def cursor_icon_png() -> Path:
    return Path(__file__).with_name('cursor-icon.png')
def position_file() -> Path:
    return Path(__file__).with_name('window-position.json')
def load_position():
    path = position_file()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return {'x': int(data['x']), 'y': int(data['y'])}
    except Exception:
        return None
def save_position(root):
    position_file().write_text(json.dumps({'x': root.winfo_x(), 'y': root.winfo_y()}, ensure_ascii=False), encoding='utf-8')
def start_ui():
    import threading, tkinter as tk
    lock_file = open(Path(__file__).with_name('usage-pill.lock'), 'a+b')
    try:
        import msvcrt
        msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return
    root = tk.Tk()
    root.title('Usage')
    root.overrideredirect(True)
    root.attributes('-topmost', True)
    root.configure(bg='#111827')
    saved = load_position()
    wrap = tk.Frame(root, bg='#2dd4bf', padx=1, pady=1)
    wrap.pack(fill='both', expand=True)
    inner = tk.Frame(wrap, bg='#111827')
    inner.pack(fill='both', expand=True, padx=6, pady=2)
    text_var = tk.StringVar(value='Loading...')
    label = tk.Label(inner, textvariable=text_var, fg='#e5e7eb', bg='#111827', font=('Segoe UI', 10), anchor='w')
    label.grid(row=0, column=0, sticky='w')
    close_btn = tk.Label(inner, text='x', fg='#94a3b8', bg='#111827', font=('Segoe UI', 9), cursor='hand2')
    close_btn.grid(row=0, column=1, sticky='e', padx=(6, 0))
    # Muse (M) row: weekly used % + reset, read from muse-usage.json
    muse_var = tk.StringVar(value='M Loading...')
    muse_label = tk.Label(inner, textvariable=muse_var, fg='#e5e7eb', bg='#111827', font=('Segoe UI', 10), anchor='w')
    muse_label.grid(row=1, column=0, sticky='w')
    refresh_btn = tk.Label(inner, text='\u21bb', fg='#e5e7eb', bg='#111827', font=('Segoe UI Symbol', 11), cursor='hand2')
    refresh_btn.grid(row=1, column=1, sticky='e', padx=(6, 0))
    def apply_size_keep_place():
        root.update_idletasks()
        w, h = wrap.winfo_reqwidth(), wrap.winfo_reqheight()
        x, y = root.winfo_x(), root.winfo_y()
        if x <= 0 and y <= 0 and saved:
            x, y = saved['x'], saved['y']
        elif x <= 0 and y <= 0:
            x = max(16, root.winfo_screenwidth() - w - 36); y = 56
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = max(0, min(x, sw - max(w, 40))); y = max(0, min(y, sh - max(h, 24)))
        root.geometry(f'{w}x{h}+{x}+{y}')
    def muse_poll():
        res = load_muse_usage()
        if res is None:
            result = 'M \u2014'
        else:
            pct, reset, stale = res
            result = f'M {pct}%  {reset}' + (' (stale)' if stale else '')
        if muse_var.get() != result:
            muse_var.set(result); apply_size_keep_place()
    def paint(ok=True):
        muse_poll()
        def work():
            try:
                pct, reset = load_usage(); result = f'{pct}%  {reset}'
            except Exception:
                result = 'Usage unavailable, retry later'
            def apply():
                if text_var.get() != result:
                    text_var.set(result); apply_size_keep_place()
            root.after(0, apply)
        threading.Thread(target=work, daemon=True).start()
        if ok:
            root.after(300000, paint)
    def start_move(event):
        root._dx, root._dy = event.x, event.y
    def do_move(event):
        root.geometry(f'+{root.winfo_x() + event.x - getattr(root, "_dx", 0)}+{root.winfo_y() + event.y - getattr(root, "_dy", 0)}')
    def end_move(_event=None):
        save_position(root)
    def close(_event=None):
        save_position(root)
        try: lock_file.close()
        except Exception: pass
        root.destroy()
    def refresh_clicked(_event=None):
        muse_poll()
        try:
            refresh_btn.configure(fg='#2dd4bf')
            root.after(700, lambda: refresh_btn.configure(fg='#e5e7eb'))
        except Exception:
            pass
        paint(False)
        return 'break'
    refresh_btn.bind('<Button-1>', refresh_clicked)
    for widget in (inner, label, muse_label, wrap):
        widget.bind('<Button-1>', start_move); widget.bind('<B1-Motion>', do_move); widget.bind('<ButtonRelease-1>', end_move)
    close_btn.bind('<Button-1>', close); root.protocol('WM_DELETE_WINDOW', close)
    if saved:
        root.geometry(f'+{saved["x"]}+{saved["y"]}')
    paint(); root.mainloop()
if __name__ == '__main__':
    log_path = Path(__file__).with_name('usage-pill.log')
    try:
        start_ui()
    except Exception as exc:
        log_path.write_text(f'{exc}' + chr(10), encoding='utf-8')
