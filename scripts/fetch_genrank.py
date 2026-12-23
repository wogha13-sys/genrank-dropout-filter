#!/usr/bin/env python3
"""GenRank.com API v2 수집 스크립트.

- 키는 환경변수 GENRANK_API_KEY 로만 읽는다. 파일/저장소에 키를 쓰지 않는다.
  실행: GENRANK_API_KEY="$GENRANK_API_KEY" python3 scripts/fetch_genrank.py --stage base
- 수집한 응답은 data/genrank_cache.json 에 그대로 저장한다(공개 데이터, 측정 주·생성 시각 포함).
- 주간 인덱스는 일요일 00:00 KST에 시작한다. --refresh 는 최신 완료 주가 캐시보다 새로울 때만 다시 받는다.

단계:
  --stage base       /models /runs /categories + 카테고리 11곳(rankings, matrix, questions, 질문 결과)
  --stage entities   캐시에 없는 브랜드/지원사업 개요를 최대 --limit 개 받아서 캐시에 합침
  (인자 없이 실행하면 base 후 남은 entities를 --limit 단위로 이어 받는다)

사용 경로(모두 GET, language=ko):
  /models, /runs, /categories
  /categories/{key}/rankings, /categories/{key}/matrix, /categories/{key}/questions
  /questions/{slug}/results
  /entities/{slug}/overview
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "data" / "genrank_cache.json"
LOG_PATH = ROOT / "data" / "fetch_log.json"

# 「탈락 필터」의 준비 도구로 엮은 카테고리와, 그 카테고리에서 화면에 보여 줄 질문.
CATEGORIES = {
    "software-ecommerce-platforms": {
        "questions": [
            "e-commerce-platforms-easiest-beginners-launching-first-store-ko",
            "ecommerce-platforms-best-general-3",
            "e-commerce-platforms-budget-friendly-run-store-ko",
        ],
    },
    "software-ecommerce-sitebuilders": {
        "questions": [
            "website-builders-small-businesses-ko",
            "website-builders-offer-value-money-ko",
        ],
    },
    "software-ecommerce-multichannel": {
        "questions": [
            "ecommerce-multichannel-best-general-2",
            "ecommerce-multichannel-transactional-general",
        ],
    },
    "software-marketing-ads": {
        "questions": [
            "ad-platforms-deliver-results-small-budget-ko",
            "marketing-ads-best-general",
        ],
    },
    "software-ai-writing": {
        "questions": [
            "ai-writing-assistants-ko",
            "ai-tools-marketing-copy-ko",
        ],
    },
    "software-ai-image": {
        "questions": [
            "ai-image-tools-beginners-ko",
            "ai-image-best-general-2",
        ],
    },
    "software-ai-video": {
        "questions": [
            "ai-tools-short-form-video-content-ko",
            "ai-video-creation-tools-ko",
        ],
    },
    "software-finance-tax": {
        "questions": [
            "finance-tax-best-general-2",
            "tax-software-freelancers-self-employed-ko",
        ],
    },
    "services-professional-accounting": {
        "questions": [
            "professional-accounting-best-startup-tax",
            "professional-accounting-transactional-bookkeeping",
        ],
    },
    "software-hr-payroll": {
        "questions": [
            "payroll-software-small-businesses-ko",
            "hr-payroll-best-general",
        ],
    },
    "services-freelance": {
        "questions": [
            "freelance-best-general-2",
            "freelance-best-general-4",
        ],
    },
}

# 지원사업·지원 플랫폼이 GenRank 색인에 어떤 엔티티로 있는지(검색으로 확인한 slug).
PROGRAM_ENTITIES = [
    "모두의창업",
    "판판대로",
    "판판대로-온라인-홍보-지원사업",
    "소상공인24",
    "희망리턴패키지",
    "소상공인-경영안정-바우처",
    "경영안정바우처",
    "온라인-판로지원사업",
    "소상공인-정책자금-소진공",
    "k-startup",
    "창업진흥원",
    "소상공인시장진흥공단-소진공",
]

ENTITY_TOP_N = 8   # 카테고리마다 상위 몇 개 브랜드의 개요를 받을지
SLEEP = 2.1        # 초당 약 0.48건 → 분당 28건 이하(한도 30/분)


class GenRank:
    def __init__(self, key: str):
        self.key = key
        self.calls: list[dict] = []
        self.count = 0

    def get(self, path: str, params: dict | None = None, *, allow_404: bool = False):
        qs = urllib.parse.urlencode(params or {}, safe=",")
        url = BASE + path + (("?" + qs) if qs else "")
        for attempt in range(4):
            req = urllib.request.Request(url, headers={
                "Authorization": "Bearer " + self.key,
                "Accept": "application/json",
                "User-Agent": "dropout-filter/1.0 (GenRank hackathon entry)",
            })
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    body = r.read().decode("utf-8")
                    data = json.loads(body)
                    self.calls.append({"path": path, "status": r.status})
                    self.count += 1
                    time.sleep(SLEEP)
                    return data
            except urllib.error.HTTPError as e:
                status = e.code
                body = e.read().decode("utf-8", "replace")
                if status == 304:
                    self.calls.append({"path": path, "status": 304})
                    return None
                if status == 404 and allow_404:
                    self.calls.append({"path": path, "status": 404})
                    time.sleep(SLEEP)
                    return None
                if status == 429:
                    try:
                        wait = int(json.loads(body).get("retry_after_seconds", 5))
                    except Exception:
                        wait = 5
                    print(f"  429 {path}: {wait}s 대기", file=sys.stderr)
                    time.sleep(min(wait + 1, 65))
                    continue
                if status in (500, 503) and attempt < 3:
                    print(f"  {status} {path}: 재시도", file=sys.stderr)
                    time.sleep(4)
                    continue
                print(f"  ERROR {status} {path}: {body[:200]}", file=sys.stderr)
                self.calls.append({"path": path, "status": status})
                raise
            except Exception as e:  # network
                if attempt < 3:
                    print(f"  network error {path}: {e}", file=sys.stderr)
                    time.sleep(4)
                    continue
                raise
        raise RuntimeError("unreachable")


def latest_completed_week(runs: list[dict]) -> str | None:
    for r in runs:
        if r.get("language") == "ko" and r.get("scope") == "national" and r.get("status") == "completed":
            return r.get("week_start")
    return None


def save(cache: dict, gr: GenRank | None = None) -> None:
    if gr is not None:
        prev = cache.get("api_calls", {}).get("paths", [])
        cache["api_calls"] = {"count": len(prev) + len(gr.calls), "paths": prev + gr.calls}
        log = cache["api_calls"]["paths"]
    else:
        log = cache.get("api_calls", {}).get("paths", [])
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    LOG_PATH.write_text(json.dumps({
        "fetched_at": cache.get("fetched_at"), "week_start": cache.get("week_start"),
        "api_calls": log,
    }, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["base", "entities", "all"], default="all")
    ap.add_argument("--refresh", action="store_true", help="새 완료 주가 있을 때만 base를 다시 받기")
    ap.add_argument("--force", action="store_true", help="주와 무관하게 base를 다시 받기")
    ap.add_argument("--limit", type=int, default=45, help="이번 실행에서 받을 entity 개요 최대 수")
    args = ap.parse_args()

    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not key:
        print("GENRANK_API_KEY 환경변수가 없습니다.", file=sys.stderr)
        return 2

    gr = GenRank(key)

    if args.stage in ("base", "all"):
        runs = gr.get("/runs", {"language": "ko", "weeks": 6})
        week = latest_completed_week(runs.get("runs", []))
        old = None
        if CACHE_PATH.exists():
            try:
                old = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            except Exception:
                old = None
        if args.refresh and old and old.get("week_start") == week and not args.force:
            print(f"캐시가 최신 주({week})입니다. base를 다시 받지 않습니다.")
        else:
            models = gr.get("/models", {"language": "ko"})
            cats_all = gr.get("/categories", {"language": "ko", "limit": 1000})
            cache: dict = {
                "source": "GenRank.com API v2 (https://www.genrank.com/api/v2)",
                "language": "ko",
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "week_start": week,
                "runs": runs.get("runs", []),
                "models": models,
                "categories_index": [
                    {k: c.get(k) for k in ("key", "name_ko", "name_en", "level", "parent_key", "brands", "questions")}
                    for c in cats_all.get("categories", [])
                ],
                "categories": {},
                "entities": {},
            }
            for ckey, cfg in CATEGORIES.items():
                print(f"[category] {ckey}")
                rankings = gr.get(f"/categories/{ckey}/rankings", {"language": "ko", "limit": 20})
                matrix = gr.get(f"/categories/{ckey}/matrix", {"language": "ko", "limit": 10})
                questions = gr.get(f"/categories/{ckey}/questions", {"language": "ko", "limit": 50})
                qresults = {}
                for slug in cfg["questions"]:
                    print(f"  [question] {slug}")
                    res = gr.get(f"/questions/{urllib.parse.quote(slug)}/results", {"language": "ko"}, allow_404=True)
                    if res is not None:
                        qresults[slug] = res
                cache["categories"][ckey] = {
                    "rankings": rankings, "matrix": matrix,
                    "questions": questions, "question_results": qresults,
                }
            cache["api_calls"] = {"count": len(gr.calls), "paths": gr.calls}
            save(cache)
            print(f"base 저장 완료: week {week}, 호출 {gr.count}건")
            gr.calls = []  # 이후 entities 호출은 새로 기록

    if args.stage in ("entities", "all"):
        cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        wanted: list[str] = []
        for ckey in CATEGORIES:
            cat = cache["categories"].get(ckey, {})
            for r in (cat.get("rankings") or {}).get("rankings", [])[:10]:
                slug = r.get("slug")
                if slug and slug not in wanted:
                    wanted.append(slug)
            # 질문 결과(답변 6곳)에 나온 상위 엔티티마다 브랜드 페이지를 만든다
            for qr in (cat.get("question_results") or {}).values():
                for resp in qr.get("responses", []):
                    for e in (resp.get("entities") or [])[:5]:
                        slug = e.get("slug")
                        if slug and slug not in wanted:
                            wanted.append(slug)
        for slug in PROGRAM_ENTITIES:
            if slug not in wanted:
                wanted.append(slug)
        todo = [s for s in wanted if s not in cache.get("entities", {})]
        todo = todo[: args.limit]
        print(f"[entities] 대상 {len(wanted)}개 중 남은 {len(todo)}개 받기 (이번 최대 {args.limit})")
        for i, slug in enumerate(todo, 1):
            data = gr.get(f"/entities/{urllib.parse.quote(slug)}/overview", {"language": "ko"}, allow_404=True)
            if data is not None:
                cache["entities"][slug] = data
            if i % 10 == 0:
                print(f"  {i}/{len(todo)}")
        gr.count = len(gr.calls)
        save(cache, gr)
        remaining = len(wanted) - len(cache.get("entities", {}))
        print(f"entities 저장: 캐시 {len(cache.get('entities', {}))}개 / 대상 {len(wanted)}개, 남음 {max(remaining,0)}개, 호출 {gr.count}건")

    return 0


if __name__ == "__main__":
    sys.exit(main())
