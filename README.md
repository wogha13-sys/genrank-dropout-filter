# 탈락 필터 — 2027 지원사업, 신청서 쓰기 전에 탈락부터

GenRank.com 개발 트랙 공모전(참가 번호 `0547`, 공개 이름 `패씨LAB`) 출품작입니다.

소상공인·창업자·예비창업자가 **나이·지역·업종·창업연차·통신판매업·연매출·자부담 가능액** 7가지 조건을 고르면
2027 주요 지원사업 18개(모두의 창업, 초기·창업도약패키지, 창업중심대학, 청년창업사관학교, 판판대로 8개 메뉴,
창업기업 온라인 판로지원(e커머스), 소상공인 경영안정 바우처, 강한소상공인, 로컬기업 육성, 인천문화재단 예술창작지원)를

1. **탈락 사유부터** 거르고
2. **실제 통장에서 나갈 현금**(자부담 + 부가세 + 통신판매업 신고료, 창업패키지는 총사업비 비율로 계산)만 남기고
3. 남은 사업을 준비할 때 필요한 도구를 **GenRank.com AI 6곳의 이번 주 측정값**(순위·AI별 언급·질문별 1순위·실제 답변)으로 보여 줍니다.

한 줄: **“지원사업은 조건으로 거르고, 실행 도구는 AI 6곳이 실제로 추천한 것으로.”**

- 배포 사이트: https://wogha13-sys.github.io/genrank-dropout-filter/
- 데모 영상: (제출 후 주소 기입)
- 공모전: https://www.genrank.com/ko-kr/contest

---

## 화면 구성

| 경로 | 내용 |
|---|---|
| `/` | 조건 7개 입력 → 탈락 / 조건부 / 도전 가능 결과, 판판대로 600만 원 한도 조합 계산, GenRank.com 지원사업 인식 요약 |
| `/programs/`, `/programs/{slug}.html` | 지원사업 18개 목록·상세(탈락 조건, 자부담 계산 예, 주의사항, 준비 서류, 준비 도구, AI 6곳 인식, 근거 링크) |
| `/tools/`, `/tools/{category_key}.html` | 준비 도구 11개 카테고리: GenRank.com 순위 상위 10개 × AI 6곳 언급 표, 질문별 6곳의 1순위 합의, AI 6곳 실제 답변 발췌·인용 |
| `/questions/{slug}.html` | GenRank.com 질문 1개에 대한 AI 6곳의 실제 응답·엔티티·인용 |
| `/brands/{slug}.html` | GenRank.com 엔티티(브랜드·지원사업) 274개: 카테고리 순위, AI별 언급, 함께 나온 이름, 4주 추이 |
| `/insights/ai-support-awareness.html` | **데이터에서 찾은 것**: 지원사업·플랫폼 10개 엔티티 4주 언급 5건 vs 스마트스토어 한 브랜드 83건, 종합 1위와 질문 1위가 다른 경우 |
| `/about.html` | 방법과 출처, 한계, API 경로, 키 보안 |

정적 HTML 332쪽(빌드 시점에 서버사이드 렌더링), 페이지별 `<title>`/`meta description`/`og:image`/canonical, `sitemap.xml`, `robots.txt`(전체 허용, noindex 없음), 브랜드·카테고리·질문별 개별 URL.

## 디렉터리

```
build.py                      정적 사이트 빌더 (Jinja2 → dist/)
scripts/fetch_genrank.py      GenRank.com API v2 수집 (주간 갱신)
scripts/build_programs_data.py 지원사업 데이터셋 생성 → data/programs.json
data/genrank_cache.json       API 응답 캐시 (2026-12-20 주차, 방법론 v7.2, 엔티티 274개·카테고리 11개·질문 23개)
data/programs.json            지원사업 18개: 자격 체크 규칙·실부담 계산·출처
data/workflows.json           지원사업 ↔ 준비 도구 카테고리 연결
templates/                    base + 10개 템플릿
static/                       style.css, app.js(브라우저 필터 엔진), favicon.svg, fonts/(OG 이미지용 Noto Sans KR 서브셋·OFL)
tests/test_rules.py           규칙 엔진 단위 테스트 (10개)
tests/e2e_check.py            Chromium(Playwright) 화면·인터랙션·링크 점검 (40+ 항목)
tests/parity_check.py         Python 엔진 ↔ JS 엔진 30개 조건 대조
dist/                         빌드 결과(그대로 배포 가능한 정적 사이트)
.github/workflows/            GitHub Pages 배포 / 주간 갱신
```

## 실행 방법

요구 사항: Python 3.10+ (개발·테스트는 3.12), `pip install -r requirements.txt`

### 1) 이미 받아 둔 캐시로 빌드 (API 키 없이 가능)

```bash
python3 build.py
python3 -m http.server 8000 --directory dist
# http://localhost:8000
```

배포 URL을 고정하려면:

```bash
SITE_URL="https://<도메인>" SITE_BASE="" python3 build.py      # 루트 배포
SITE_URL="https://<계정>.github.io" SITE_BASE="/<저장소>" python3 build.py  # 프로젝트 페이지 배포
```

### 2) GenRank.com API에서 다시 받기 (주간 갱신)

키는 **환경변수로만** 읽습니다. 저장소·화면·브라우저에 넣지 않습니다.

```bash
export GENRANK_API_KEY="$(...) 또는 vault가 주입"
python3 scripts/fetch_genrank.py --stage base --force            # 주간 인덱스·카테고리·질문 (약 59회)
python3 scripts/fetch_genrank.py --stage entities --limit 400    # 상위 브랜드·답변 등장 엔티티 개요 (최대 274회)
python3 build.py
```

- 새 주차만 받으려면 `--stage base --refresh` → 같은 주면 아무것도 하지 않고 종료합니다. 이어서 `--stage entities --limit 400` 을 실행하면 캐시에 없는 엔티티만 받습니다.
- 호출 간격 2.1초(분당 28건 이하 — 한도 30/분). 429는 `Retry-After` 만큼 쉽니다.
- 오늘 기준 사용량: API 호출 총 333회(1,000/일·10,000/월 한도).
- 수집 결과는 `data/genrank_cache.json`에 `week_start`, `fetched_at`, `meta.methodology_version`, 원본 응답과 함께 저장합니다. 사이트는 이 캐시를 읽어 정적 HTML을 만듭니다(브라우저는 GenRank API를 직접 호출하지 않음).

### 3) 테스트

```bash
python3 -m unittest tests/test_rules.py     # 규칙 엔진 10개 — 통과
python3 tests/parity_check.py               # Python↔JS 30개 조건 — 불일치 0
python3 tests/e2e_check.py --shots review-shots   # Chromium으로 홈·상세·도구·질문·브랜드·인사이트 점검 — ALL PASS
```

`e2e_check.py`·`parity_check.py`는 이 환경의 Chromium(`/workspace/work/tmpchrom/chromium`)을 씁니다. 다른 환경에서는 `CHROME` 경로만 바꾸면 됩니다.

## GenRank.com API v2 사용 내역

모두 `GET`, `language=ko`, `Authorization: Bearer $GENRANK_API_KEY`.

| 경로 | 쓰는 곳 |
|---|---|
| `/models?language=ko` | AI 6곳 측정 패널 이름·가중치 |
| `/runs?language=ko&weeks=6` | 최신 완료 주차(`week_start`) 확인·갱신 판단 |
| `/categories?language=ko&limit=1000` | 카테고리 이름 확인 |
| `/categories/{key}/rankings?language=ko&limit=20` | 준비 도구 11개 카테고리 순위(상위 10개 표시) |
| `/categories/{key}/matrix?language=ko&limit=10` | AI 6곳별 브랜드 언급 수(4주 셀) → ‘6곳 중 N곳 언급’ |
| `/categories/{key}/questions?language=ko&limit=50` | 카테고리 질문 목록 |
| `/questions/{slug}/results?language=ko` | 질문별 AI 6곳 실제 응답·엔티티·인용 → 질문별 1순위 합의 |
| `/entities/{slug}/overview?language=ko` | 브랜드·지원사업 엔티티 상세(카테고리 순위, 4주 언급, 질문, 공동 언급, 출처, 추이) |

카테고리(11): `software-ecommerce-platforms`, `software-ecommerce-sitebuilders`, `software-ecommerce-multichannel`,
`software-marketing-ads`, `software-ai-writing`, `software-ai-image`, `software-ai-video`, `software-finance-tax`,
`services-professional-accounting`, `software-hr-payroll`, `services-freelance`.

### GenRank.com 데이터로 새로 계산한 것

- **지원사업 인식 합계**: GenRank.com 색인에 지원사업·플랫폼으로 존재하는 엔티티 10개의 `mentions_4w` 합 = **5건**(K-Startup·창업진흥원 같은 운영기관 2개는 별도, +4건). 같은 기간 스마트스토어는 이커머스 플랫폼 카테고리 매트릭스 6개 AI 칸 합 **83건/144**. → “AI 6곳은 지원사업 이름을 거의 말하지 않는다”는 근거.
- **질문별 1순위 합의**: `/questions/{slug}/results`의 AI별 첫 번째 엔티티를 세어 “6곳 중 N곳이 1순위로 ○○”을 계산. 종합 순위 1위와 다른 경우를 표로 분리(예: 웹사이트 빌더 종합 1위 Wix vs ‘소상공인에게 가장 좋은 웹사이트 빌더’ 6곳 중 5곳이 아임웹, 1곳이 Wix).
- **‘6곳 중 N곳 언급’**: `/categories/{key}/matrix`의 `mentions>0`인 AI 서비스 수. (GenRank.com이 발표한 share가 아닌 우리 집계라고 화면에 표기)

GenRank.com 데이터 라이선스(이용약관 3조)에 따라 모든 데이터 화면에 **출처: GenRank.com**과 측정 주차를 표시하고, 카테고리·브랜드·질문의 GenRank.com 원문 페이지로 링크합니다. 지수를 그대로 재배포하는 서비스가 아니며, 자체 계산값은 그렇게 표시합니다.

## 지원사업 데이터·출처 (2026-12-23 기준)

- 기준일 2026-12-23. 2027년 모집공고가 없는 사업은 **2026년 공고 기준**으로 표시하고, 각 프로그램 페이지에 근거(공고·기사 링크·날짜)를 붙였습니다.
- 2027 확정·예고: 모두의 창업(4,411억·연 2회 2만 명·1라운드 500만 원·단계별 최대 3,000만 원), 초기창업패키지(520개사·최대 1억/1.5억), 창업도약패키지(일반형 305개사 최대 2억·스케일업형 35개사 3.5억), 창업중심대학(2월 공고 예정), 청년창업사관학교(예산 300억 일부, 공고 미확인), 인천문화재단 예술창작지원(2026-12-23 마감).
- 2026년 공고 기준: 판판대로 8개 메뉴(정부지원 90% + 자부담 10% + 부가세 10%, 연 600만 원 한도·선정평가 순서 자동 탈락), 창업기업 온라인 판로지원(e커머스, 통신판매업신고증 필수·무형상품 제외), 소상공인 경영안정 바우처(2026-12-31 18:00 마감), 강한소상공인·로컬기업 육성.
- 자부담 계산: 판판대로는 공급가액 기준 자부담 10% + 부가세 10%, 통신판매업 미신고 시 등록면허세 40,500원을 선행 비용으로 표시. 창업패키지는 총사업비 기준 수도권 30%(현금 10%+현물 20%)·비수도권 최대 25%, 평균/최대 지원금 두 기준으로 표시. 강한소상공인은 의무 자부담 없음(2026), 로컬기업 육성은 총사업비 20%(현금·현물 가능).
- 데이터 파일: `data/programs.json`(생성: `scripts/build_programs_data.py`), 원문 링크는 각 항목 `sources`.

## 키 보안

- `GENRANK_API_KEY`는 `scripts/fetch_genrank.py`가 실행될 때 환경변수로만 읽습니다. 코드·`data/`·`dist/`·커밋에 없습니다.
- 사이트는 정적 HTML이라 방문자 브라우저가 GenRank.com API를 직접 호출하지 않으며, 키가 클라이언트로 내려가지 않습니다.
- GitHub Actions로 갱신할 때는 저장소 **Secrets**에 `GENRANK_API_KEY`를 넣습니다(저장소에 파일로 올리지 않음).

## 배포

GitHub Pages(정적) 기준:

1. 공개 저장소 생성 후 이 폴더를 push (기본 브랜치 `main`).
2. 저장소 Settings → Pages → Source: **GitHub Actions**.
3. `main`에 push하면 `.github/workflows/pages.yml`이 `configure-pages`의 origin/base_path로 `SITE_URL`·`SITE_BASE`를 넣어 `build.py`를 다시 실행하고 `dist/`를 배포합니다.
4. 주간 갱신: `.github/workflows/weekly-refresh.yml`(매주 월·수 05:30 KST)이 `GENRANK_API_KEY` Secret으로 새 주차를 확인·수집·재빌드·커밋합니다. Secret이 없으면 이 워크플로만 건너뜁니다(사이트는 그대로 동작).
   저장소 Variables에 `SITE_URL`, `SITE_BASE`를 넣어 두면 갱신 빌드의 canonical/og:url이 유지됩니다.

다른 정적 호스팅(Cloudflare Pages, Netlify, S3+CloudFront 등)도 `dist/` 폴더를 그대로 올리면 됩니다. 빌드 시 `SITE_URL`만 해당 도메인으로 지정하세요.

### 배포·제출 전 확인 사항

- [ ] `SITE_URL`(과 프로젝트 페이지면 `SITE_BASE`)을 실제 배포 주소로 넣어 `build.py` 재실행 → `dist/`의 canonical·og:url·sitemap이 실제 주소인지 확인
- [ ] 배포 후 `https://<주소>/robots.txt`, `/sitemap.xml`, `/assets/og/home.png` 열림 확인
- [ ] 홈에서 조건 변경·‘바꿔보기’·‘조건 링크 복사’ 동작 확인(모바일 포함)
- [ ] `dist/`와 저장소 전체에 `grk_` 패턴(API 키)이 없는지 확인 — `grep -r "grk_" dist data scripts templates static` → 없음
- [ ] GitHub 공개 저장소 커밋 주소(저장소 첫 화면이 아닌 커밋 URL) 복사
- [ ] 시연 영상: 홈에서 예비창업/소상공인 조건을 바꿔 탈락→조건부→도전 가능이 바뀌는 장면, 판판대로 600만 원 한도 조합, 도구 페이지의 AI 6곳 언급 표·질문 1순위 합의, AI가 본 지원사업(5 vs 83) 순서로 2~3분 촬영해 공개 업로드
- [ ] (인기상) 소개 글 최대 3개 주소 — 글에 GenRank.com과 API 사용이 드러나게 작성

## 테스트 결과 (2026-12-23)

- `tests/test_rules.py`: 10 tests OK
- `tests/parity_check.py`: 조건 30개 대조 · 불일치 0
- `tests/e2e_check.py`: ALL PASS (홈 기본 2/4/12, 예비창업 14/2/2, 되돌리기, 바꿔보기, 쿼리 불러오기, 16개 페이지 200·요소 개수, 모바일 가로 넘침 0, 브라우저 콘솔 오류 0)
- 내부 링크 검사: 332개 HTML, 깨진 내부 링크 0, 모든 페이지에 `출처: GenRank.com`·`meta description`·`og:image` 존재

## 알려진 한계

- 지원사업 조건·금액은 2026-12-23 기준 공개 공고문을 요약한 참고값입니다. 2027년 공고가 나오면 달라질 수 있고, 최종 기준은 각 사업 공고 원문입니다.
- 소상공인 상시근로자 기준은 입력받지 않으며, 업종별 매출 상한은 단순화해 적용했습니다(각 페이지 주의사항 참조).
- GenRank.com 수치는 한국어 인덱스 2026-12-20 주차(방법론 v7.2) 측정값입니다. 주간 갱신 전에는 이 주차가 유지됩니다.
- ‘6곳 중 N곳 언급’, ‘1순위 합의’, 지원사업 인식 합계는 GenRank.com API 응답 카운트로 우리가 계산한 값이며 GenRank.com의 공식 지표가 아닙니다.
- 이 서비스는 GenRank.com·정부기관과 제휴·보증 관계가 없습니다.
