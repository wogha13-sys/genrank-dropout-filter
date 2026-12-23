#!/usr/bin/env python3
"""빌드 결과(dist/)를 로컬 HTTP로 띄워 Chromium(Playwright)으로 화면·인터랙션·링크를 점검한다.

실행: python3 tests/e2e_check.py [--shots dir]
"""
from __future__ import annotations

import argparse
import functools
import http.server
import os
import socketserver
import threading
import urllib.parse
from pathlib import Path

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/work/chromium-libs/root/usr/lib/x86_64-linux-gnu:/workspace/work/tmpchrom")
CHROME = "/workspace/work/tmpchrom/chromium"

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
PORT = 0  # OS가 빈 포트를 고른다


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(DIST))
    class Reuse(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
    httpd = Reuse(("127.0.0.1", PORT), handler)
    httpd.daemon_threads = True
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    errors = []
    fails = []

    def expect(cond, msg):
        print(("  PASS " if cond else "  FAIL ") + msg)
        if not cond:
            fails.append(msg)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME if os.path.exists(CHROME) else None,
                                     args=["--no-sandbox", "--font-render-hinting=none"] if os.path.exists(CHROME) else [])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"console {m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        # 1) 홈 — 기본 예시 조건
        page.goto(base + "/", wait_until="networkidle")
        counts = page.locator("#results-counts").inner_text()
        print("counts:", counts)
        expect("탈락 2" in counts and "조건부 4" in counts and "도전 가능 12" in counts, "홈 기본 조건: 2/4/12")
        expect(page.locator(".row-fail").count() == 2, "탈락 행 2개")
        expect(page.locator(".row-caution").count() == 4, "조건부 행 4개")
        expect(page.locator(".row-pass").count() == 12, "도전 가능 행 12개")
        expect(page.locator("#combo tr").count() == 8, "판판대로 조합 표 7행+헤더")
        expect("출처: GenRank.com" in page.locator(".site-foot").inner_text(), "푸터 출처 표기")
        expect(page.locator("h1").inner_text().find("탈락") >= 0, "h1")
        if args.shots:
            Path(args.shots).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(Path(args.shots) / "home-desktop.png"), full_page=True)

        # 2) 예비창업으로 바꾸기
        page.locator('label.opt:has(input[name="years"][value="pre"])').click()
        page.wait_for_timeout(150)
        counts_pre = page.locator("#results-counts").inner_text()
        print("counts(pre):", counts_pre, "| url:", page.url)
        expect("탈락 14" in counts_pre and "조건부 2" in counts_pre and "도전 가능 2" in counts_pre, "예비창업: 14/2/2")
        expect("years=pre" in page.url, "URL에 years=pre 반영")
        expect(page.locator('input[name="revenue"]').first.is_disabled(), "예비창업이면 연매출 비활성")
        expect("직접 입력한 조건" in page.locator("#demo-label").inner_text(), "직접 입력 라벨")
        if args.shots:
            page.screenshot(path=str(Path(args.shots) / "home-pre.png"), full_page=True)

        # 3) 되돌리기
        page.locator("#btn-reset").click()
        page.wait_for_timeout(100)
        counts_reset = page.locator("#results-counts").inner_text()
        expect("탈락 2" in counts_reset and "조건부 4" in counts_reset, "되돌리기: 2/4/12")
        expect(page.url.rstrip("/") == base, "되돌리면 쿼리 없음")

        # 4) 탈락 행의 '바꿔보기' 버튼
        first_fix = page.locator(".row-fail .fix").first
        print("first fix:", first_fix.inner_text())
        first_slug = page.locator(".row-fail").first.get_attribute("data-slug")
        first_fix.click()
        page.wait_for_timeout(150)
        counts_fix = page.locator("#results-counts").inner_text()
        print("counts(fix):", counts_fix, "| url:", page.url)
        expect(page.locator(f'.row-fail[data-slug="{first_slug}"]').count() == 0, "바꿔보기 후 해당 사업 탈락 해제")
        expect("years=1-3" in page.url, "바꿔보기가 years=1-3 적용")
        page.locator("#btn-reset").click()

        # 5) 쿼리로 조건 불러오기
        q = urllib.parse.urlencode({"age": "40+", "region": "seoul", "industry": "commerce",
                                    "years": "1-3", "ecommerce": "yes", "revenue": "1.04-10eok", "cash": "5000000"})
        page.goto(base + "/?" + q, wait_until="networkidle")
        counts_q = page.locator("#results-counts").inner_text()
        print("counts(query):", counts_q)
        expect(page.locator('input[name="age"][value="40+"]').is_checked(), "쿼리 age=40+ 체크")
        expect(page.locator('input[name="cash"][value="5000000"]').is_checked(), "쿼리 cash 체크")
        expect("탈락" in counts_q, "쿼리 결과 렌더")
        # 40세 이상 → youth 탈락, commerce+1-3+5백만 → initial caution/pass 등
        expect(page.locator('.row-fail[data-slug="youth-academy-2027"]').count() == 1, "만 40세 이상 청년사관학교 탈락")

        # 6) 페이지 점검
        for path, sel in [
            ("/programs/leap-package-2027.html", "h1"),
            ("/programs/fanfandaero-online-ad-2026.html", "h1"),
            ("/programs/voucher-2026.html", "h1"),
            ("/programs/ifac-arts-2027.html", "h1"),
            ("/programs/", ".prog-item"),
            ("/tools/", ".tool-card"),
            ("/tools/software-ecommerce-platforms.html", ".rank-table tbody tr"),
            ("/tools/software-ai-image.html", ".model-card"),
            ("/questions/e-commerce-platforms-easiest-beginners-launching-first-store-ko.html", ".model-card"),
            ("/brands/" + urllib.parse.quote("스마트스토어") + ".html", "h1"),
            ("/brands/" + urllib.parse.quote("판판대로-온라인-홍보-지원사업") + ".html", "h1"),
            ("/insights/ai-support-awareness.html", ".aware-table tbody tr"),
            ("/about.html", "h1"),
            ("/404.html", "h1"),
        ]:
            resp = page.goto(base + path, wait_until="networkidle")
            ok = resp is not None and resp.status < 400
            n = page.locator(sel).count()
            expect(ok and n > 0, f"{path} [{resp.status if resp else '?'}] {sel} x{n}")
            # 도구 상세 표는 10행
            if path == "/tools/software-ecommerce-platforms.html":
                expect(page.locator(".rank-table tbody tr").count() == 10, "도구 순위행 10개")
                expect(page.locator(".model-card").count() == 18, "도구 질문 3개 × 6곳 = 18 카드")
                if args.shots:
                    page.screenshot(path=str(Path(args.shots) / "tool-desktop.png"), full_page=True)
            if path.startswith("/programs/leap"):
                if args.shots:
                    page.screenshot(path=str(Path(args.shots) / "program-desktop.png"), full_page=True)
            if path.startswith("/insights"):
                if args.shots:
                    page.screenshot(path=str(Path(args.shots) / "insights-desktop.png"), full_page=True)

        # 7) 모바일 뷰포트 홈 (같은 페이지의 뷰포트만 바꿔 메모리 절약)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(base + "/", wait_until="networkidle")
        expect(page.locator("#results-counts").inner_text().find("탈락 2") >= 0, "모바일 홈 렌더")
        # 가로 넘침 확인
        overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        print("mobile overflow px:", overflow)
        expect(overflow <= 2, "모바일 가로 스크롤 없음")
        if args.shots:
            page.screenshot(path=str(Path(args.shots) / "home-mobile.png"), full_page=True)
            page.goto(base + "/tools/software-ecommerce-platforms.html", wait_until="networkidle")
            overflow2 = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            print("mobile tool overflow px:", overflow2)
            expect(overflow2 <= 2, "모바일 도구 페이지 가로 스크롤 없음")
            page.screenshot(path=str(Path(args.shots) / "tool-mobile.png"), full_page=True)

        browser.close()
    httpd.shutdown()

    if errors:
        print("BROWSER ERRORS:")
        for e in errors[:20]:
            print("  ", e)
    else:
        print("browser errors: none")
    print(f"\n결과: {'ALL PASS' if not fails and not errors else 'FAILURES ' + str(len(fails))}")
    return 0 if not fails and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
