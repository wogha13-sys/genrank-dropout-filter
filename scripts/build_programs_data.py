#!/usr/bin/env python3
"""「지원사업 탈락 필터」 지원사업 데이터셋을 만든다 → data/programs.json

각 사업의 자격·실부담·근거를 공개 공고문/요약 기사에서 2026-12-23 기준으로 정리했다.
숫자·기간은 바뀔 수 있으므로 모든 화면에 '공고 원문 최종 확인' 안내를 붙인다.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "programs.json"

# ── 공통 체크 빌더 ────────────────────────────────────────────────
def chk(field, kind, label, fail, *, values=None, value=None, level="fail",
        fix_values=None, extra=None):
    d = {"field": field, "kind": kind, "label": label, "fail": fail, "level": level}
    if values is not None:
        d["values"] = values
    if value is not None:
        d["value"] = value
    if fix_values:
        d["fix_values"] = fix_values
    if extra:
        d.update(extra)
    return d


def excluded_industry():
    return chk("industry", "not_in", "유흥·사행 등 제외 업종 아님",
               "유흥·사행 등 제외 업종은 신청 불가",
               values=["excluded"], fix_values=[])


def business_required():
    return chk("years", "not_in", "사업자등록 있음",
               "예비창업자는 대상이 아님 — 사업자등록 필요",
               values=["pre"], fix_values=["1-3"])


def smallbiz_revenue():
    return chk("revenue", "smallbiz", "소상공인 매출 기준 이내",
               "업종별 소상공인 매출 기준 초과 — 소상공인에 해당하지 않음",
               fix_values=["lt104m"])


# ── 판판대로 8개 메뉴 공통 ─────────────────────────────────────────
FANFAN_CAUTIONS = [
    "소상공인확인서(유효기간 내)와 국세·지방세 납세증명서(완납) 제출 필수.",
    "동일 기업 3년 연속 참여 시 차년도부터 지원 불가.",
    "연 600만 원 한도(국비 단가 합산) — 선정평가 순서에 따라 한도 초과 사업은 자동 탈락.",
    "정부지원 90% + 자부담 10% + 부가세 10% 구조. 선정 안내일부터 14영업일 안에 납부해야 함.",
]
FANFAN_ECOM_CAUTION = "통신판매업 미신고 — 온라인 판매 페이지·상품 등록 전에 통신판매업 신고가 필요할 수 있음(등록면허세 40,500원/년, 처리 3영업일)."


def fanfan(slug, name, gov, self_share, vat, support_text, extra_cautions, prep, ecom=True, **kw):
    cost = {"kind": "fixed", "gov": gov, "self_share": self_share, "vat": vat,
            "self_now": self_share + vat}
    if ecom:
        cost["ecommerce_extra"] = 40500
    cautions = list(FANFAN_CAUTIONS) + list(extra_cautions)
    if ecom:
        cautions.append(FANFAN_ECOM_CAUTION)
    d = {
        "slug": slug,
        "name": name,
        "year": "2026년 기준 · 2027 공고 전",
        "year_num": 2027,
        "family": "판판대로",
        "family_order": 2,
        "org": "한국중소벤처기업유통원 · 판판대로",
        "status": {"state": "upcoming", "label": "2027 공고 전",
                   "note": "2026년 모집은 종료(2026-12-18 마감). 2027년 소상공인 온라인판로 모집공고는 미게시 — 통합공고(12월 말~1월) 뒤 확인.",
                   "deadline": None, "deadline_text": None},
        "summary": support_text,
        "support_text": support_text,
        "cost": cost,
        "basis": "2026년 소상공인 온라인판로 지원사업 참여기업 2차 모집공고(2026-05-27) 및 판판대로 8개 세부사업 안내",
        "sources": [
            {"name": "판판대로 — 2026년 소상공인 온라인판로 지원사업 2차 모집공고", "url": "https://www.fanfandaero.kr/download.do?fileName=%2Fgfsdata%2Fimstars%2Fupload%2Fpbanc%2F6AF18BDE-51D0-6CC6-C8DB-AAD9D6200D6A.pdf&wonFileName=%E2%98%85%E3%80%8C2026%EB%85%84+%EC%86%8C%EC%83%81%EA%B3%B5%EC%9D%B8+%EC%98%A8%EB%9D%BC%EC%9D%B8%ED%8C%90%EB%A1%9C+%EC%A7%80%EC%9B%90%EC%82%AC%EC%97%85%E3%80%8D%EC%B0%B8%EC%97%AC%EA%B8%B0%EC%97%85+2%EC%B0%A8+%EB%AA%A8%EC%A7%91%EA%B3%B5%EA%B3%A0%E2%98%85.pdf", "date": "2026-05-27"},
            {"name": "판판대로 — 사업별 모집 일정·선정평가 순서 안내", "url": "https://www.fanfandaero.kr/portal/v2/preSprtBizPbancStage.do", "date": "2026-12 확인"},
            {"name": "판판대로 — 2026년 라이브커머스 제작·운영지원 사업 안내", "url": "https://fanfandaero.kr/portal/v2/readUcenterNtcBbsView.do?nttId=20189", "date": "2026-07-09"},
            {"name": "2027년 소상공인 온라인판로 지원사업 예산·8개 메뉴 정리", "url": "https://seller-ops.tistory.com/81", "date": "2026-12-21"},
        ],
        "checks": [business_required(), excluded_industry(), smallbiz_revenue()],
        "cautions": cautions,
        "documents": ["사업자등록증명원", "소상공인확인서(유효기간 내)", "국세 납세증명서(완납)", "지방세 납세증명서(완납)"],
        "prep_tools": prep,
        "genrank_entity": None,
        "terms": [],
    }
    d.update(kw)
    return d


PROGRAMS = []

# ── 1. 국비 창업 ────────────────────────────────────────────────────
PROGRAMS.append({
    "slug": "modoo-2027",
    "name": "모두의 창업",
    "year": "2027",
    "year_num": 2027,
    "family": "국비 창업",
    "family_order": 1,
    "org": "중소벤처기업부 · 창업진흥원(일반·기술) / 소상공인시장진흥공단(로컬)",
    "status": {"state": "upcoming", "label": "2027 공고 전",
               "note": "2027 예산 4,411억 원·연 2회 2만 명 확정(2026-12-02 국회 의결). 1라운드 500만 원, 단계별 최대 3,000만 원. 모집공고는 2027년 1~3월 예상.",
               "deadline": None, "deadline_text": None},
    "summary": "1라운드 창업활동자금 500만 원에서 단계별 최대 3,000만 원까지. 예비창업자와 ‘다른 업종으로 새로 시작하는’ 창업 7년 이내 기창업자가 대상.",
    "support_text": "1라운드 500만 원 → 단계별 최대 3,000만 원 (2027 확정 예산 기준)",
    "cost": {"kind": "none", "gov": 5000000, "gov_max": 30000000, "self_now": 0},
    "basis": "2026년 2차 모두의 창업 통합 모집공고(2026-08-20)의 자격·운영 기준 + 2027년 중기부 예산 확정(2026-12-02)·확정 브리핑(2026-12-03)",
    "sources": [
        {"name": "2027 창업 지원사업 미리 보기 — 모두의 창업 4,411억·예비창업패키지 일원화 (삼성세무법인)", "url": "https://www.smtax.co.kr/home/bbs/board.php?bo_table=notice&wr_id=53", "date": "2026-12-22"},
        {"name": "모두의 창업, 2027년 2만 명 뽑고 최대 3,000만 원 (가이드)", "url": "https://guide.gotainfo.com/modoo-startup-2027/", "date": "2026-12-07"},
        {"name": "모두의 창업 지원사업 2026~2027 자격·지원금 (파운더맵)", "url": "https://foundermap.kr/programs/all-startup/", "date": "2026-12 확인"},
        {"name": "모두의 창업 프로젝트 2026 2차 통합 모집공고 요약 (ZUZU)", "url": "https://roundup.zuzu.network/support/modoo-startup-project-2026-2nd", "date": "2026-08"},
    ],
    "checks": [
        chk("years", "in", "예비창업자 또는 창업 7년 이내 기창업자", "창업 7년 초과 — 모두의 창업 대상이 아님",
            values=["pre", "lt1", "1-3", "3-7"], fix_values=["1-3"]),
        excluded_industry(),
    ],
    "cautions": [
        "기창업자는 기존 업종과 다른 업종으로 창업(이종창업)해야 인정 — 같은 업종 개인사업자 추가는 불인정(2026 2차 기준).",
        "로컬트랙은 선지출 후정산 → 먼저 쓸 현금 여유가 필요(2026 기준).",
        "받은 지원금은 지정 비목·증빙 규칙이 있고, 부가세 환급 불가·잔액 소멸 등 제한이 있음.",
        "2027년 라운드별 금액·자격·일정은 통합공고에서 최종 확정.",
        "국세·지방세 체납, 창업사업화 사업 동시 수행, 3회 이상 선정 이력 있으면 제외.",
    ],
    "documents": ["도전신청서(플랫폼 작성)", "사업자등록증명원(기창업자)", "본인인증"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "도전신청서·사업계획서 문장"},
        {"key": "software-ecommerce-sitebuilders", "why": "시제품·랜딩 페이지"},
        {"key": "services-freelance", "why": "200만 원 외주용역비로 앱·웹·디자인 외주"},
        {"key": "software-marketing-ads", "why": "1라운드 마케팅·광고 집행"},
        {"key": "software-ai-image", "why": "제출용 이미지·썸네일"},
    ],
    "genrank_entity": "모두의창업",
    "terms": [
        {"label": "대상", "value": "예비창업자(사업자등록 없음) 또는 창업 7년 이내 기창업자 중 이종창업"},
        {"label": "트랙", "value": "일반·기술(창업진흥원) / 로컬(소상공인시장진흥공단) 중 하나만"},
        {"label": "2027 규모", "value": "4,411억 원 · 연 2회 2만 명 (1라운드 500만 원, 단계별 최대 3,000만 원)"},
        {"label": "자부담", "value": "없음(창업활동자금·사업화자금 지급형)"},
        {"label": "제외", "value": "창업 제외 업종, 세금 체납, 창업사업화 동시 수행, 3회 이상 선정 이력 등"},
    ],
})

PROGRAMS.append({
    "slug": "initial-package-2027",
    "name": "초기창업패키지",
    "year": "2027",
    "year_num": 2027,
    "family": "국비 창업",
    "family_order": 1,
    "org": "중소벤처기업부 · 창업진흥원",
    "status": {"state": "upcoming", "label": "2027 공고 전",
               "note": "2027 예산 469.2억 원·520개사(일반형 400·마일스톤형 120) 반영. 주관기관 모집은 마감, 창업기업 모집공고는 미게시(2026년은 1월 23일 공고).",
               "deadline": None, "deadline_text": None},
    "summary": "창업 3년 이내 초기창업기업에게 사업화 자금 최대 1억 원(평균 0.5억). 지원금만 받는 게 아니라 총사업비의 30% 이상(현금 10% 이상)을 자부담으로 넣어야 합니다.",
    "support_text": "최대 1억 원(평균 0.5억 원) · 마일스톤형 별도 최대 1.5억 원",
    "cost": {"kind": "package", "gov_typical": 50000000, "gov_max": 100000000,
             "burden": {"metro": [0.30, 0.10], "nonmetro": [0.25, 0.10]}, "pre_no_burden": False},
    "basis": "2026년 초기창업패키지(일반형) 창업기업 모집공고(공고 제2026-38호, 2026-01-23)의 자격·자부담 기준 + 2027 예산·주관기관 공고",
    "sources": [
        {"name": "2026년 초기창업패키지(일반형) 창업기업 모집 공고 (기업마당)", "url": "https://bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000117819", "date": "2026-01-26"},
        {"name": "초기창업패키지 자부담 비율·계산법 — 총사업비의 30%가 기준 (지원레이더)", "url": "https://jwradar.com/tips/%EC%B4%88%EA%B8%B0%EC%B0%BD%EC%97%85%ED%8C%A8%ED%82%A4%EC%A7%80-%EC%9E%90%EB%B6%80%EB%8B%B4-%EA%B3%84%EC%82%B0%EB%B2%95", "date": "2026-09-25"},
        {"name": "2027 창업 지원사업 미리 보기 (삼성세무법인)", "url": "https://www.smtax.co.kr/home/bbs/board.php?bo_table=notice&wr_id=53", "date": "2026-12-22"},
    ],
    "checks": [
        chk("years", "in", "창업 3년 이내 창업기업 대표자", "창업 3년 초과 — 초기창업패키지 대상이 아님. 창업 3년 초과~7년 이내는 창업도약패키지를 보세요",
            values=["lt1", "1-3"], fix_values=["1-3"]),
        excluded_industry(),
    ],
    "cautions": [
        "예비창업자는 대상이 아님 — 사업자등록 후 창업기업 대표자만 신청 가능.",
        "자부담은 총사업비의 10~30%(지역별): 인천·서울·경기 등 수도권은 30%(현금 10%+현물 20%), 비수도권은 10~25%.",
        "자부담 현금은 선정 후 지정 계좌에 먼저 입금해야 함. 현물은 대표·직원 인건비, 사무실 임차료, 보유 기자재로 인정.",
        "정부지원금은 신청액을 넘겨 배정되지 않음. 사업계획서의 사업비와 K-Startup에 입력한 사업비가 달라지면 문제됨.",
        "동시 수행 제한·창업사업화 3회 이상 선정 이력 제외 확인.",
    ],
    "documents": ["사업계획서", "사업자등록증명원", "창업기업확인서", "국세·지방세 납세증명서", "신용정보 조회 동의서"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "사업계획서·발표자료 문장"},
        {"key": "software-ecommerce-sitebuilders", "why": "시제품·랜딩 페이지 제작"},
        {"key": "software-ai-image", "why": "제품·서비스 이미지 소재"},
        {"key": "services-freelance", "why": "개발·디자인 외주"},
        {"key": "software-marketing-ads", "why": "마케팅·광고 비목 집행"},
    ],
    "genrank_entity": None,
    "terms": [
        {"label": "대상", "value": "공고일 기준 창업 3년 이내 창업기업 대표자(예비창업자 불가)"},
        {"label": "지원금", "value": "일반형 최대 1억 원(평균 0.5억), 마일스톤형 최대 1.5억 원"},
        {"label": "자부담", "value": "총사업비의 10~30% (수도권 30% = 현금 10%+현물 20%)"},
        {"label": "2027", "value": "520개사(일반형 400·마일스톤형 120), 예산 469.2억 원. 기업 모집 공고 전"},
    ],
})

PROGRAMS.append({
    "slug": "leap-package-2027",
    "name": "창업도약패키지",
    "year": "2027",
    "year_num": 2027,
    "family": "국비 창업",
    "family_order": 1,
    "org": "중소벤처기업부 · 창업진흥원",
    "status": {"state": "upcoming", "label": "2027 공고 전",
               "note": "2027년 일반형 305개사(최대 2억)·신설 스케일업형 35개사(최대 3.5억) 계획. 주관기관 모집은 2026-11-23 마감, 창업기업 모집공고는 미게시.",
               "deadline": None, "deadline_text": None},
    "summary": "창업 3년 초과~7년 이내 도약기 창업기업 대상. 일반형 최대 2억 원, 2027년 신설 스케일업형은 최대 3.5억 원. 총사업비의 30% 이상을 자부담으로 매칭합니다.",
    "support_text": "일반형 최대 2억 원(평균 1.2억 내외) · 스케일업형 최대 3.5억 원",
    "cost": {"kind": "package", "gov_typical": 120000000, "gov_max": 200000000,
             "burden": {"metro": [0.30, 0.10], "nonmetro": [0.25, 0.10]}, "pre_no_burden": False},
    "basis": "2026년 창업도약패키지 모집공고(공고 제2026-39호)의 자격·지원 규모 + 2027년 주관기관 모집공고(제2026-622호, 2026-11-02)",
    "sources": [
        {"name": "창업도약패키지 2027 자격과 지원 규모, 업력 3~7년 신청 순서 (마켓파일럿)", "url": "https://www.marketpilot.it/guide/startup-2027/leap-package-2027", "date": "2026-12-09"},
        {"name": "2027년도 초기창업·창업도약 패키지 사업 신규 주관기관 모집 수정공고 (기업마당)", "url": "https://www.bizinfo.go.kr/cmm/fms/fileDown.do?atchFileId=FILE_000000000778576&downloadToken=eyJhbGciOiJIUzI1NiJ9.eyJwdXJwb3NlIjoiZmlsZV9kb3dubG9hZCIsImlhdCI6MTc5NTU4Njc5MiwiYXRjaEZpbGVJZCI6IkZJTEVfMDAwMDAwMDAwNzc4NTc2IiwiZmlsZVNuIjoiMSJ9.1qaAWppZ-xHoIEdR7uiC3YERcinbcbA4a19Gk6pBwh4&fileSn=1", "date": "2026-11-02"},
        {"name": "2027 창업 지원사업 미리 보기 (삼성세무법인)", "url": "https://www.smtax.co.kr/home/bbs/board.php?bo_table=notice&wr_id=53", "date": "2026-12-22"},
    ],
    "checks": [
        chk("years", "in", "창업 3년 초과~7년 이내 도약기 창업기업", "창업 3년 초과~7년 이내가 아님 — 창업 3년 이내는 초기창업패키지·모두의 창업을 보세요",
            values=["3-7"], fix_values=["3-7"]),
        excluded_industry(),
    ],
    "cautions": [
        "예비창업자·창업 3년 이내 기업은 대상이 아님(단, 초기창업패키지 등 참여기업 패스트트랙은 2026년 기준 별도).",
        "2027년 신설 스케일업형은 매출액·투자유치 실적·기업가치 등 성장성이 높은 기업 중심(수도권·비수도권 각 1곳).",
        "자부담 30% 이상(현금 10%+현물 20%, 수도권 기준). 평균 1.2억 지원 시 현금 자부담 약 1,714만 원.",
        "2026년 기준 신산업 분야는 창업 10년 이내까지 신청 가능했음 — 2027년 공고에서 확인.",
        "세금 체납, 창업사업화 동시 수행, 3회 이상 선정 이력 제외.",
    ],
    "documents": ["사업계획서", "사업자등록증명원", "창업기업확인서", "국세·지방세 납세증명서", "최근 재무제표"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "사업계획서·IR 문장"},
        {"key": "software-ecommerce-platforms", "why": "온라인 판매 채널 진출"},
        {"key": "software-ecommerce-multichannel", "why": "여러 판매 채널 통합관리"},
        {"key": "software-marketing-ads", "why": "광고·마케팅 집행"},
        {"key": "software-ai-image", "why": "제품·브랜드 이미지"},
    ],
    "genrank_entity": None,
    "terms": [
        {"label": "대상", "value": "공고일 기준 창업 3년 초과~7년 이내 도약기 창업기업(2026년 신산업 분야 10년 이내)"},
        {"label": "지원금", "value": "일반형 최대 2억 원(평균 1.2억 내외), 스케일업형 최대 3.5억 원(2027 신설)"},
        {"label": "자부담", "value": "총사업비의 30% 이상 (현금 10%+현물 20%, 수도권 기준)"},
        {"label": "2027", "value": "일반형 305개사·스케일업형 35개사(계획), 2027년 예산 585억 원"},
    ],
})

PROGRAMS.append({
    "slug": "startup-univ-2027",
    "name": "창업중심대학",
    "year": "2027",
    "year_num": 2027,
    "family": "국비 창업",
    "family_order": 1,
    "org": "중소벤처기업부 · 창업진흥원 · 권역별 창업중심대학",
    "status": {"state": "upcoming", "label": "2027 공고 전",
               "note": "2027 참여기업 모집공고는 2월 예정(2026년은 3/3 공고·3/24 마감). 12월 공고는 대학(주관기관) 모집이었음.",
               "deadline": None, "deadline_text": None},
    "summary": "예비창업자부터 창업 7년 이내 기업까지. 권역 대학이 사업화 자금(지역기반 평균 5천·최대 1억, 대학발 평균 7천·최대 1.5억)과 프로그램을 지원합니다. 예비창업자는 자부담이 없습니다.",
    "support_text": "지역기반 평균 5,000만·최대 1억 원 · 대학발 평균 7,000만·최대 1.5억 원 (2026년 기준)",
    "cost": {"kind": "package", "gov_typical": 50000000, "gov_max": 100000000,
             "burden": {"metro": [0.30, 0.10], "nonmetro": [0.25, 0.10]}, "pre_no_burden": True},
    "basis": "2026년도 창업중심대학 지역기반(제2026-135호)·대학발 모집공고 기준 + 2027년 참여기업 공고 예정(2월)",
    "sources": [
        {"name": "창업중심대학 2027, 지역기반·대학발 유형과 신청 자격, 모집 시기 (마켓파일럿)", "url": "https://www.marketpilot.it/guide/startup-2027/startup-univ-2027", "date": "2026-12-12"},
        {"name": "창업중심대학 지원금·자격·다음 공고 (모두의 MVP)", "url": "https://modumvp.com/grants/programs/%EC%B0%BD%EC%97%85%EC%A4%91%EC%8B%AC%EB%8C%80%ED%95%99/", "date": "2026-10-14"},
        {"name": "2027년 창업중심대학 신규 모집공고 신청 매뉴얼 (창업진흥원)", "url": "https://www.k-startup.go.kr/afile/fileDownload/v1rNI46IlD9MHFyews8stbCvuC2Scr-6DVPtLqbq9gT8P62A", "date": "2026-12"},
    ],
    "checks": [
        chk("years", "in", "예비창업자~창업 7년 이내", "창업 7년 초과 — 창업중심대학 대상이 아님",
            values=["pre", "lt1", "1-3", "3-7"], fix_values=["1-3"]),
        excluded_industry(),
    ],
    "cautions": [
        "지역기반은 예비창업자는 주민등록 주소지, 창업기업은 본점 소재지가 속한 권역 대학만 신청 가능 — 타 권역 선택 시 평가 없이 탈락.",
        "대학발은 대학 소속·보육·기술이전·지분투자 가운데 하나의 관계가 필요.",
        "지역기반은 청년(만 39세 이하) 우선 선정 60%(2026년).",
        "창업기업은 총사업비의 30% 이상 자부담(현금 10% 이상), 예비창업자는 자부담 없음(2026년 기준 — 2027년 공고 확인).",
        "지역기반과 대학발 중 하나만 신청 가능. 같은 아이템으로 신청자만 바꿔 여러 대학에 내면 모두 탈락.",
    ],
    "documents": ["사업계획서", "사업자등록증명원(창업기업)", "국세·지방세 납세증명서", "대학 관계 증빙(대학발)"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "사업계획서·신청서"},
        {"key": "software-ecommerce-sitebuilders", "why": "시제품·홈페이지"},
        {"key": "software-marketing-ads", "why": "초기 고객 유입"},
        {"key": "software-ai-image", "why": "제품·브랜드 이미지"},
    ],
    "genrank_entity": None,
    "terms": [
        {"label": "대상", "value": "예비창업자~공고일 기준 창업 7년 이내 기업"},
        {"label": "유형", "value": "지역기반(권역 대학) / 대학발(대학 관계 증빙) 중 하나"},
        {"label": "지원금", "value": "지역기반 평균 5천·최대 1억 원, 대학발 평균 7천·최대 1.5억 원(2026년 기준)"},
        {"label": "자부담", "value": "창업기업 총사업비 30% 이상(현금 10%), 예비창업자 없음(2026년 기준)"},
    ],
})

PROGRAMS.append({
    "slug": "youth-academy-2027",
    "name": "청년창업사관학교",
    "year": "2027",
    "year_num": 2027,
    "family": "국비 창업",
    "family_order": 1,
    "org": "중소벤처기업부 · 중소벤처기업진흥공단",
    "status": {"state": "upcoming", "label": "2027 공고 미확인",
               "note": "2027 예산 300억 원이 일부 반영됐다는 보도가 있으나 2027 입교생 모집공고는 아직 확인되지 않음(2026년은 1/30 공고·2/13 마감).",
               "deadline": None, "deadline_text": None},
    "summary": "만 39세 이하·창업 3년 이내(경험창업자는 7년 이내) 대표자 또는 예비창업자. 사업화 자금 평균 7천만·최대 1억 원과 창업공간·교육·코칭을 함께 지원합니다.",
    "support_text": "사업화 자금 평균 7,000만·최대 1억 원 (총사업비의 70% 이하) + 창업공간·교육·코칭",
    "cost": {"kind": "package", "gov_typical": 70000000, "gov_max": 100000000,
             "burden": {"metro": [0.30, 0.10], "nonmetro": [0.30, 0.10]}, "pre_no_burden": False},
    "basis": "2026년 청년창업사관학교(창업성공패키지) 기본과정 입교생 모집공고(공고 제2026-60호, 2026-01-30) 기준",
    "sources": [
        {"name": "청년창업사관학교 총정리 — 대상·지원금액 (지원금 한눈에)", "url": "https://news.wagletips.com/youth-startup-academy-guide/", "date": "2026-12-06"},
        {"name": "청년창업사관학교 2027 모집 여부와 2026 조건 (꽁돈지기)", "url": "https://youthkkongdon.com/youth-startup-academy/", "date": "2026-12-18"},
        {"name": "청년창업사관학교 — 보조금24 서비스 상세 (정부24)", "url": "https://www.gov.kr/portal/rcvfvrSvc/dtlEx/B55400900023", "date": "2026-06-22"},
    ],
    "checks": [
        chk("age", "in", "만 39세 이하", "만 40세 이상 — 청년창업사관학교 대상이 아님",
            values=["19-39"], fix_values=["19-39"]),
        chk("years", "not_in", "창업 7년 이내", "창업 7년 초과 — 대상이 아님",
            values=["gt7"], fix_values=["1-3"]),
        chk("years", "not_in", "창업 3년 이내(경험창업자는 7년 이내)", "창업 3년 초과 — 경험창업자(재창업·EXIT·정책경험)에 해당하면 신청 가능",
            values=["3-7"], fix_values=["1-3"], level="warn"),
        excluded_industry(),
    ],
    "cautions": [
        "만 39세 이하(2026년 기준 1986-01-31 이후 출생) — 기준일은 공고일.",
        "예비창업자도 지원 가능하지만 최종 합격 후 협약 전까지 사업자등록 필요. 주민등록 주소지 권역 사관학교 1곳만.",
        "경험창업자(재창업·EXIT·정책경험)는 창업 7년 이내까지 신청 가능(2026년 기준).",
        "정부지원금은 총사업비의 70% 이하 — 자부담 30% 이상(현금 10% 이상). 합격 통보 뒤 10일 내 현금 납부.",
        "2027년 예산·모집 여부는 불확실 — 2027 공고 확인 필요.",
    ],
    "documents": ["사업계획서", "사업자등록증명원/창업기업확인서", "국세·지방세 납세증명서", "건강보험자격득실확인서", "신용정보 조회 동의서"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "사업계획서·발표자료"},
        {"key": "software-ecommerce-sitebuilders", "why": "시제품·랜딩 페이지"},
        {"key": "software-ai-image", "why": "제출용 이미지·목업"},
        {"key": "software-marketing-ads", "why": "마케팅 비목"},
    ],
    "genrank_entity": None,
    "terms": [
        {"label": "대상", "value": "만 39세 이하, 창업 3년 이내 대표자 또는 예비창업자(경험창업자는 39세 이하·창업 7년 이내)"},
        {"label": "지원금", "value": "사업화 자금 평균 7천·최대 1억 원(정부지원 70% 이하)"},
        {"label": "자부담", "value": "총사업비 30% 이상 (현금 10% 이상 + 현물 20% 이하)"},
        {"label": "2027", "value": "예산 300억 원 일부 반영 보도, 모집 공고 미확인"},
    ],
})

# ── 2. 판판대로 8개 메뉴 ───────────────────────────────────────────
PROGRAMS.append(fanfan(
    "fanfandaero-online-ad-2026", "판판대로 · 온라인 홍보",
    2475000, 275000, 275000,
    "정부 2,475,000원(90%) — 네이버·카카오 광고 대행(지원광고비 한도 160만 원 내외)",
    ["지원금 전액이 광고비가 아님 — 실제 광고 집행은 160만 원 내외, 나머지는 기초 컨설팅·1일 코칭·성과 보고서.",
     "지원사업 전용 광고계정을 새로 열어야 하고, 광고 소재·상품 페이지가 준비돼 있어야 함."],
    [{"key": "software-marketing-ads", "why": "네이버·카카오 광고 채널 선택"},
     {"key": "software-ecommerce-platforms", "why": "광고 후 상품을 팔 판매 페이지"},
     {"key": "software-ecommerce-sitebuilders", "why": "광고 랜딩 페이지"},
     {"key": "software-ai-image", "why": "광고 소재 이미지"}],
    genrank_entity="판판대로-온라인-홍보-지원사업",
))
PROGRAMS.append(fanfan(
    "fanfandaero-sns-2026", "판판대로 · SNS 마케팅",
    2475000, 275000, 275000,
    "정부 2,475,000원(90%) — Meta(인스타그램·페이스북) 타겟 광고 + AI 구독권 5만 원 이내 + 1일 코칭",
    ["SNS 광고는 Meta 서비스(인스타그램·페이스북)로 진행 — 소상공인 보유 SNS 계정 권한 제공 동의 필요.",
     "광고 소재는 소상공인이 보유한 콘텐츠를 바탕으로 진행하는 것이 원칙."],
    [{"key": "software-marketing-ads", "why": "Meta·인스타그램 광고"},
     {"key": "software-ai-image", "why": "광고 소재 이미지"},
     {"key": "software-ai-video", "why": "숏폼 광고 영상"},
     {"key": "software-ecommerce-platforms", "why": "판매 페이지"}],
    genrank_entity="판판대로",
))
PROGRAMS.append(fanfan(
    "fanfandaero-livecommerce-2026", "판판대로 · 라이브커머스 제작·운영",
    3501000, 389000, 389000,
    "정부 3,501,000원(90%) — 라이브커머스 방송 기획·촬영·송출·판매 전 과정 + 기획전·숏폼 연계",
    ["참여 희망 플랫폼 1~2순위 선택: 그립, 현대홈쇼핑, 우체국쇼핑, SK스토아, NS홈쇼핑, 오아시스, 공영홈쇼핑, 지마켓, 롯데ON.",
     "2026년 2차는 2026-12-18 마감 — 2027년 공고 전."],
    [{"key": "software-ecommerce-platforms", "why": "라이브커머스 플랫폼(네이버 라이브 쇼핑 등) 비교"},
     {"key": "software-ai-video", "why": "숏폼·방송 클립 제작"},
     {"key": "software-ai-image", "why": "방송 썸네일·소재"},
     {"key": "software-marketing-ads", "why": "방송 전후 광고"}],
    genrank_entity="판판대로",
))
PROGRAMS.append(fanfan(
    "fanfandaero-onlineshoppingmall-2026", "판판대로 · 온라인쇼핑몰 판매지원",
    1800000, 0, 0,
    "정부 1,800,000원 — 자부담 0원. 온라인쇼핑몰 단독딜·소상공인 전용 기획전 노출",
    ["온라인쇼핑몰 ↔ 로컬상품관 중복 신청·선정 불가.",
     "매칭 플랫폼에 입점 및 상품등록이 완료돼 있어야 함 — 희망 플랫폼 3개를 써도 물량에 따라 다른 플랫폼에 배정될 수 있고, 배정 후 변경 불가.",
     "지원 가능 카테고리(예: 지그재그는 패션, 우체국쇼핑은 식품) 확인 필요.",
     "동일 기업 3년 연속 참여 시 차년도 지원 불가."],
    [{"key": "software-ecommerce-platforms", "why": "입점할 쇼핑몰·플랫폼 선택"},
     {"key": "software-ecommerce-multichannel", "why": "입점 후 주문·재고 관리"},
     {"key": "software-ai-image", "why": "상품 이미지·상세 소재"}],
    genrank_entity="판판대로",
))
PROGRAMS.append(fanfan(
    "fanfandaero-detailpage-2026", "판판대로 · 상세페이지 제작",
    1602000, 178000, 178000,
    "정부 1,602,000원(90%) — 제품 특장점을 반영한 온라인 상세페이지 제작",
    ["상품의 특장점·인증·후기 등 상세페이지에 넣을 자료가 준비돼야 함."],
    [{"key": "software-ai-image", "why": "상품 이미지·컷 편집"},
     {"key": "software-ecommerce-sitebuilders", "why": "랜딩·상세 페이지"},
     {"key": "software-ai-writing", "why": "상세 카피"}],
    genrank_entity="판판대로",
))
PROGRAMS.append(fanfan(
    "fanfandaero-content-2026", "판판대로 · 콘텐츠 제작",
    2349000, 261000, 261000,
    "정부 2,349,000원(90%) — 제품 소개·홍보를 위한 영상 등 콘텐츠 제작",
    ["콘텐츠 제작 범위·형식은 수행기관과 협의 — 어떤 채널에 올릴지 먼저 정해 두면 빠름."],
    [{"key": "software-ai-video", "why": "숏폼·홍보 영상"},
     {"key": "software-ai-image", "why": "콘텐츠 이미지"},
     {"key": "software-ai-writing", "why": "영상 대본·카피"}],
    genrank_entity="판판대로",
))
PROGRAMS.append(fanfan(
    "fanfandaero-product-2026", "판판대로 · 상품 개선",
    2385000, 265000, 265000,
    "정부 2,385,000원(90%) — 포장 박스·스티커·설명서, 로고·캐릭터·배너 등 상품·브랜드 개선",
    ["상품 개선의 범위(포장·브랜드 디자인)는 수행기관과 협의."],
    [{"key": "software-ai-image", "why": "로고·패키지·배너 시안"},
     {"key": "services-freelance", "why": "디자인 외주"}],
    genrank_entity="판판대로",
))
PROGRAMS.append(fanfan(
    "fanfandaero-logistics-2026", "판판대로 · 물류 서비스",
    1980000, 220000, 220000,
    "정부 1,980,000원(90%) — 상품 보관·포장·배송 등 물류 서비스",
    ["물류 서비스 범위·기간은 수행기관과 협의."],
    [{"key": "software-ecommerce-multichannel", "why": "주문·재고 관리"}],
    genrank_entity="판판대로",
))

# ── 3. 소상공인24 · 기타 ────────────────────────────────────────────
PROGRAMS.append({
    "slug": "startup-ecommerce-2026",
    "name": "창업기업 온라인 판로지원(e커머스)",
    "year": "2026년 기준 · 2027 공고 전",
    "year_num": 2027,
    "family": "소상공인24 · 판판대로",
    "family_order": 3,
    "org": "한국중소벤처기업유통원 · 판판대로",
    "status": {"state": "upcoming", "label": "2027 공고 전",
               "note": "2026년 2차 모집은 2026-07-06~07-12 마감. 2027년 모집공고는 미게시.",
               "deadline": None, "deadline_text": None},
    "summary": "창업 7년 미만 중소기업의 네이버·카카오(톡딜) 입점과 딜구좌·전용 기획전을 지원합니다. 통신판매업신고증이 필수 서류이고, 무형상품(소프트웨어·서비스·콘텐츠)은 제외 품목입니다.",
    "support_text": "온라인몰(네이버·카카오 톡딜) 입점·딜구좌·전용 기획전 지원 (자부담 공고상 없음)",
    "cost": {"kind": "none", "gov": None, "gov_max": None, "self_now": 0},
    "basis": "2026년 창업기업 온라인 판로지원사업(e커머스) 참여기업 모집공고 1차(2026-06-05)·2차(2026-07-06)",
    "sources": [
        {"name": "2026년 창업기업 온라인 판로지원사업(e커머스) 참여기업 모집 공고 (기업마당)", "url": "https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000122872", "date": "2026-06-08"},
        {"name": "2026년 2차 창업기업 온라인 판로지원사업(e커머스) 참여기업 모집 공고 (기업마당)", "url": "https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000124023", "date": "2026-07-07"},
    ],
    "checks": [
        business_required(),
        chk("years", "in", "공고일 기준 창업 7년 미만(2019.7.6. 이후 개업)", "창업 7년 이상 — 대상이 아님",
            values=["lt1", "1-3", "3-7"], fix_values=["1-3"]),
        chk("industry", "in", "유형 상품(제조·도소매·식품) 취급",
            "무형상품(소프트웨어·서비스·콘텐츠)은 지원 제외 품목 — 유형 상품을 파는 사업만 신청 가능",
            values=["commerce", "retail", "manufacturing", "food"], fix_values=["commerce"], level="fail"),
        chk("ecommerce", "in", "통신판매업 신고증 있음", "통신판매업 신고증이 필수 서류 — 통신판매업 미신고면 제출 불가",
            values=["yes"], fix_values=["yes"]),
        excluded_industry(),
    ],
    "cautions": [
        "제외 품목: 수입상품, 대기업 상품, 무형상품(소프트웨어·서비스), 시제품, 주류(전통주 예외), 의약품 등.",
        "최근 1년 이내 공정거래법 위반 불공정행위자, 세금 체납, 휴·폐업·부도 시 제외.",
        "2026년 2차는 300개사 내외 — 2027년 공고 전.",
    ],
    "documents": ["참여신청서", "사업자등록증", "중소기업확인서", "국세·지방세 납부증명서", "통신판매업신고증", "표준재무제표증명(3년 미만 제외)"],
    "prep_tools": [
        {"key": "software-ecommerce-platforms", "why": "네이버·카카오 입점 채널"},
        {"key": "software-ecommerce-multichannel", "why": "입점 후 주문·재고 관리"},
        {"key": "software-ai-image", "why": "딜구좌 상품 이미지"},
    ],
    "genrank_entity": "온라인-판로지원사업",
    "terms": [
        {"label": "대상", "value": "중소기업기본법상 중소기업, 공고일 기준 창업 7년 미만"},
        {"label": "지원", "value": "네이버·카카오(톡딜) 온라인몰 입점, 딜구좌·전용 기획전·프로모션 지원"},
        {"label": "필수 서류", "value": "통신판매업신고증"},
        {"label": "제외", "value": "무형상품, 수입·대기업 상품, 시제품, 주류(전통주 예외), 의약품 등"},
    ],
})

PROGRAMS.append({
    "slug": "voucher-2026",
    "name": "소상공인 경영안정 바우처",
    "year": "2026년 사업",
    "year_num": 2026,
    "family": "소상공인24",
    "family_order": 4,
    "org": "중소벤처기업부 · 소상공인시장진흥공단",
    "status": {"state": "open", "label": "접수 중",
               "note": "2026-12-15 수정공고로 신청 마감이 2026-12-31 18:00으로 연장됨(예산 소진 시 조기 마감). 사용 기한 2027-02-26. 2027년 사업은 통합공고 전.",
               "deadline": "2026-12-31T18:00:00+09:00", "deadline_text": "2026-12-31(목) 18:00"},
    "summary": "2025년 연매출 1억 400만 원 미만 소상공인에게 공과금·4대보험료·차량 연료비에 쓸 수 있는 25만 원 바우처를 줍니다. 자부담 0원, 갚지 않아도 됩니다.",
    "support_text": "1개 사업체당 최대 25만 원 바우처 (자부담 없음)",
    "cost": {"kind": "none", "gov": 250000, "gov_max": 250000, "self_now": 0},
    "basis": "중소벤처기업부 공고 제2026-673호 「소상공인 경영안정 바우처 지원사업」 시행 수정공고(2026-12-15)",
    "sources": [
        {"name": "2027 소상공인 경영안정 바우처 지원대상·신청일정 (대표님레이더)", "url": "https://bossradar.kr/p/smallbiz-stability-voucher", "date": "2026-12-15"},
        {"name": "소상공인24 — 경영안정 바우처 안내", "url": "https://www.sbiz24.kr/", "date": "2026-12 확인"},
    ],
    "checks": [
        business_required(),
        chk("revenue", "level_lte", "2025년 연매출 0원 초과 1억 400만 원 미만", "2025년 연매출 1억 400만 원 이상 — 바우처 대상이 아님",
            value="lt104m", fix_values=["lt104m"]),
        chk("years", "in", "2025-12-31 이전 개업", "2026년 개업(1년 미만)은 2025-12-31 이전 개업 요건에 해당하지 않음 — 2025-12-31 이전 개업이면 가능",
            values=["1-3", "3-7", "gt7"], fix_values=["1-3"]),
        excluded_industry(),
    ],
    "cautions": [
        "한 사람이 여러 사업체를 운영해도 1곳만 신청 가능.",
        "국세청 과세자료로 자격을 확인 — 대부분 서류 제출 없이 신청.",
        "사용 기한 2027-02-26, 남은 금액은 국고 회수. 예산 소진 시 조기 마감.",
        "2027년 사업 금액·기간은 통합공고(12월 말~1월)에서 확정.",
    ],
    "documents": ["온라인 신청(소상공인24 또는 소상공인경영안정바우처.kr)", "매출 재확인 시 증빙"],
    "prep_tools": [],
    "genrank_entity": "소상공인-경영안정-바우처",
    "terms": [
        {"label": "대상", "value": "2025년 연매출 0원 초과 1억 400만 원 미만, 2025-12-31 이전 개업, 정상 영업 중인 소상공인"},
        {"label": "지원", "value": "1개 사업체당 최대 25만 원 바우처 — 전기·가스·수도, 4대보험료, 차량 연료비, 전통시장 화재공제료"},
        {"label": "사용 기한", "value": "2027-02-26(금)"},
        {"label": "신청 마감", "value": "2026-12-31(목) 18:00 (예산 소진 시 조기 마감)"},
    ],
})

PROGRAMS.append({
    "slug": "strong-smallbiz-2026",
    "name": "강한소상공인 성장지원",
    "year": "2026년 기준 · 2027 공고 전",
    "year_num": 2027,
    "family": "소상공인24",
    "family_order": 4,
    "org": "중소벤처기업부 · 소상공인시장진흥공단",
    "status": {"state": "upcoming", "label": "2027 공고 전",
               "note": "2026년 소상공인 도약 지원사업(통합공고)은 2026-05-06 마감. 2027년 공고는 1~3월 예상, 명칭·금액 변경 가능.",
               "deadline": None, "deadline_text": None},
    "summary": "정상 영업 중인 소상공인에게 성장지원금 최대 300만 원과 사업화자금 최대 1억 원(정부지원 100%, 의무 자부담 없음)을 단계별 오디션으로 지원합니다.",
    "support_text": "성장지원금 최대 300만 원 + 사업화자금 최대 1억 원 (정부지원 100% · 자부담 없음)",
    "cost": {"kind": "none", "gov": 103000000, "gov_max": 103000000, "self_now": 0},
    "basis": "2026년 소상공인 도약 지원사업(로컬기업육성·강한소상공인) 참여 소상공인 모집 공고(2026-03-30) 기준",
    "sources": [
        {"name": "2026년 소상공인 도약 지원사업 모집 공고 (기업마당)", "url": "https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000120120", "date": "2026-03-30"},
        {"name": "로컬크리에이터 지원사업 2026 소상공인 도약 지원으로 개편 — 트랙별 지원금·자부담", "url": "https://happy.center24.kr/entry/2024%EB%85%84-%EB%A1%9C%EC%BB%AC%ED%81%AC%EB%A6%AC%EC%97%90%EC%9D%B4%ED%84%B0-4%EC%B2%9C%EB%A7%8C%EC%9B%90-%EC%A7%80%EC%9B%90-%EC%82%AC%EC%97%85-%EC%8B%A0%EC%B2%AD-%EA%B0%80%EC%9D%B4%EB%93%9C", "date": "2026-11-15"},
        {"name": "2027 강한소상공인 성장지원사업 신청조건 7가지 (라이프 가이드)", "url": "https://novawpnote.com/2027-%ea%b0%95%ed%95%9c%ec%86%8c%ec%83%81%ea%b3%b5%ec%9d%b8-%ec%84%b1%ec%9e%a5%ec%a7%80%ec%9b%90%ec%82%ac%ec%97%85-%ec%b5%9c%eb%8c%80-1%ec%96%b5%ec%9b%90-%ec%9e%90%eb%b6%80%eb%8b%b4-%ec%97%86/", "date": "2026-12-17"},
    ],
    "checks": [
        business_required(),
        excluded_industry(),
        smallbiz_revenue(),
    ],
    "cautions": [
        "예비창업자 대상 아님 — 신청일 현재 정상 영업 중인 소상공인(사업자등록 필요).",
        "서류 통과(성장지원금 300만 원)만으로 사업화자금이 확정되지 않음 — 권역별·전국 오디션을 추가 통과해야 함.",
        "2026년 기준 사업화자금 정부지원 100%·의무 자부담 없음 → 2027년 공고에서 달라질 수 있음.",
        "로컬기업 육성과 달리 지역 제한 없음(혁신 유형).",
        "2027년 명칭·금액·일정은 신규 공고 확인 필요.",
    ],
    "documents": ["사업계획서", "사업자등록증명원", "소상공인확인서", "국세·지방세 납세증명서"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "사업계획서·오디션 발표"},
        {"key": "software-marketing-ads", "why": "브랜드 홍보·광고"},
        {"key": "software-ecommerce-platforms", "why": "온라인 판로 확장"},
        {"key": "software-ai-image", "why": "제품·브랜드 이미지"},
    ],
    "genrank_entity": None,
    "terms": [
        {"label": "대상", "value": "소상공인기본법상 소상공인, 신청일 현재 정상 영업 중(예비창업자 불가)"},
        {"label": "지원금", "value": "성장지원금 300만 원 + 사업화자금 최대 1억 원(권역별 6천 + 전국 상위 4천)"},
        {"label": "자부담", "value": "없음 (정부지원 100%, 2026년 기준)"},
        {"label": "2027", "value": "공고 전 — 명칭·금액 변경 가능"},
    ],
})

PROGRAMS.append({
    "slug": "local-smallbiz-2026",
    "name": "로컬기업 육성 (소상공인 도약지원)",
    "year": "2026년 기준 · 2027 공고 전",
    "year_num": 2027,
    "family": "소상공인24",
    "family_order": 4,
    "org": "중소벤처기업부 · 소상공인시장진흥공단",
    "status": {"state": "upcoming", "label": "2027 공고 전",
               "note": "2026년 소상공인 도약 지원사업은 2026-05-06 마감. 2027년 공고는 1~3월 예상.",
               "deadline": None, "deadline_text": None},
    "summary": "지역 자원을 활용하는 소상공인에게 성장지원금 300만 원과 사업화자금 최대 4,000만 원(총사업비 5,000만 원의 80%)을 지원합니다. 자부담 20%(1,000만 원)는 현금 또는 현물로 채웁니다.",
    "support_text": "성장지원금 최대 300만 원 + 사업화자금 최대 4,000만 원 (총사업비 5,000만 원의 80%)",
    "cost": {"kind": "match20", "gov": 40000000, "gov_max": 40000000, "self_total": 10000000, "cash": 0},
    "basis": "2026년 소상공인 도약 지원사업(로컬기업육성) 모집 공고(2026-03-30) 기준",
    "sources": [
        {"name": "2026년 소상공인 도약 지원사업 모집 공고 (기업마당)", "url": "https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000120120", "date": "2026-03-30"},
        {"name": "소상공인 도약 지원사업 — 로컬기업 육성 vs 강한소상공인 비교", "url": "https://happy.center24.kr/entry/2024%EB%85%84-%EB%A1%9C%EC%BB%AC%ED%81%AC%EB%A6%AC%EC%97%90%EC%9D%B4%ED%84%B0-4%EC%B2%9C%EB%A7%8C%EC%9B%90-%EC%A7%80%EC%9B%90-%EC%82%AC%EC%97%85-%EC%8B%A0%EC%B2%AD-%EA%B0%80%EC%9D%B4%EB%93%9C", "date": "2026-11-15"},
        {"name": "2027년 소상공인 도약지원사업 평가표 분석 (마이엣지)", "url": "https://www.myedgesolution.com/2026/11/small-biz-leap-apply-selection.html", "date": "2026-11-25"},
    ],
    "checks": [
        business_required(),
        excluded_industry(),
        smallbiz_revenue(),
    ],
    "cautions": [
        "예비창업자·휴폐업 사업자 대상 아님 — 정상 영업 중 소상공인.",
        "국비 80%·자부담 20% 매칭 — 총사업비 5,000만 원이면 자부담 1,000만 원(현금 또는 대표 인건비·임차료 등 현물 가능).",
        "지역 자원 활용·지역경제 기여가 핵심 평가(지역성 50점+성장가능성 50점). 수도권 선정 비중 10%.",
        "2020~2025년 로컬크리에이터(개인) 선정자는 신청 불가(2026년 기준).",
        "2027년 공고 전 — 명칭·금액 변경 가능.",
    ],
    "documents": ["사업계획서", "사업자등록증명원", "소상공인확인서", "국세·지방세 납세증명서", "지역 자원 활용 증빙"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "사업계획서·오디션 발표"},
        {"key": "software-marketing-ads", "why": "지역 브랜드 홍보"},
        {"key": "software-ecommerce-platforms", "why": "온라인 판로"},
        {"key": "software-ecommerce-sitebuilders", "why": "브랜드 홈페이지"},
    ],
    "genrank_entity": None,
    "terms": [
        {"label": "대상", "value": "소상공인기본법상 소상공인, 신청일 현재 정상 영업 중(예비창업자 불가)"},
        {"label": "지원금", "value": "성장지원금 300만 원 + 사업화자금 최대 4,000만 원(총사업비 5,000만 원의 80%)"},
        {"label": "자부담", "value": "총사업비의 20% 이상(1,000만 원) — 현금 또는 현물"},
        {"label": "2027", "value": "공고 전"},
    ],
})

PROGRAMS.append({
    "slug": "ifac-arts-2027",
    "name": "인천문화재단 예술창작지원 (일반지원)",
    "year": "2027",
    "year_num": 2027,
    "family": "지자체 창작지원",
    "family_order": 5,
    "org": "(재)인천문화재단",
    "status": {"state": "closed", "label": "이번 회차 마감",
               "note": "2026-12-01 10:00 ~ 2026-12-23(수) 17:59:59 NCAS 온라인 접수 마감. 결과 발표 2027-03-12 예정. 다음 공고는 2028년도 사업.",
               "deadline": "2026-12-23T17:59:59+09:00", "deadline_text": "2026-12-23(수) 17:59:59"},
    "summary": "공고일(2026-11-23) 기준 인천에 거주하는 예술인·인천 소재 등록 예술단체가 2027년 3~12월 인천에서 진행하는 창작 사업을 지원합니다. 일반지원 분야별 최대 600만~5,000만 원.",
    "support_text": "일반지원 분야별 최대 600만~5,000만 원 (공연·연극 포함, 심의에 따라 결정)",
    "cost": {"kind": "none", "gov": None, "gov_max": None, "self_now": 0,
             "note": "지원금 정산 회계검증 수수료 별도(지원금 구간별 19만 7천~56만 9천 원)"},
    "basis": "인천문화재단 공고 제2026-209호 「2027 예술창작지원사업」 공모 공고(2026-11-23)",
    "sources": [
        {"name": "인천문화재단 — 2027 예술창작지원사업 공고", "url": "https://www.ifac.or.kr/artsSupProjects/supProjects/view.do?key=&bbsSn=236214", "date": "2026-11-23"},
        {"name": "인천문화재단 — 2027 예술창작지원사업 주요 질의응답(FAQ)", "url": "https://www.ifac.or.kr/bbs/view.do?bbsSn=236235&key=m2501152808232", "date": "2026-12-04"},
        {"name": "인천 예술창작지원사업 2027 — 분야별 지원금·행정심의 탈락 사유", "url": "https://0rdinarymagic.tistory.com/entry/%EC%9D%B8%EC%B2%9C-%EC%98%88%EC%88%A0%EC%B0%BD%EC%9E%91%EC%A7%80%EC%9B%90%EC%82%AC%EC%97%85-2027", "date": "2026-12-14"},
        {"name": "인천문화재단, 2027년 예술창작지원사업 공모 — 인천 거주 기준 개편 (경인매일)", "url": "https://www.kmaeil.com/news/articleView.html?idxno=659348", "date": "2026-11-23"},
    ],
    "checks": [
        chk("age", "in", "만 19세 이상", "만 19세 미만은 신청 불가", values=["19-39", "40+"], fix_values=["19-39"]),
        chk("region", "in", "공고일 기준 인천 거주", "인천 거주 예술인·인천 소재 등록단체만 신청 가능(2027년 개편)", values=["incheon"], fix_values=["incheon"]),
        chk("industry", "in", "예술·창작 분야 활동", "예술·창작 분야 활동이 아니면 신청 불가", values=["content"], fix_values=["content"]),
    ],
    "cautions": [
        "2027년 개편: 개인은 공고일 기준 인천 거주자, 단체는 인천 소재 등록단체만 — 인천 활동실적 3회 같은 대체 기준 없음.",
        "사업(발표)장소를 구체적으로 기재해야 행정심의 통과 — ‘미정·인천 일대·서울 ○○’은 결격.",
        "선정 사업은 지원금 정산 회계검증 수수료(구간별 19만 7천~56만 9천 원)와 예술인 고용보험 신고·납부가 필요.",
        "이번 회차는 2026-12-23 17:59:59 마감 — 다음 공고는 2028년도 사업.",
        "국공립 문화예술기관 직원, 2026년 사업 포기·미정산자 등은 부적격.",
    ],
    "documents": ["지원신청서(2027년 양식)", "분야별 필수서류", "활동실적 증빙", "NCAS 온라인 접수"],
    "prep_tools": [
        {"key": "software-ai-writing", "why": "사업계획서·작품 설명"},
        {"key": "software-ai-video", "why": "발표·작품 영상"},
        {"key": "software-ai-image", "why": "작품 이미지·포스터"},
        {"key": "software-ecommerce-sitebuilders", "why": "포트폴리오·작품 페이지"},
    ],
    "genrank_entity": None,
    "terms": [
        {"label": "대상", "value": "공고일(2026-11-23) 기준 인천 거주 예술인 또는 인천 소재 등록 예술단체(분야별 활동실적 충족)"},
        {"label": "지원금", "value": "일반지원 분야별 최대 600만~5,000만 원, 집중지원 1차년도 1,000만~1,500만 원(2차년도 5,000만~6,000만 원)"},
        {"label": "일정", "value": "접수 2026-12-01 10:00 ~ 2026-12-23 17:59:59 (NCAS) · 결과 2027-03-12 예정"},
        {"label": "자부담", "value": "없음(정산 회계검증 수수료 별도)"},
    ],
})

OUT.write_text(json.dumps({"updated_at": "2026-12-23", "basis_currency": "2026-12-23",
                           "programs": PROGRAMS}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"wrote {OUT} ({len(PROGRAMS)} programs)")
