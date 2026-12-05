"""
API Preview - a small Postman-style tool built with tkinter.

Features
  * GET / POST / PUT / DELETE (plus PATCH, HEAD)
  * Query params, headers and JSON/text body editors (request tabs)
  * Response shown in tabs: Body (pretty JSON), Headers, Raw, Request Preview
  * Status code, time and size in the status bar
  * Requests run in a background thread so the UI never freezes

Only the Python standard library is used - no pip install needed.
Run:  python api_preview.py
"""

import json
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
from tkinter import ttk, messagebox

DEFAULT_URL = "https://jsonplaceholder.typicode.com/posts/1"
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"]
SAMPLE_BODY = '{\n  "title": "foo",\n  "body": "bar",\n  "userId": 1\n}'
BODY_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class ApiPreviewApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("API Preview")
        self.geometry("980x720")
        self.minsize(760, 560)

        self._build_style()
        self._build_top_bar()
        self._build_panes()
        self._build_status_bar()

        self.bind("<Control-Return>", lambda e: self.send_request())
        self.on_method_change()

    # ------------------------------------------------------------------ UI
    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Send.TButton", font=("Segoe UI", 10, "bold"), padding=6)
        style.configure("TNotebook.Tab", padding=(14, 6))

    def _build_top_bar(self):
        bar = ttk.Frame(self, padding=10)
        bar.pack(fill="x")

        self.method_var = tk.StringVar(value="GET")
        method_box = ttk.Combobox(bar, textvariable=self.method_var, values=METHODS,
                                  width=8, state="readonly")
        method_box.pack(side="left")
        method_box.bind("<<ComboboxSelected>>", lambda e: self.on_method_change())

        self.url_var = tk.StringVar(value=DEFAULT_URL)
        url_entry = ttk.Entry(bar, textvariable=self.url_var, font=("Consolas", 10))
        url_entry.pack(side="left", fill="x", expand=True, padx=8)
        url_entry.bind("<Return>", lambda e: self.send_request())

        self.send_btn = ttk.Button(bar, text="Send  ▶", style="Send.TButton",
                                   command=self.send_request)
        self.send_btn.pack(side="left")

    def _build_panes(self):
        paned = ttk.PanedWindow(self, orient="vertical")
        paned.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        # ---- Request tabs
        req_frame = ttk.LabelFrame(paned, text="Request", padding=4)
        self.req_tabs = ttk.Notebook(req_frame)
        self.req_tabs.pack(fill="both", expand=True)

        self.params_text = self._make_text_tab(
            self.req_tabs, "Params",
            hint="One per line:  key=value   (added to the URL query string)")
        self.headers_text = self._make_text_tab(
            self.req_tabs, "Headers",
            hint="One per line:  Header-Name: value")
        self.headers_text.insert("1.0", "Accept: application/json")
        self.body_text = self._make_text_tab(
            self.req_tabs, "Body",
            hint="Raw body. Valid JSON is sent as application/json.")
        paned.add(req_frame, weight=1)

        # ---- Response tabs
        res_frame = ttk.LabelFrame(paned, text="Response", padding=4)
        self.res_tabs = ttk.Notebook(res_frame)
        self.res_tabs.pack(fill="both", expand=True)

        self.res_body = self._make_text_tab(self.res_tabs, "Body", readonly=True)
        self.res_headers = self._make_text_tab(self.res_tabs, "Headers", readonly=True)
        self.res_raw = self._make_text_tab(self.res_tabs, "Raw", readonly=True)
        self.res_preview = self._make_text_tab(self.res_tabs, "Request Preview", readonly=True)
        paned.add(res_frame, weight=2)

    def _make_text_tab(self, notebook, title, hint=None, readonly=False):
        frame = ttk.Frame(notebook, padding=4)
        notebook.add(frame, text=title)
        if hint:
            ttk.Label(frame, text=hint, foreground="#666").pack(anchor="w", pady=(0, 3))

        wrap = ttk.Frame(frame)
        wrap.pack(fill="both", expand=True)
        text = tk.Text(wrap, wrap="none", font=("Consolas", 10), undo=True,
                       relief="solid", borderwidth=1)
        ysb = ttk.Scrollbar(wrap, orient="vertical", command=text.yview)
        xsb = ttk.Scrollbar(wrap, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        ysb.pack(side="right", fill="y")
        xsb.pack(side="bottom", fill="x")
        text.pack(side="left", fill="both", expand=True)

        if readonly:
            text.configure(state="disabled", background="#fafafa")
            # simple JSON-ish coloring tags
            text.tag_configure("ok", foreground="#1a7f37")
            text.tag_configure("err", foreground="#cf222e")
        return text

    def _build_status_bar(self):
        self.status_var = tk.StringVar(value="Ready  ·  Ctrl+Enter to send")
        bar = ttk.Label(self, textvariable=self.status_var, anchor="w",
                        relief="sunken", padding=(8, 3))
        bar.pack(fill="x", side="bottom")

    # ------------------------------------------------------------- helpers
    def on_method_change(self):
        method = self.method_var.get()
        if method in ("POST", "PUT", "PATCH") and not self.body_text.get("1.0", "end").strip():
            self.body_text.insert("1.0", SAMPLE_BODY)
        self.req_tabs.select(2 if method in BODY_METHODS else 0)

    def _set_text(self, widget, content):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    @staticmethod
    def _parse_lines(raw, sep):
        result = {}
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or sep not in line:
                continue
            k, v = line.split(sep, 1)
            result[k.strip()] = v.strip()
        return result

    # ---------------------------------------------------------- send logic
    def send_request(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Please enter a URL.")
            return
        if not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
            self.url_var.set(url)

        method = self.method_var.get()
        params = self._parse_lines(self.params_text.get("1.0", "end"), "=")
        headers = self._parse_lines(self.headers_text.get("1.0", "end"), ":")
        body_raw = self.body_text.get("1.0", "end").strip()

        # merge params into URL
        if params:
            parts = urllib.parse.urlsplit(url)
            query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
            query.extend(params.items())
            url = urllib.parse.urlunsplit(
                parts._replace(query=urllib.parse.urlencode(query)))

        data = None
        if body_raw and method in BODY_METHODS:
            data = body_raw.encode("utf-8")
            if not any(h.lower() == "content-type" for h in headers):
                try:
                    json.loads(body_raw)
                    headers["Content-Type"] = "application/json"
                except ValueError:
                    headers["Content-Type"] = "text/plain; charset=utf-8"

        headers.setdefault("User-Agent", "ApiPreview/1.0")

        self._show_request_preview(method, url, headers, body_raw if data else "")
        self.send_btn.configure(state="disabled", text="Sending…")
        self.status_var.set(f"{method} {url} …")

        threading.Thread(target=self._worker,
                         args=(method, url, headers, data), daemon=True).start()

    def _worker(self, method, url, headers, data):
        start = time.perf_counter()
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = resp.read()
                result = dict(status=resp.status, reason=resp.reason,
                              headers=list(resp.headers.items()), body=payload)
        except urllib.error.HTTPError as e:  # 4xx / 5xx still carry a body
            result = dict(status=e.code, reason=e.reason,
                          headers=list(e.headers.items()), body=e.read())
        except Exception as e:  # network / DNS / timeout / bad URL
            result = dict(error=f"{type(e).__name__}: {e}")
        result["elapsed"] = time.perf_counter() - start
        self.after(0, self._show_response, result)

    # --------------------------------------------------------- show result
    def _show_request_preview(self, method, url, headers, body):
        lines = [f"{method} {url}", ""]
        lines += [f"{k}: {v}" for k, v in headers.items()]
        if body:
            lines += ["", body]
        self._set_text(self.res_preview, "\n".join(lines))

    def _show_response(self, r):
        self.send_btn.configure(state="normal", text="Send  ▶")

        if "error" in r:
            self._set_text(self.res_body, r["error"])
            self._set_text(self.res_headers, "")
            self._set_text(self.res_raw, r["error"])
            self.res_tabs.select(0)
            self.status_var.set(f"Error  ·  {r['error']}")
            return

        raw_bytes = r["body"]
        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raw_text = raw_bytes.decode("latin-1", errors="replace")

        try:
            pretty = json.dumps(json.loads(raw_text), indent=2, ensure_ascii=False)
        except ValueError:
            pretty = raw_text  # not JSON (HTML, plain text, empty, ...)

        headers_txt = "\n".join(f"{k}: {v}" for k, v in r["headers"])

        self._set_text(self.res_body, pretty or "(empty body)")
        self._set_text(self.res_headers, headers_txt)
        self._set_text(self.res_raw, raw_text or "(empty body)")
        self.res_tabs.select(0)

        size = len(raw_bytes)
        size_txt = f"{size} B" if size < 1024 else f"{size / 1024:.1f} KB"
        self.status_var.set(
            f"{r['status']} {r['reason']}  ·  {r['elapsed'] * 1000:.0f} ms  ·  {size_txt}")


if __name__ == "__main__":
    ApiPreviewApp().mainloop()
