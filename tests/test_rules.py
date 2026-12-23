#!/usr/bin/env python3
"""지원사업 규칙 엔진 단위 검증. 실행: python3 -m unittest tests/test_rules.py -v"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build as B  # noqa: E402


def groups(cond):
    res = B.evaluate_all(B.PROGRAMS, cond)
    out = {"fail": [], "caution": [], "pass": []}
    for r in res:
        out[r["group"]].append(r["slug"])
    return out


def res_for(cond, slug):
    return B.evaluate(B.BY_SLUG[slug], cond)


class RuleTests(unittest.TestCase):
    def test_demo_persona(self):
        g = groups(B.DEMO_CONDITION)
        self.assertEqual(len(g["fail"]), 2)
        self.assertEqual(len(g["caution"]), 4)
        self.assertEqual(len(g["pass"]), 12)
        self.assertIn("initial-package-2027", g["fail"])  # 창업 3년 초과
        self.assertIn("startup-ecommerce-2026", g["fail"])  # 무형상품 + 통신판매업 없음
        self.assertIn("leap-package-2027", g["caution"])  # 자부담 현금 부족
        self.assertIn("ifac-arts-2027", g["caution"])  # 마감

    def test_prefounder(self):
        c = {**B.DEMO_CONDITION, "years": "pre"}
        g = groups(c)
        self.assertEqual((len(g["fail"]), len(g["caution"]), len(g["pass"])), (14, 2, 2))
        self.assertIn("modoo-2027", g["pass"])
        self.assertIn("startup-univ-2027", g["pass"])
        # 예비창업자는 창업중심대학 자부담 없음
        r = res_for(c, "startup-univ-2027")
        self.assertEqual(r["cost"]["cash_now"], 0)
        # 소상공인 사업은 사업자등록 필요로 탈락
        for s in ("fanfandaero-online-ad-2026", "voucher-2026", "strong-smallbiz-2026", "local-smallbiz-2026"):
            self.assertIn(s, g["fail"])

    def test_age_and_region_rules(self):
        c = {**B.DEMO_CONDITION, "age": "40+"}
        self.assertIn("youth-academy-2027", groups(c)["fail"])
        c2 = {**B.DEMO_CONDITION, "region": "seoul"}
        r = res_for(c2, "ifac-arts-2027")
        self.assertTrue(any(x["field"] == "region" for x in r["fails"]))

    def test_costs_panfan(self):
        c = {**B.DEMO_CONDITION, "ecommerce": "no"}
        self.assertEqual(res_for(c, "fanfandaero-online-ad-2026")["cost"]["cash_now"], 590_500)
        self.assertEqual(res_for(c, "fanfandaero-livecommerce-2026")["cost"]["cash_now"], 818_500)
        self.assertEqual(res_for(c, "fanfandaero-onlineshoppingmall-2026")["cost"]["cash_now"], 40_500)
        c2 = {**B.DEMO_CONDITION, "ecommerce": "yes"}
        self.assertEqual(res_for(c2, "fanfandaero-online-ad-2026")["cost"]["cash_now"], 550_000)

    def test_costs_package(self):
        c = {**B.DEMO_CONDITION}
        init = res_for(c, "initial-package-2027")["cost"]
        self.assertEqual(init["cash_typical"], 7_142_857)   # 5,000만 ÷ 0.7 × 10%
        self.assertEqual(init["cash_max"], 14_285_714)      # 1억 ÷ 0.7 × 10%
        leap = res_for(c, "leap-package-2027")["cost"]
        self.assertEqual(leap["cash_typical"], 17_142_857)  # 1.2억 ÷ 0.7 × 10%
        non = res_for({**c, "region": "nonmetro"}, "leap-package-2027")["cost"]
        self.assertLess(non["cash_typical"], leap["cash_typical"])  # 비수도권 25% < 30%

    def test_smallbiz_revenue_caps(self):
        base = {**B.DEMO_CONDITION, "years": "3-7", "industry": "food", "revenue": "10-30eok"}
        self.assertIn("strong-smallbiz-2026", groups(base)["fail"])  # 음식점 10억 초과
        base2 = {**B.DEMO_CONDITION, "years": "3-7", "industry": "content", "revenue": "gt30eok"}
        self.assertIn("strong-smallbiz-2026", groups(base2)["fail"])  # 예술·여가 30억 초과
        base3 = {**B.DEMO_CONDITION, "years": "3-7", "industry": "commerce", "revenue": "gt30eok"}
        self.assertNotIn("strong-smallbiz-2026", groups(base3)["fail"])  # 도소매 50억 이내일 수 있음

    def test_voucher_rules(self):
        c = {**B.DEMO_CONDITION, "revenue": "lt104m"}
        self.assertEqual(res_for(c, "voucher-2026")["group"], "pass")
        c2 = {**B.DEMO_CONDITION, "revenue": "1.04-10eok"}
        self.assertIn("voucher-2026", groups(c2)["fail"])
        c3 = {**B.DEMO_CONDITION, "revenue": "lt104m", "years": "lt1"}
        self.assertIn("voucher-2026", groups(c3)["fail"])  # 2026년 개업

    def test_closed_and_open(self):
        c = {**B.DEMO_CONDITION}
        ifac = res_for(c, "ifac-arts-2027")
        self.assertEqual(ifac["group"], "caution")
        self.assertTrue(any(x["field"] == "status" for x in ifac["warns"]))
        voucher = res_for(c, "voucher-2026")
        self.assertEqual(voucher["group"], "pass")
        self.assertEqual(B.BY_SLUG["voucher-2026"]["status"]["state"], "open")

    def test_startup_ecommerce_requires_trade_report(self):
        c = {**B.DEMO_CONDITION, "industry": "commerce", "years": "1-3", "ecommerce": "no"}
        r = res_for(c, "startup-ecommerce-2026")
        self.assertIn("ecommerce", [f["field"] for f in r["fails"]])
        c2 = {**c, "ecommerce": "yes"}
        self.assertEqual(res_for(c2, "startup-ecommerce-2026")["group"], "pass")

    def test_fanfan_combo(self):
        c = {**B.DEMO_CONDITION}
        combo = B.fanfandaero_combo(B.evaluate_all(B.PROGRAMS, c))
        self.assertEqual(combo["used"], 5_382_000)  # 온라인쇼핑몰 1.8 + 물류 1.98 + 상세페이지 1.602
        self.assertEqual([r["slug"] for r in combo["rows"] if r["exceed"]],
                         ["fanfandaero-livecommerce-2026", "fanfandaero-online-ad-2026",
                          "fanfandaero-content-2026", "fanfandaero-product-2026"])


if __name__ == "__main__":
    unittest.main()
