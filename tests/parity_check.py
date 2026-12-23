#!/usr/bin/env python3
"""Python 규칙 엔진(build.evaluate_all)과 브라우저 JS(app.js) 결과가 같은지 조건 조합으로 대조한다.

실행: python3 tests/parity_check.py
"""
from __future__ import annotations

import functools
import http.server
import itertools
import json
import os
import random
import socketserver
import threading
import urllib.parse
from pathlib import Path

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/work/chromium-libs/root/usr/lib/x86_64-linux-gnu:/workspace/work/tmpchrom")
CHROME = "/workspace/work/tmpchrom/chromium"

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build as B  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def make_conditions(n=28):
    conds = [dict(B.DEMO_CONDITION)]
    # 경계 조건
    conds += [
        {"age": "40+", "region": "seoul", "industry": "commerce", "years": "1-3", "ecommerce": "yes",
         "revenue": "1.04-10eok", "cash": 5000000},
        {"age": "under19", "region": "incheon", "industry": "content", "years": "pre", "ecommerce": "no",
         "revenue": "lt104m", "cash": 0},
        {"age": "19-39", "region": "nonmetro", "industry": "food", "years": "3-7", "ecommerce": "no",
         "revenue": "10-30eok", "cash": 20000000},
        {"age": "19-39", "region": "gyeonggi", "industry": "excluded", "years": "gt7", "ecommerce": "yes",
         "revenue": "gt30eok", "cash": 10000000},
        {"age": "19-39", "region": "incheon", "industry": "content", "years": "3-7", "ecommerce": "yes",
         "revenue": "lt104m", "cash": 500000},
        {"age": "19-39", "region": "incheon", "industry": "content", "years": "1-3", "ecommerce": "no",
         "revenue": "lt104m", "cash": 3000000},
    ]
    rnd = random.Random(20261223)
    fields = B.CONDITION_FIELDS
    while len(conds) < n:
        c = {}
        for f in fields:
            opts = f["options"]
            c[f["key"]] = rnd.choice(opts)["value"]
        conds.append(c)
    return conds


def py_result(cond):
    res = B.evaluate_all(B.PROGRAMS, cond)
    out = {"fail": [], "caution": [], "pass": []}
    for r in res:
        out[r["group"]].append(r["slug"])
    return {k: sorted(v) for k, v in out.items()}


def main():
    handler = functools.partial(Quiet, directory=str(DIST))

    class Reuse(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    httpd = Reuse(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    conds = make_conditions(30)
    mismatches = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=CHROME if os.path.exists(CHROME) else None,
                               args=["--no-sandbox"] if os.path.exists(CHROME) else [])
        page = b.new_page(viewport={"width": 1280, "height": 800})
        for i, cond in enumerate(conds):
            q = {k: str(v) for k, v in cond.items() if not (k == "revenue" and cond["years"] == "pre")}
            page.goto(base + "/?" + urllib.parse.urlencode(q), wait_until="networkidle")
            js = page.evaluate("""() => {
                const out = {fail: [], caution: [], pass: []};
                document.querySelectorAll('.row').forEach(el => {
                    const g = [...el.classList].filter(c => c.startsWith('row-')).map(c => c.slice(4))[0];
                    if (out[g]) out[g].push(el.getAttribute('data-slug'));
                });
                return out;
            }""")
            js = {k: sorted(v) for k, v in js.items()}
            py = py_result(cond)
            # revenue가 none인 경우(예비)는 같게 처리
            if js != py:
                mismatches += 1
                print(f"[{i}] MISMATCH cond={cond}")
                for g in ("fail", "caution", "pass"):
                    if js.get(g) != py.get(g):
                        print("   ", g, "py만:", sorted(set(py.get(g, [])) - set(js.get(g, []))),
                              "js만:", sorted(set(js.get(g, [])) - set(py.get(g, []))))
        b.close()
    httpd.shutdown()
    print(f"조건 {len(conds)}개 대조 · 불일치 {mismatches}개")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
