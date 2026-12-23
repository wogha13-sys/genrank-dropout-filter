#!/usr/bin/env python3
"""「탈락 필터」 정적 사이트 빌더.

입력:
  data/genrank_cache.json  — scripts/fetch_genrank.py 가 GenRank.com API v2에서 받은 응답
  data/programs.json       — 지원사업 자격·실부담 데이터(스크립트 build_programs_data.py 생성)
  data/workflows.json      — 지원사업 ↔ 준비 도구 카테고리 연결
출력:
  dist/                    — 정적 HTML/CSS/JS/OG 이미지/sitemap/robots (GitHub Pages 등에 그대로 배포 가능)

환경변수:
  SITE_URL   배포 후 기본 URL (예: https://dropout-filter.example.com) — canonical/og:url 에 사용
  SITE_BASE  하위 경로 배포 시 prefix (예: /dropout-filter, 기본 "")
"""
from __future__ import annotations

import json
import math
import os
import shutil
import urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"

SITE_URL = os.environ.get("SITE_URL", "https://dropout-filter.example.com").rstrip("/")
SITE_BASE = os.environ.get("SITE_BASE", "").rstrip("/")
KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
TODAY = NOW.date().isoformat()

SURFACE_LABELS = {
    "openai/gpt-6-luna": "ChatGPT",
    "serpapi/naver-ai-overview": "네이버 AI 브리핑",
    "anthropic/claude-haiku-5.5": "Claude",
    "google/gemini-3.5-flash-lite": "Gemini",
    "serpapi/google-ai-overview": "구글 AI 개요",
    "serpapi/naver-ai-mode": "네이버 AI탭",
}
SURFACE_MODEL_NAMES = {
    "openai/gpt-6-luna": "GPT-6 Luna",
    "serpapi/naver-ai-overview": "Naver AI Briefing",
    "anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
    "google/gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "serpapi/google-ai-overview": "Google AI Overviews",
    "serpapi/naver-ai-mode": "Naver AI Tab",
}

# 지원사업·플랫폼 인식 집계에 쓰는 엔티티(기관 제외 10개)
AWARENESS_PROGRAM_SLUGS = [
    "모두의창업", "판판대로", "판판대로-온라인-홍보-지원사업", "소상공인24",
    "희망리턴패키지", "소상공인-경영안정-바우처", "경영안정바우처",
    "온라인-판로지원사업", "소상공인-정책자금-소진공", "소상공인시장진흥공단-소진공",
]
AWARENESS_ORG_SLUGS = ["k-startup", "창업진흥원"]

# ── 조건 선택지 ─────────────────────────────────────────────────────
CONDITION_FIELDS = [
    {"key": "age", "no": "01", "label": "나이", "options": [
        {"value": "19-39", "label": "만 19~39세"},
        {"value": "40+", "label": "만 40세 이상"},
        {"value": "under19", "label": "만 19세 미만"},
    ]},
    {"key": "region", "no": "02", "label": "사업장 지역", "options": [
        {"value": "incheon", "label": "인천"},
        {"value": "seoul", "label": "서울"},
        {"value": "gyeonggi", "label": "경기"},
        {"value": "nonmetro", "label": "비수도권"},
    ]},
    {"key": "industry", "no": "03", "label": "업종", "options": [
        {"value": "content", "label": "콘텐츠·교육·공연"},
        {"value": "commerce", "label": "온라인 판매·커머스"},
        {"value": "food", "label": "음식점·숙박"},
        {"value": "manufacturing", "label": "제조·건설·운수"},
        {"value": "retail", "label": "도소매·소매"},
        {"value": "it", "label": "IT·기술·서비스"},
        {"value": "beauty", "label": "미용·기타 서비스"},
        {"value": "excluded", "label": "유흥·사행업"},
    ]},
    {"key": "years", "no": "04", "label": "창업연차", "options": [
        {"value": "pre", "label": "예비창업(사업자 없음)"},
        {"value": "lt1", "label": "1년 미만(2026년 개업)"},
        {"value": "1-3", "label": "1~3년(2023~2025년 개업)"},
        {"value": "3-7", "label": "3~7년(2019~2022년 개업)"},
        {"value": "gt7", "label": "7년 초과(2018년 이전)"},
    ]},
    {"key": "ecommerce", "no": "05", "label": "통신판매업 신고", "options": [
        {"value": "yes", "label": "있음"},
        {"value": "no", "label": "없음"},
    ]},
    {"key": "revenue", "no": "06", "label": "연매출 (2025년)", "options": [
        {"value": "lt104m", "label": "1억 400만 원 미만"},
        {"value": "1.04-10eok", "label": "1억 400만~10억 원"},
        {"value": "10-30eok", "label": "10억~30억 원"},
        {"value": "gt30eok", "label": "30억 원 초과"},
    ]},
    {"key": "cash", "no": "07", "label": "자부담 가능 현금", "options": [
        {"value": 0, "label": "0원"},
        {"value": 500000, "label": "50만 원"},
        {"value": 1000000, "label": "100만 원"},
        {"value": 3000000, "label": "300만 원"},
        {"value": 5000000, "label": "500만 원"},
        {"value": 10000000, "label": "1,000만 원"},
        {"value": 20000000, "label": "2,000만 원"},
    ]},
]
DEMO_CONDITION = {
    "age": "19-39", "region": "incheon", "industry": "content", "years": "3-7",
    "ecommerce": "no", "revenue": "lt104m", "cash": 1000000,
}
DEMO_LABEL = "예시 조건: 인천 · 만 32세 · 콘텐츠·교육·공연 · 2023년 개업(3~7년) · 통신판매업 없음 · 연매출 1억 400만 원 미만 · 자부담 가능 현금 100만 원"

REVENUE_LEVEL = {"none": 0, "lt104m": 1, "1.04-10eok": 2, "10-30eok": 3, "gt30eok": 4}
# 업종별 소상공인 매출 상한(레벨): 예술·여가 30억(3), 도소매·정보통신 50억(4), 음식·숙박·개인서비스 10억(2)
SMALLBIZ_CAP = {"content": 3, "commerce": 4, "retail": 4, "food": 2, "manufacturing": 4,
                "it": 4, "beauty": 2, "excluded": 0}
INDUSTRY_NAME = {o["value"]: o["label"] for o in CONDITION_FIELDS[2]["options"]}
YEARS_NAME = {o["value"]: o["label"] for o in CONDITION_FIELDS[3]["options"]}
CASH_NAME = {o["value"]: o["label"] for o in CONDITION_FIELDS[6]["options"]}


# ── 포맷 ───────────────────────────────────────────────────────────────
def won_exact(n: int | None) -> str:
    if n is None:
        return "공고 확인"
    return f"{int(n):,}원"


def won_man(n: int | None) -> str:
    if n is None:
        return "공고 확인"
    if n == 0:
        return "0원"
    if n >= 100_000_000:
        eok = n // 100_000_000
        man = round((n % 100_000_000) / 10_000)
        return f"{eok}억" + (f" {man:,}만 원" if man else " 원")
    return f"{round(n / 10_000):,}만 원"


def eok(n: int) -> str:
    if n is None:
        return "—"
    if n >= 100_000_000:
        v = n / 100_000_000
        return f"{v:.1f}억 원" if v != int(v) else f"{int(v)}억 원"
    return won_man(n)


# ── 규칙 엔진 (JS assets/app.js 의 evaluate 와 같은 규칙) ─────────────
def check_ok(chk: dict, cond: dict) -> bool:
    v = cond.get(chk["field"])
    k = chk["kind"]
    if k == "in":
        return v in chk.get("values", [])
    if k == "not_in":
        return v not in chk.get("values", [])
    if k == "smallbiz":
        rev = "none" if cond.get("years") == "pre" else v
        lvl = REVENUE_LEVEL.get(rev, 0)
        cap = SMALLBIZ_CAP.get(cond.get("industry"), 0)
        return rev != "none" and lvl <= cap
    if k == "level_lte":
        rev = "none" if cond.get("years") == "pre" else v
        return REVENUE_LEVEL.get(rev, 0) <= REVENUE_LEVEL.get(chk.get("value"), 0) and rev != "none"
    raise ValueError(f"unknown check kind: {k}")


def cash_available(cond: dict) -> int:
    return int(cond.get("cash") or 0)


def compute_cost(program: dict, cond: dict) -> dict:
    c = program["cost"]
    kind = c["kind"]
    if kind == "fixed":
        base = int(c.get("self_now") or 0)
        extra = 0
        extra_reason = None
        if c.get("ecommerce_extra") and cond.get("ecommerce") == "no":
            extra = int(c["ecommerce_extra"])
            extra_reason = "통신판매업 신고 등록면허세(40,500원/년) — 미신고 시 선행 비용"
        total = base + extra
        sub = []
        if c.get("self_share"):
            sub.append(f"자부담 {won_exact(c['self_share'])} + 부가세 {won_exact(c['vat'])}")
        if extra:
            sub.append(f"통신판매업 신고 {won_exact(extra)}")
        return {
            "kind": kind, "cash_now": total, "base": base, "extra": extra, "extra_reason": extra_reason,
            "cash_typical": total, "cash_max": total, "self_total": total, "self_total_max": total,
            "cash_check": total,
            "main": won_exact(total),
            "sub": " + ".join(sub) if sub else "자부담·부가세 없음",
            "has_extra": bool(extra),
        }
    if kind == "package":
        pre_exempt = bool(c.get("pre_no_burden")) and cond.get("years") == "pre"
        if pre_exempt:
            return {"kind": kind, "cash_now": 0, "base": 0, "extra": 0, "extra_reason": None,
                    "cash_typical": 0, "cash_max": 0, "self_total": 0, "self_total_max": 0,
                    "cash_check": 0, "main": "0원", "sub": "예비창업자는 자부담 없음(2026년 기준)",
                    "has_extra": False, "pre_exempt": True}
        region_key = "nonmetro" if cond.get("region") == "nonmetro" else "metro"
        burden_rate, cash_rate = c["burden"][region_key]
        gov_t = c["gov_typical"]
        gov_m = c["gov_max"]
        total_t = gov_t / (1 - burden_rate)
        total_m = gov_m / (1 - burden_rate)
        cash_t = round(total_t * cash_rate)
        cash_m = round(total_m * cash_rate)
        self_t = round(total_t * burden_rate)
        self_m = round(total_m * burden_rate)
        region_label = "비수도권(최대 25%)" if region_key == "nonmetro" else "수도권(30%)"
        return {
            "kind": kind, "cash_now": cash_t, "base": cash_t, "extra": 0, "extra_reason": None,
            "cash_typical": cash_t, "cash_max": cash_m,
            "self_total": self_t, "self_total_max": self_m,
            "cash_check": cash_t,
            "main": f"현금 약 {won_man(cash_t)}",
            "sub": (f"평균 지원 {won_man(gov_t)} 기준(총사업비의 {int(cash_rate*100)}%) · "
                    f"최대 지원 {won_man(gov_m)} 시 현금 {won_man(cash_m)} · 현물 별도 · {region_label}"),
            "has_extra": False, "region_label": region_label,
            "burden_rate": burden_rate, "cash_rate": cash_rate,
        }
    if kind == "match20":
        self_total = int(c.get("self_total") or 0)
        return {
            "kind": kind, "cash_now": 0, "base": 0, "extra": 0, "extra_reason": None,
            "cash_typical": 0, "cash_max": 0, "self_total": self_total, "self_total_max": self_total,
            "cash_check": 0,
            "main": "현금 0원",
            "sub": f"자부담 {won_man(self_total)}은 대표 인건비·임차료 등 현물로 대체 가능(총사업비의 20%)",
            "has_extra": False,
        }
    # none
    return {"kind": kind, "cash_now": 0, "base": 0, "extra": 0, "extra_reason": None,
            "cash_typical": 0, "cash_max": 0, "self_total": 0, "self_total_max": 0,
            "cash_check": 0, "main": "0원",
            "sub": c.get("note") or "자부담 없음(지원금 지급형)", "has_extra": False}


def evaluate(program: dict, cond: dict) -> dict:
    fails, warns = [], []
    for chk in program["checks"]:
        if not check_ok(chk, cond):
            item = {
                "field": chk["field"], "text": chk["fail"], "label": chk["label"],
                "fix_values": chk.get("fix_values") or [],
                "fix_field": chk["field"],
            }
            if chk.get("level") == "warn":
                warns.append({**item, "kind": "check"})
            else:
                fails.append(item)
    cost = compute_cost(program, cond)
    if not fails:
        if cost["cash_check"] > cash_available(cond):
            warns.append({
                "field": "cash", "kind": "cash",
                "text": (f"자부담 가능액 부족 — 현금 {won_man(cost['cash_check'])} 필요"
                         f" (평균 지원 기준, 최대 기준 {won_man(cost['cash_max'])})"
                         if cost["kind"] == "package" else
                         f"자부담 가능액 부족 — 실부담 현금 {won_exact(cost['cash_check'])} 필요"),
                "fix_values": [], "fix_field": "cash",
                "fix_amount": cost["cash_check"],
            })
        if program["status"]["state"] == "closed":
            warns.append({
                "field": "status", "kind": "status", "text":
                    f"이번 회차 접수 마감({program['status']['deadline_text']}) — 다음 공고 확인",
                "fix_values": [],
            })
    group = "fail" if fails else ("caution" if warns else "pass")
    return {"slug": program["slug"], "group": group, "fails": fails, "warns": warns, "cost": cost}


def evaluate_all(programs: list[dict], cond: dict) -> list[dict]:
    return [evaluate(p, cond) for p in programs]


# ── 데이터 로드 ────────────────────────────────────────────────────
def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


CACHE = load_json(ROOT / "data" / "genrank_cache.json")
PROGRAMS_DOC = load_json(ROOT / "data" / "programs.json")
WORKFLOWS_DOC = load_json(ROOT / "data" / "workflows.json")
PROGRAMS = PROGRAMS_DOC["programs"]
BY_SLUG = {p["slug"]: p for p in PROGRAMS}
WORKFLOWS = WORKFLOWS_DOC["categories"]
WORKFLOW_BY_KEY = {w["key"]: w for w in WORKFLOWS}

WEEK = CACHE["week_start"]
WEEK_LABEL = WEEK
METHODOLOGY = CACHE["categories"]["software-ecommerce-platforms"]["rankings"]["meta"]["methodology_version"]
FETCHED = CACHE["fetched_at"]
FETCHED_DATE = datetime.fromisoformat(FETCHED).astimezone(KST).strftime("%Y-%m-%d %H:%M KST")


def genrank_category_url(key: str) -> str:
    return f"https://www.genrank.com/ko-kr/c/{urllib.parse.quote(key)}"


def genrank_entity_url(slug: str) -> str:
    return f"https://www.genrank.com/ko-kr/e/{urllib.parse.quote(slug)}"


def genrank_question_url(slug: str) -> str:
    return f"https://www.genrank.com/ko-kr/q/{urllib.parse.quote(slug)}"


# ── GenRank 데이터 가공 ─────────────────────────────────────────────
SURFACES = []
for m in CACHE["models"]["models"]:
    SURFACES.append({
        "model_id": m["model_id"],
        "label": SURFACE_LABELS.get(m["model_id"], m["name"]),
        "name": m["name"],
        "provider": m["provider"],
        "weight": m["weight"],
    })


def surface_label(model_id: str) -> str:
    return SURFACE_LABELS.get(model_id, model_id)


def build_category_view(workflow: dict) -> dict:
    key = workflow["key"]
    cat = CACHE["categories"][key]
    rankings = cat["rankings"]
    matrix = cat["matrix"]
    cat_name = rankings["category"]["name_ko"]

    # matrix rows by entity slug
    mx_rows = {row["slug"]: row for row in matrix.get("rows", [])}
    rows = []
    for r in rankings.get("rankings", [])[:10]:
        mx = mx_rows.get(r["slug"])
        mentions = []
        trials = []
        if mx:
            for cell in mx["cells"]:
                mentions.append(cell["mentions"])
                trials.append(cell["trials"])
        else:
            mentions = [0] * len(matrix["surfaces"])
            trials = [0] * len(matrix["surfaces"])
        rows.append({
            "rank": r["rank"], "name": r["name"], "slug": r["slug"], "score": round(r["score"], 1),
            "prev": r.get("previous_rank"),
            "delta": (None if r.get("previous_rank") is None else r["previous_rank"] - r["rank"]),
            "mentions": mentions, "trials": trials,
            "mentioned_surfaces": sum(1 for x in mentions if x > 0),
            "brand_url": f"/brands/{r['slug']}.html",
            "genrank_url": genrank_entity_url(r["slug"]),
        })

    # 질문별 결과
    questions = []
    for qslug, qr in cat.get("question_results", {}).items():
        q = qr["question"]
        by_model = {resp["model_id"]: resp for resp in qr.get("responses", [])}
        per_model = []
        top1_counts: dict[str, int] = {}
        top1_slugs: dict[str, str] = {}
        for s in SURFACES:
            resp = by_model.get(s["model_id"])
            if not resp:
                per_model.append({"model_id": s["model_id"], "label": s["label"], "status": "missing",
                                  "top": [], "excerpt": "", "citations": []})
                continue
            ents = sorted(resp.get("entities", []), key=lambda e: e.get("rank", 999))
            top = [{"name": e["name"], "slug": e.get("slug"), "rank": e.get("rank")} for e in ents[:5]]
            if top:
                n1 = top[0]["name"]
                top1_counts[n1] = top1_counts.get(n1, 0) + 1
                if top[0].get("slug"):
                    top1_slugs[n1] = top[0]["slug"]
            text = resp.get("response_text") or ""
            per_model.append({
                "model_id": s["model_id"], "label": s["label"], "status": resp.get("status"),
                "top": top,
                "excerpt": text[:240],
                "full_text": text,
                "citations": [{"domain": c.get("domain"), "title": c.get("title"), "url": c.get("url")}
                              for c in (resp.get("citations") or [])[:6]],
            })
        counts_sorted = sorted(top1_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        consensus = None
        if counts_sorted:
            top_name, n = counts_sorted[0]
            others = [{"name": k, "n": v} for k, v in counts_sorted[1:]]
            if n >= 2 or len(counts_sorted) == 1:
                sentence = f"6곳 중 {n}곳이 1순위로 ‘{top_name}’을 꼽았습니다."
                if others:
                    sentence += " " + ", ".join(f"{o['name']}({o['n']}곳)" for o in others[:3]) + "도 1순위로 나왔습니다."
            else:
                sentence = "6곳이 서로 다른 이름을 1순위로 꼽아, 합의가 없습니다."
            consensus = {"top": top_name, "n": n, "of": 6, "others": others,
                         "top_slug": top1_slugs.get(top_name), "sentence": sentence}
        questions.append({
            "slug": qslug, "text": q["text"], "week_start": qr.get("week_start"),
            "genrank_url": genrank_question_url(qslug),
            "url": f"/questions/{qslug}.html",
            "per_model": per_model, "consensus": consensus,
        })

    top1 = rows[0] if rows else None
    return {
        "key": key, "name": workflow["name"], "stage": workflow.get("stage"),
        "cat_name": cat_name,
        "week_start": rankings.get("week_start"),
        "methodology_version": rankings.get("meta", {}).get("methodology_version"),
        "genrank_url": genrank_category_url(key),
        "rows": rows, "questions": questions,
        "surfaces": [{"model_id": s["model_id"], "label": s["label"], "name": s["name"], "weight": s["weight"]} for s in SURFACES],
        "top1": top1,
        "workflow": workflow,
        "question_count": len(questions),
        "total_brands": rankings.get("total"),
    }


CATEGORY_VIEWS = {w["key"]: build_category_view(w) for w in WORKFLOWS}

# 질문 slug → category key
QUESTION_TO_CATEGORY = {}
for ck, cv in CATEGORY_VIEWS.items():
    for q in cv["questions"]:
        QUESTION_TO_CATEGORY[q["slug"]] = ck

# 엔티티 개요 가공
ENTITY_VIEWS = {}
for slug, ov in CACHE["entities"].items():
    e = ov["entity"]
    ss = e.get("score_summary") or {}
    cats = sorted(ov.get("categories", []), key=lambda c: (c.get("rank") is None, c.get("rank") or 9999))
    questions = ov.get("questions", [])[:6]
    co = ov.get("co_mentions", [])[:8]
    srcs = ov.get("sources", [])[:6]
    ENTITY_VIEWS[slug] = {
        "slug": slug, "name": e["name"], "type": e.get("type"), "description": e.get("description"),
        "website": e.get("website"),
        "mentions_4w": ss.get("mentions_4w") or 0, "trials_4w": ss.get("trials_4w") or 0,
        "inclusion_rate_4w": ss.get("inclusion_rate_4w"),
        "questions_count": ss.get("questions") or 0,
        "categories": cats, "questions": questions, "co_mentions": co, "sources": srcs,
        "genrank_url": genrank_entity_url(slug),
        "url": f"/brands/{slug}.html",
        "trend": ov.get("trend", []),
    }

# 브랜드가 어느 준비 도구 카테고리에 나오는지 + surface 언급
BRAND_CATEGORY_ROWS: dict[str, list[dict]] = {}
for ck, cv in CATEGORY_VIEWS.items():
    for row in cv["rows"]:
        BRAND_CATEGORY_ROWS.setdefault(row["slug"], []).append({
            "category_key": ck, "category_name": cv["name"], "category_url": f"/tools/{ck}.html",
            "rank": row["rank"], "score": row["score"], "mentions": row["mentions"],
            "trials": row["trials"], "mentioned_surfaces": row["mentioned_surfaces"],
            "genrank_url": cv["genrank_url"],
        })

# 프로그램 ↔ 엔티티 매핑 (엔티티 페이지에서 연결)
ENTITY_PROGRAMS: dict[str, list[dict]] = {}
for p in PROGRAMS:
    if p.get("genrank_entity"):
        ENTITY_PROGRAMS.setdefault(p["genrank_entity"], []).append(p)

# 지원사업 인식 통계 (인사이트 페이지 / 홈)
awareness_rows = []
for slug in AWARENESS_PROGRAM_SLUGS + AWARENESS_ORG_SLUGS:
    ev = ENTITY_VIEWS.get(slug)
    if not ev:
        continue
    awareness_rows.append({
        **ev,
        "is_org": slug in AWARENESS_ORG_SLUGS,
        "kind_label": "지원사업·플랫폼" if slug in AWARENESS_PROGRAM_SLUGS else "운영기관",
        "mention_ratio": (ev["mentions_4w"] / ev["trials_4w"] * 100) if ev["trials_4w"] else None,
    })
awareness_rows.sort(key=lambda r: (-r["mentions_4w"], r["name"]))
PROGRAM_MENTIONS_TOTAL = sum(r["mentions_4w"] for r in awareness_rows if not r["is_org"])
PROGRAM_ENTITIES_COUNT = sum(1 for r in awareness_rows if not r["is_org"])
ORG_MENTIONS_TOTAL = sum(r["mentions_4w"] for r in awareness_rows if r["is_org"])

# 대조: 스마트스토어 (이커머스 플랫폼 카테고리 matrix)
def entity_surface_total(slug: str, cat_key: str) -> tuple[int, int]:
    cv = CATEGORY_VIEWS[cat_key]
    for row in cv["rows"]:
        if row["slug"] == slug:
            return sum(row["mentions"]), sum(row["trials"])
    return 0, 0

SMARTSTORE_MENTIONS, SMARTSTORE_TRIALS = entity_surface_total("스마트스토어", "software-ecommerce-platforms")

# 질문별 합의 요약 (인사이트용)
CONSENSUS_ROWS = []
for ck, cv in CATEGORY_VIEWS.items():
    for q in cv["questions"]:
        c = q["consensus"]
        if not c:
            continue
        overall1 = cv["rows"][0]["name"] if cv["rows"] else None
        CONSENSUS_ROWS.append({
            "category_key": ck, "category_name": cv["name"], "question": q["text"], "question_url": q["url"],
            "genrank_url": q["genrank_url"], "top": c["top"], "n": c["n"], "of": c["of"],
            "overall1": overall1, "same_as_overall": (c["top"] == overall1),
            "top_slug": c.get("top_slug"),
        })

# 질문 slug → dict (질문 페이지용)
QUESTION_PAGES = {}
for ck, cv in CATEGORY_VIEWS.items():
    for q in cv["questions"]:
        QUESTION_PAGES[q["slug"]] = {**q, "category_key": ck, "category_name": cv["name"], "category_url": f"/tools/{ck}.html"}

# ── 필터 데이터 (SSR·JS 공용) ────────────────────────────────────────
def tool_chip_info(cat_key: str) -> dict:
    cv = CATEGORY_VIEWS.get(cat_key)
    if not cv or not cv.get("top1"):
        return {"key": cat_key, "name": WORKFLOW_BY_KEY.get(cat_key, {}).get("name", cat_key), "top1": None}
    return {
        "key": cat_key, "name": cv["name"], "top1": {
            "name": cv["top1"]["name"], "slug": cv["top1"]["slug"], "url": cv["top1"]["brand_url"],
            "mentioned_surfaces": cv["top1"]["mentioned_surfaces"], "rank": 1,
        },
    }

TOOL_CHIPS = {w["key"]: tool_chip_info(w["key"]) for w in WORKFLOWS}

# ── Jinja 환경 ──────────────────────────────────────────────────────
env = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html", "xml"]))
env.globals.update(
    u=lambda path: (SITE_BASE + path) if path.startswith("/") else (SITE_BASE + "/" + path),
    site_url=SITE_URL,
    week=WEEK, fetched_date=FETCHED_DATE, methodology=METHODOLOGY, today=TODAY,
    won_exact=won_exact, won_man=won_man, eok=eok,
    categories=CONDITION_FIELDS, SURFACES=SURFACES,
    tool_keys=set(CATEGORY_VIEWS.keys()), entity_slugs=set(ENTITY_VIEWS.keys()),
)
env.filters.update(won_exact=won_exact, won_man=won_man, eok=eok)


def page_url(path: str) -> str:
    if path in ("/", ""):
        return SITE_URL + (SITE_BASE + "/") if SITE_BASE else SITE_URL + "/"
    return SITE_URL + SITE_BASE + path


def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)


def write(path: str, text: str):
    """dist 에 UTF-8 파일 쓰기. path 는 '/' 로 시작."""
    target = DIST / path.lstrip("/")
    ensure_dir(target.parent)
    target.write_text(text, encoding="utf-8")


def clear_dist():
    if DIST.exists():
        shutil.rmtree(DIST)
    ensure_dir(DIST)


# ── 필터 결과 그룹핑 ─────────────────────────────────────────────────
GROUP_LABEL = {"fail": "탈락", "caution": "조건부", "pass": "도전 가능"}
GROUP_ORDER = ["fail", "caution", "pass"]


def group_results(results: list[dict]) -> dict:
    out = {"fail": [], "caution": [], "pass": []}
    for r in results:
        out[r["group"]].append(r)
    # 정렬: 가족 순 → 이름
    for k in out:
        out[k].sort(key=lambda r: (BY_SLUG[r["slug"]]["family_order"], BY_SLUG[r["slug"]]["name"]))
    return out


def field_option_label(field: str, value) -> str:
    for f in CONDITION_FIELDS:
        if f["key"] == field:
            for o in f["options"]:
                if str(o["value"]) == str(value):
                    return f"{f['label']} ‘{o['label']}’"
    return ""


def resolve_item(it: dict) -> dict:
    out = dict(it)
    if it.get("kind") == "cash":
        amt = int(it.get("fix_amount") or 0)
        opts = [o["value"] for o in CONDITION_FIELDS[6]["options"]]
        v = next((x for x in opts if x >= amt), opts[-1])
        out["fix_value"] = v
        out["fix_label"] = field_option_label("cash", v)
        out["label"] = "자부담 가능 현금"
    elif it.get("kind") == "status":
        out["label"] = "접수 상태"
    elif it.get("fix_values"):
        v = it["fix_values"][0]
        out["fix_value"] = v
        out["fix_label"] = field_option_label(it["field"], v)
    return out


def program_row_context(p: dict, r: dict) -> dict:
    tools = []
    for t in p.get("prep_tools", [])[:3]:
        info = TOOL_CHIPS.get(t["key"])
        if info and info.get("top1"):
            tools.append({"key": t["key"], "name": info["name"], "why": t.get("why"),
                          "top1": info["top1"]})
    short_note = ("탈락 사유 없음 · 지금 접수 중 — " + (p["status"].get("deadline_text") or "") + " 마감"
                  if p["status"]["state"] == "open" else "탈락 사유 없음 · 공고 전 — 2026년 공고 기준")
    return {"p": p, "r": r, "tools": tools, "group_label": GROUP_LABEL[r["group"]],
            "fails": [resolve_item(x) for x in r["fails"]],
            "warns": [resolve_item(x) for x in r["warns"]],
            "short_note": short_note}


# 판판대로 조합 계산(2026년 선정평가 순서 기준)
FANFAN_ORDER = [
    ("fanfandaero-onlineshoppingmall-2026", 1800000, "온라인쇼핑몰(9/21)"),
    ("fanfandaero-logistics-2026", 1980000, "물류"),
    ("fanfandaero-livecommerce-2026", 3501000, "라이브커머스"),
    ("fanfandaero-online-ad-2026", 2475000, "온라인홍보(10/7)"),
    ("fanfandaero-content-2026", 2349000, "콘텐츠 제작"),
    ("fanfandaero-product-2026", 2385000, "상품 개선"),
    ("fanfandaero-detailpage-2026", 1602000, "상세페이지"),
]


def fanfandaero_combo(results: list[dict]) -> dict:
    by = {r["slug"]: r for r in results}
    eligible = [slug for slug, gov, _ in FANFAN_ORDER
                if by[slug]["group"] in ("pass", "caution")]
    cum = 0
    rows = []
    for slug, gov, order_label in FANFAN_ORDER:
        p = BY_SLUG[slug]
        r = by[slug]
        status = r["group"]
        will_take = False
        exceed = False
        if status in ("pass", "caution"):
            if cum + gov <= 6_000_000:
                will_take = True
                cum += gov
            else:
                exceed = True
        rows.append({
            "slug": slug, "name": p["name"].replace("판판대로 · ", ""), "gov": gov,
            "order": order_label, "group": status,
            "mine": status in ("pass", "caution"),
            "take": will_take, "exceed": exceed, "cum_after": cum,
            "cash": r["cost"]["cash_now"],
        })
    return {"rows": rows, "used": cum, "limit": 6_000_000, "remaining": 6_000_000 - cum}


# ── OG 이미지 ────────────────────────────────────────────────────────
# OG 이미지용 한글 폰트: 환경변수 → 로컬 개발 환경 → 저장소에 동봉한 서브셋(Noto Sans CJK KR, OFL) 순서로 찾는다.
OG_FONT_CANDIDATES = [
    os.environ.get("OG_FONT", ""),
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    str(STATIC / "fonts" / "NotoSansKR-OG-Regular.ttf"),
]


def find_og_font():
    for p in OG_FONT_CANDIDATES:
        if p and Path(p).is_file():
            return p
    return None


def make_og_images():
    from PIL import Image, ImageDraw, ImageFont

    font_bold = find_og_font()
    if not font_bold:
        return False  # 폰트가 없으면 호출부가 기존 OG 이미지를 유지한다
    outdir = DIST / "assets" / "og"
    ensure_dir(outdir)

    def font(size):
        return ImageFont.truetype(font_bold, size)

    def make(name, kicker, title, sub):
        W, H = 1200, 630
        img = Image.new("RGB", (W, H), "#f4f0e6")
        d = ImageDraw.Draw(img)
        # top rule
        d.rectangle([0, 0, W, 18], fill="#1a1815")
        d.rectangle([0, 18, W, 24], fill="#c8442c")
        # kicker
        d.text((64, 70), kicker, font=font(30), fill="#c8442c")
        # title (wrap by 2 lines if long)
        y = 140
        line, lines = "", []
        for ch in title:
            if d.textlength(line + ch, font=font(76)) > W - 128:
                lines.append(line)
                line = ch
            else:
                line += ch
        if line:
            lines.append(line)
        for ln in lines[:3]:
            d.text((64, y), ln, font=font(76), fill="#1a1815")
            y += 98
        # sub
        ys = max(y + 26, 470)
        for ln in [sub[i:i + 46] for i in range(0, min(len(sub), 138), 46)]:
            d.text((64, ys), ln, font=font(32), fill="#4a453d")
            ys += 44
        # stamp
        bx, by = W - 250, H - 150
        d.rectangle([bx, by, bx + 170, by + 86], outline="#c8442c", width=6)
        d.text((bx + 24, by + 14), "출처: GenRank.com", font=font(22), fill="#c8442c")
        # footer
        d.text((64, H - 60), "탈락 필터 · 2027 지원사업 자가점검", font=font(24), fill="#7a7366")
        img.save(outdir / name)

    make("home.png", "2027 지원사업 · 신청 전 자가점검",
         "신청서 쓰기 전에, 탈락부터 겁니다.", "조건 7개로 18개 사업을 거르고 실제 나갈 현금과 AI 6곳 추천 도구를 봅니다.")
    make("programs.png", "지원사업 18개 · 자격과 실부담",
         "지원사업 탈락 필터", "공고문 기준 자격·실부담·준비 도구를 한 장에.")
    make("tools.png", "준비 도구 · GenRank.com AI 6곳 측정",
         "AI 6곳이 추천한 창업 도구", "이커머스·세금·광고·AI 글쓰기… 11개 카테고리.")
    make("insights.png", "GenRank.com 데이터 분석",
         "AI 6곳은 지원사업을 얼마나 말할까", "4주간 지원사업 10개 엔티티 언급 5건 vs 스마트스토어 83건.")
    make("about.png", "방법과 출처",
         "탈락 필터는 이렇게 계산합니다", "공고문 데이터 + GenRank.com API v2 + 자체 합의도 계산.")
    return outdir


# ── 빌드: 페이지들 ───────────────────────────────────────────────────
def build_index():
    demo_results = evaluate_all(PROGRAMS, DEMO_CONDITION)
    groups = group_results(demo_results)
    rows_ctx = {g: [program_row_context(BY_SLUG[r["slug"]], r) for r in groups[g]] for g in GROUP_ORDER}
    combo = fanfandaero_combo(demo_results)
    counts = {g: len(groups[g]) for g in GROUP_ORDER}

    tpl = env.get_template("index.html")
    html = tpl.render(
        title="탈락 필터 — 2027 지원사업, 신청서 쓰기 전에 탈락부터",
        description=("나이·지역·업종·창업연차·통신판매업·연매출·자부담 가능액 7가지 조건으로 2027 주요 지원사업 18개를 "
                     "탈락 사유부터 걸러 주고 실제 나갈 현금과 GenRank.com AI 6곳이 추천한 준비 도구를 보여 줍니다."),
        canonical=page_url("/"),
        og_image=page_url("/assets/og/home.png"),
        nav="home",
        counts=counts, rows_ctx=rows_ctx, demo_label=DEMO_LABEL, demo=DEMO_CONDITION,
        combo=combo, awareness_rows=awareness_rows, program_mentions_total=PROGRAM_MENTIONS_TOTAL,
        program_entities_count=PROGRAM_ENTITIES_COUNT,
        smartstore_mentions=SMARTSTORE_MENTIONS, smartstore_trials=SMARTSTORE_TRIALS,
        consensus_rows=CONSENSUS_ROWS,
        js_data_path="/assets/data.js", js_app_path="/assets/app.js",
        body_class="page-home",
    )
    write("/index.html", html)


def build_programs_index():
    fams = {}
    for p in PROGRAMS:
        fams.setdefault(p["family"], []).append(p)
    order = sorted(fams, key=lambda f: fams[f][0]["family_order"])
    tpl = env.get_template("programs.html")
    html = tpl.render(
        title="지원사업 18개 — 자격·실부담·탈락 사유 한눈에 | 탈락 필터",
        description="모두의 창업, 초기·창업도약패키지, 판판대로 8개 메뉴, 소상공인24 바우처·도약지원, 인천문화재단 예술창작지원의 자격과 실제 자부담 현금을 정리했습니다.",
        canonical=page_url("/programs/"),
        og_image=page_url("/assets/og/programs.png"),
        nav="programs", fams=fams, family_order=order,
        awareness_rows=awareness_rows,
        program_mentions_total=PROGRAM_MENTIONS_TOTAL, program_entities_count=PROGRAM_ENTITIES_COUNT,
        smartstore_mentions=SMARTSTORE_MENTIONS, smartstore_trials=SMARTSTORE_TRIALS,
        body_class="page-programs",
    )
    write("/programs/index.html", html)


def cost_detail_tables(p: dict) -> list[dict]:
    """프로그램 상세 페이지의 자부담 계산 예 표."""
    c = p["cost"]
    out = []
    if c["kind"] == "fixed" and c.get("gov"):
        gov = c["gov"]
        total = round(gov / 0.9)
        rows = [
            {"label": "사업비 (공급가액)", "value": won_exact(total)},
            {"label": "정부지원금 (90%)", "value": won_exact(gov)},
            {"label": "자부담 (10%)", "value": won_exact(c.get("self_share", 0))},
            {"label": "부가가치세 (10%)", "value": won_exact(c.get("vat", 0))},
        ]
        if c.get("ecommerce_extra"):
            rows.append({"label": "통신판매업 신고 등록면허세 (미신고 시)", "value": won_exact(c["ecommerce_extra"]) + " / 년"})
        rows.append({"label": "실부담 현금 합계", "value": won_exact(c.get("self_now", 0)) + (" (+ 통신판매업 40,500원)" if c.get("ecommerce_extra") else ""), "strong": True})
        out.append({"title": "실부담 현금 계산", "rows": rows})
    elif c["kind"] == "package":
        for rk, rlabel in (("metro", "수도권(서울·경기·인천) — 자부담 30%"), ("nonmetro", "비수도권 — 자부담 최대 25%")):
            rate, cash_rate = c["burden"][rk]
            rows = []
            for glabel, gov in (("평균 지원", c["gov_typical"]), ("최대 지원", c["gov_max"])):
                total = round(gov / (1 - rate))
                cash = round(total * cash_rate)
                inkind = round(total * rate) - cash
                rows.append({"label": f"{glabel} {won_man(gov)} 기준 — 총사업비 {won_man(total)}",
                             "value": f"현금 {won_man(cash)} + 현물 {won_man(inkind)}", "strong": True})
            if c.get("pre_no_burden"):
                rows.append({"label": "예비창업자", "value": "자부담 없음 (2026년 기준)"})
            out.append({"title": rlabel, "rows": rows})
    elif c["kind"] == "match20":
        out.append({"title": "자부담 계산", "rows": [
            {"label": "총사업비", "value": won_exact(c.get("gov", 0) + c.get("self_total", 0))},
            {"label": "국비 (80%)", "value": won_exact(c.get("gov", 0))},
            {"label": "자부담 (20%)", "value": won_exact(c.get("self_total", 0)) + " — 현금 또는 현물(대표 인건비·임차료 등)", "strong": True},
        ]})
    return out


def build_program_pages():
    tpl = env.get_template("program.html")
    for p in PROGRAMS:
        ev = ENTITY_VIEWS.get(p.get("genrank_entity") or "")
        # 자부담 예시: 기본 조건(인천, 수도권 vs 비수도권) 두 줄
        ex_metro = compute_cost(p, {**DEMO_CONDITION})
        ex_non = compute_cost(p, {**DEMO_CONDITION, "region": "nonmetro"})
        detail_tables = cost_detail_tables(p)
        prep = []
        for t in p.get("prep_tools", []):
            info = TOOL_CHIPS.get(t["key"])
            if info:
                prep.append({"key": t["key"], "name": info["name"], "why": t.get("why"), "top1": info.get("top1")})
        fail_rules = [c for c in p["checks"] if c.get("level", "fail") == "fail"]
        warn_rules = [c for c in p["checks"] if c.get("level") == "warn"]
        related_q = []
        for ck, cv in CATEGORY_VIEWS.items():
            for t in p.get("prep_tools", []):
                if t["key"] == ck and cv.get("questions"):
                    related_q.append({"category": cv["name"], "question": cv["questions"][0], "category_key": ck})
                    break
        html = tpl.render(
            title=f"{p['name']} {p['year']} 자격·실부담 현금·탈락 사유 | 탈락 필터",
            description=f"{p['name']}: {p['summary']} 실부담 현금 {ex_metro['main']}.",
            canonical=page_url(f"/programs/{p['slug']}.html"),
            og_image=page_url("/assets/og/programs.png"),
            nav="programs", p=p, ev=ev, ex_metro=ex_metro, ex_non=ex_non,
            detail_tables=detail_tables,
            prep=prep, fail_rules=fail_rules, warn_rules=warn_rules, related_q=related_q,
            awareness_rows=awareness_rows,
            body_class="page-program",
        )
        write(f"/programs/{p['slug']}.html", html)


def build_tools_index():
    tpl = env.get_template("tools.html")
    cards = []
    for w in WORKFLOWS:
        cv = CATEGORY_VIEWS[w["key"]]
        key_q = None
        for q in cv["questions"]:
            if q["slug"] == w.get("key_question"):
                key_q = q
                break
        if key_q is None and cv["questions"]:
            key_q = cv["questions"][0]
        cards.append({"cv": cv, "w": w, "key_q": key_q})
    html = tpl.render(
        title="준비 도구 11개 — GenRank.com AI 6곳 추천 | 탈락 필터",
        description="지원사업에 붙어서 필요한 이커머스 플랫폼, 웹사이트 빌더, 광고, AI 글쓰기·이미지·영상, 세금·급여 도구를 GenRank.com AI 6곳 측정값(2026-12-20 주차)으로 비교합니다.",
        canonical=page_url("/tools/"),
        og_image=page_url("/assets/og/tools.png"),
        nav="tools", cards=cards, body_class="page-tools",
    )
    write("/tools/index.html", html)


def build_tool_pages():
    tpl = env.get_template("tool.html")
    for w in WORKFLOWS:
        cv = CATEGORY_VIEWS[w["key"]]
        linked = []
        for slug in w.get("programs", []):
            if slug in BY_SLUG:
                linked.append(BY_SLUG[slug])
        # 카테고리와 연결된 지원사업 중 prep_tools 로도 연결된 것 표시
        html = tpl.render(
            title=f"{cv['name']} — AI 6곳 추천·언급 비교 ({WEEK} 주차) | 탈락 필터",
            description=(f"{cv['name']} GenRank.com 순위 1위 {cv['top1']['name'] if cv['top1'] else '—'}. "
                         f"AI 6곳이 실제 질문에 어떻게 답했는지, 6곳 중 몇 곳이 언급했는지 {WEEK} 주차 기준으로 정리했습니다."),
            canonical=page_url(f"/tools/{w['key']}.html"),
            og_image=page_url("/assets/og/tools.png"),
            nav="tools", cv=cv, w=w, linked=linked,
            body_class="page-tool",
        )
        write(f"/tools/{w['key']}.html", html)


def build_question_pages():
    tpl = env.get_template("question.html")
    for slug, q in QUESTION_PAGES.items():
        cv = CATEGORY_VIEWS[q["category_key"]]
        html = tpl.render(
            title=f"{q['text']} — AI 6곳 답변·합의 ({q.get('week_start') or WEEK}) | 탈락 필터",
            description=f"GenRank.com 질문 ‘{q['text']}’에 AI 6곳이 실제로 답한 내용. 1순위 합의: {q['consensus']['sentence'] if q['consensus'] else '—'}",
            canonical=page_url(f"/questions/{slug}.html"),
            og_image=page_url("/assets/og/tools.png"),
            nav="tools", q=q, cv=cv, body_class="page-question",
        )
        write(f"/questions/{slug}.html", html)


def build_brand_pages():
    tpl = env.get_template("brand.html")
    for slug, ev in ENTITY_VIEWS.items():
        rows = BRAND_CATEGORY_ROWS.get(slug, [])
        progs = ENTITY_PROGRAMS.get(slug, [])
        html = tpl.render(
            title=f"{ev['name']} — AI 6곳 언급·순위 ({WEEK} 주차) | 탈락 필터",
            description=f"{ev['name']}: 4주간 AI 6곳 답변 {ev['trials_4w']}건 중 {ev['mentions_4w']}건 언급. GenRank.com 카테고리 순위와 답변 근거.",
            canonical=page_url(f"/brands/{slug}.html"),
            og_image=page_url("/assets/og/tools.png"),
            nav="tools", ev=ev, rows=rows, progs=progs,
            body_class="page-brand",
        )
        write(f"/brands/{slug}.html", html)


def build_insights():
    tpl = env.get_template("insights.html")
    c_total = len(CONSENSUS_ROWS)
    c_diff = sum(1 for r in CONSENSUS_ROWS if not r["same_as_overall"])
    html = tpl.render(
        title="AI 6곳은 지원사업을 얼마나 말할까 — 4주 언급 5건 vs 스마트스토어 83건 | 탈락 필터",
        description="GenRank.com API로 4주간 AI 6곳 답변에서 정부 지원사업·플랫폼 엔티티가 얼마나 언급됐는지, 어떤 질문에서 종합 1위와 다른 1순위가 나왔는지 정리했습니다.",
        canonical=page_url("/insights/ai-support-awareness.html"),
        og_image=page_url("/assets/og/insights.png"),
        nav="insights", awareness_rows=awareness_rows, program_mentions_total=PROGRAM_MENTIONS_TOTAL,
        program_entities_count=PROGRAM_ENTITIES_COUNT, org_mentions_total=ORG_MENTIONS_TOTAL,
        smartstore_mentions=SMARTSTORE_MENTIONS, smartstore_trials=SMARTSTORE_TRIALS,
        consensus_rows=CONSENSUS_ROWS, consensus_total=c_total, consensus_diff=c_diff, body_class="page-insights",
    )
    write("/insights/ai-support-awareness.html", html)


def build_about():
    tpl = env.get_template("about.html")
    html = tpl.render(
        title="방법과 출처 — 탈락 필터는 이렇게 계산합니다 | 탈락 필터",
        description="탈락 필터의 지원사업 데이터 출처, 자부담 계산법, GenRank.com API v2 사용 경로, 측정 주차와 한계를 밝힙니다.",
        canonical=page_url("/about.html"), og_image=page_url("/assets/og/about.png"),
        nav="about", awareness_rows=awareness_rows, body_class="page-about",
    )
    write("/about.html", html)
    # 404
    html404 = env.get_template("404.html").render(
        title="페이지를 찾을 수 없습니다 | 탈락 필터", description="주소를 확인하세요.",
        canonical=page_url("/404.html"), og_image=page_url("/assets/og/home.png"), nav="", body_class="page-404")
    write("/404.html", html404)


def build_data_js():
    """브라우저 필터용 JSON (window.DROPOUT_DATA). API 키/비공개 값 없음."""
    programs_js = []
    for p in PROGRAMS:
        programs_js.append({
            "slug": p["slug"], "name": p["name"], "year": p["year"], "org": p["org"],
            "family": p["family"], "family_order": p["family_order"],
            "status": p["status"], "support_text": p["support_text"],
            "cost": p["cost"], "checks": p["checks"], "cautions": p["cautions"],
            "prep_tools": p["prep_tools"],
            "url": f"/programs/{p['slug']}.html",
            "summary": p["summary"],
        })
    data = {
        "demo": DEMO_CONDITION, "demoLabel": DEMO_LABEL,
        "fields": CONDITION_FIELDS,
        "programs": programs_js,
        "toolChips": TOOL_CHIPS,
        "fanfanOrder": [{"slug": s, "gov": g, "order": o} for s, g, o in FANFAN_ORDER],
        "generatedAt": FETCHED, "week": WEEK, "base": SITE_BASE,
    }
    write("/assets/data.js", "window.DROPOUT_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n")


def build_static():
    # CSS / JS
    write("/assets/style.css", (STATIC / "style.css").read_text(encoding="utf-8"))
    write("/assets/app.js", (STATIC / "app.js").read_text(encoding="utf-8"))
    write("/assets/favicon.svg", (STATIC / "favicon.svg").read_text(encoding="utf-8"))

    # robots + sitemap
    robots = "User-agent: *\nAllow: /\n\nSitemap: " + page_url("/sitemap.xml") + "\n"
    write("/robots.txt", robots)
    urls = ["/", "/programs/", "/tools/", "/insights/ai-support-awareness.html", "/about.html"]
    for p in PROGRAMS:
        urls.append(f"/programs/{p['slug']}.html")
    for w in WORKFLOWS:
        urls.append(f"/tools/{w['key']}.html")
    for slug in QUESTION_PAGES:
        urls.append(f"/questions/{slug}.html")
    for slug in ENTITY_VIEWS:
        urls.append(f"/brands/{slug}.html")
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        parts.append(f"  <url><loc>{page_url(u)}</loc><lastmod>{TODAY}</lastmod></url>")
    parts.append("</urlset>")
    write("/sitemap.xml", "\n".join(parts))
    # .nojekyll (GitHub Pages: _ 로 시작하는 경로 무시 방지)
    write("/.nojekyll", "")


def main():
    # 폰트가 없는 환경(GitHub Actions 등)에서도 OG 이미지가 사라지지 않도록 기존 산출물을 잠시 보관
    og_dir = DIST / "assets" / "og"
    og_backup = {p.name: p.read_bytes() for p in og_dir.glob("*.png")} if og_dir.is_dir() else {}
    clear_dist()
    build_static()
    if not make_og_images():
        ensure_dir(og_dir)
        for name, data in og_backup.items():
            (og_dir / name).write_bytes(data)
        print(f"OG 이미지: 한글 폰트가 없어 기존 이미지 {len(og_backup)}개를 유지했습니다.")
    build_index()
    build_programs_index()
    build_program_pages()
    build_tools_index()
    build_tool_pages()
    build_question_pages()
    build_brand_pages()
    build_insights()
    build_about()
    build_data_js()
    n = sum(1 for _ in DIST.rglob("*.html"))
    print(f"빌드 완료: {DIST} · HTML {n}개 · week {WEEK} · SITE_URL {SITE_URL} · SITE_BASE '{SITE_BASE}'")
    # 요약 출력(검증용)
    demo = evaluate_all(PROGRAMS, DEMO_CONDITION)
    g = group_results(demo)
    print("예시 조건 결과:", {GROUP_LABEL[k]: len(v) for k, v in g.items()})
    for k in GROUP_ORDER:
        print(" ", GROUP_LABEL[k], [BY_SLUG[r["slug"]]["name"] for r in g[k]])


if __name__ == "__main__":
    main()
