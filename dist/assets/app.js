/* 탈락 필터 — 브라우저 쪽 규칙 엔진·렌더링.
   build.py 의 evaluate/ compute_cost 와 같은 규칙을 미러링한다. 데이터는 /assets/data.js */
(function () {
  "use strict";
  var D = window.DROPOUT_DATA;
  if (!D) return;

  var BASE = D.base || "";
  function u(path) { return BASE + path; }

  var REVENUE_LEVEL = { "none": 0, "lt104m": 1, "1.04-10eok": 2, "10-30eok": 3, "gt30eok": 4 };
  var SMALLBIZ_CAP = { content: 3, commerce: 4, retail: 4, food: 2, manufacturing: 4, it: 4, beauty: 2, excluded: 0 };
  var FIELD_LABEL = {};
  var OPTION_LABEL = {};
  D.fields.forEach(function (f) {
    FIELD_LABEL[f.key] = f.label;
    OPTION_LABEL[f.key] = {};
    f.options.forEach(function (o) { OPTION_LABEL[f.key][String(o.value)] = o.label; });
  });
  var FIELD_VALUE_TYPE = { cash: "int" };

  // ── 포맷 (build.py 와 동일) ─────────────────────────────────────
  function wonExact(n) {
    if (n === null || n === undefined) return "공고 확인";
    return Math.round(n).toLocaleString("ko-KR") + "원";
  }
  function wonMan(n) {
    if (n === null || n === undefined) return "공고 확인";
    n = Math.round(n);
    if (n === 0) return "0원";
    if (n >= 100000000) {
      var eok = Math.floor(n / 100000000);
      var man = Math.round((n % 100000000) / 10000);
      return eok + "억" + (man ? " " + man.toLocaleString("ko-KR") + "만 원" : " 원");
    }
    return Math.round(n / 10000).toLocaleString("ko-KR") + "만 원";
  }
  function eokFmt(n) {
    if (n === null || n === undefined) return "—";
    if (n >= 100000000) {
      var v = n / 100000000;
      return (Math.floor(v) === v ? String(v) : v.toFixed(1)) + "억 원";
    }
    return wonMan(n);
  }
  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  // ── 규칙 엔진 ───────────────────────────────────────────────────
  function checkOk(chk, cond) {
    var v = cond[chk.field];
    if (chk.kind === "in") return (chk.values || []).indexOf(v) !== -1;
    if (chk.kind === "not_in") return (chk.values || []).indexOf(v) === -1;
    if (chk.kind === "smallbiz") {
      var rev = cond.years === "pre" ? "none" : v;
      var lvl = REVENUE_LEVEL[rev] || 0;
      var cap = SMALLBIZ_CAP[cond.industry] || 0;
      return rev !== "none" && lvl <= cap;
    }
    if (chk.kind === "level_lte") {
      var r2 = cond.years === "pre" ? "none" : v;
      return r2 !== "none" && (REVENUE_LEVEL[r2] || 0) <= (REVENUE_LEVEL[chk.value] || 0);
    }
    return false;
  }

  function computeCost(p, cond) {
    var c = p.cost;
    var kind = c.kind;
    if (kind === "fixed") {
      var base = Number(c.self_now || 0);
      var extra = 0, extraReason = null;
      if (c.ecommerce_extra && cond.ecommerce === "no") {
        extra = Number(c.ecommerce_extra);
        extraReason = "통신판매업 신고 등록면허세(40,500원/년) — 미신고 시 선행 비용";
      }
      var total = base + extra;
      var sub = [];
      if (c.self_share) sub.push("자부담 " + wonExact(c.self_share) + " + 부가세 " + wonExact(c.vat));
      if (extra) sub.push("통신판매업 신고 " + wonExact(extra));
      return {
        kind: kind, cash_now: total, base: base, extra: extra, extra_reason: extraReason,
        cash_typical: total, cash_max: total, self_total: total, self_total_max: total, cash_check: total,
        main: wonExact(total), sub: sub.length ? sub.join(" + ") : "자부담·부가세 없음", has_extra: !!extra
      };
    }
    if (kind === "package") {
      if (c.pre_no_burden && cond.years === "pre") {
        return { kind: kind, cash_now: 0, base: 0, extra: 0, extra_reason: null, cash_typical: 0, cash_max: 0,
          self_total: 0, self_total_max: 0, cash_check: 0, main: "0원",
          sub: "예비창업자는 자부담 없음(2026년 기준)", has_extra: false, pre_exempt: true };
      }
      var rk = cond.region === "nonmetro" ? "nonmetro" : "metro";
      var burdenRate = c.burden[rk][0], cashRate = c.burden[rk][1];
      var govT = c.gov_typical, govM = c.gov_max;
      var totalT = govT / (1 - burdenRate), totalM = govM / (1 - burdenRate);
      var cashT = Math.round(totalT * cashRate), cashM = Math.round(totalM * cashRate);
      var selfT = Math.round(totalT * burdenRate), selfM = Math.round(totalM * burdenRate);
      var regionLabel = rk === "nonmetro" ? "비수도권(최대 25%)" : "수도권(30%)";
      return {
        kind: kind, cash_now: cashT, base: cashT, extra: 0, extra_reason: null,
        cash_typical: cashT, cash_max: cashM, self_total: selfT, self_total_max: selfM, cash_check: cashT,
        main: "현금 약 " + wonMan(cashT),
        sub: "평균 지원 " + wonMan(govT) + " 기준(총사업비의 " + Math.round(cashRate * 100) + "%) · 최대 지원 " +
             wonMan(govM) + " 시 현금 " + wonMan(cashM) + " · 현물 별도 · " + regionLabel,
        has_extra: false, region_label: regionLabel, burden_rate: burdenRate, cash_rate: cashRate
      };
    }
    if (kind === "match20") {
      var selfTotal = Number(c.self_total || 0);
      return { kind: kind, cash_now: 0, base: 0, extra: 0, extra_reason: null, cash_typical: 0, cash_max: 0,
        self_total: selfTotal, self_total_max: selfTotal, cash_check: 0, main: "현금 0원",
        sub: "자부담 " + wonMan(selfTotal) + "은 대표 인건비·임차료 등 현물로 대체 가능(총사업비의 20%)", has_extra: false };
    }
    return { kind: kind, cash_now: 0, base: 0, extra: 0, extra_reason: null, cash_typical: 0, cash_max: 0,
      self_total: 0, self_total_max: 0, cash_check: 0, main: "0원", sub: c.note || "자부담 없음(지원금 지급형)", has_extra: false };
  }

  function evaluate(p, cond) {
    var fails = [], warns = [];
    p.checks.forEach(function (chk) {
      if (!checkOk(chk, cond)) {
        var item = { field: chk.field, label: chk.label, text: chk.fail,
          fix_values: chk.fix_values || [], fix_field: chk.field };
        if (chk.level === "warn") { item.kind = "check"; warns.push(item); }
        else fails.push(item);
      }
    });
    var cost = computeCost(p, cond);
    if (fails.length === 0) {
      var avail = Number(cond.cash || 0);
      if (cost.cash_check > avail) {
        warns.push({ field: "cash", kind: "cash", label: "자부담 가능 현금",
          text: cost.kind === "package"
            ? "자부담 가능액 부족 — 현금 " + wonMan(cost.cash_check) + " 필요 (평균 지원 기준, 최대 기준 " + wonMan(cost.cash_max) + ")"
            : "자부담 가능액 부족 — 실부담 현금 " + wonExact(cost.cash_check) + " 필요",
          fix_values: [], fix_field: "cash", fix_amount: cost.cash_check });
      }
      if (p.status.state === "closed") {
        warns.push({ field: "status", kind: "status", label: "접수 상태",
          text: "이번 회차 접수 마감(" + p.status.deadline_text + ") — 다음 공고 확인", fix_values: [] });
      }
    }
    var group = fails.length ? "fail" : (warns.length ? "caution" : "pass");
    return { slug: p.slug, group: group, fails: fails, warns: warns, cost: cost };
  }

  function resolveItem(it) {
    var out = Object.assign({}, it);
    if (it.kind === "cash") {
      var amt = Number(it.fix_amount || 0);
      var opts = D.fields.filter(function (f) { return f.key === "cash"; })[0].options.map(function (o) { return o.value; });
      var v = opts.filter(function (x) { return x >= amt; })[0];
      if (v === undefined) v = opts[opts.length - 1];
      out.fix_value = v;
      out.fix_label = fieldOptionLabel("cash", v);
    } else if (it.fix_values && it.fix_values.length) {
      out.fix_value = it.fix_values[0];
      out.fix_label = fieldOptionLabel(it.field, it.fix_values[0]);
    }
    return out;
  }
  function fieldOptionLabel(field, value) {
    var fl = FIELD_LABEL[field] || field;
    var ol = (OPTION_LABEL[field] || {})[String(value)];
    return ol ? fl + " ‘" + ol + "’" : fl;
  }

  // ── 렌더링 ──────────────────────────────────────────────────────
  var GROUP_TEXT = {
    fail: ["탈락", "탈락부터 — 신청서 쓰기 전에 접어도 되는 사업"],
    caution: ["조건부", "조건부 — 자격은 맞지만 확인할 것이 남은 사업"],
    pass: ["도전 가능", "도전 가능 — 입력하신 조건에서 탈락 사유가 없는 사업"]
  };

  function reasonLi(x) {
    var h = "<li><strong>" + esc(x.text) + "</strong> <span class=\"rule\">기준: " + esc(x.label || "") + "</span>";
    if (x.fix_value !== undefined && x.fix_value !== null && x.fix_label) {
      h += " <button type=\"button\" class=\"fix\" data-field=\"" + esc(x.field) + "\" data-value=\"" + esc(x.fix_value) + "\">" + esc(x.fix_label) + "로 바꿔보기</button>";
    }
    return h + "</li>";
  }

  function toolsLine(p) {
    var tools = (p.prep_tools || []).slice(0, 3).map(function (t) {
      var info = D.toolChips[t.key];
      return info && info.top1 ? { key: t.key, name: info.name, top1: info.top1 } : null;
    }).filter(Boolean);
    if (!tools.length) return "";
    var h = "<div class=\"tools-line\"><span class=\"tl-label\">준비 도구</span>";
    tools.forEach(function (t) {
      h += "<span class=\"tl-item\"><a href=\"" + u("/tools/" + t.key + ".html") + "\">" + esc(t.name) + "</a> 1위 " +
        "<a href=\"" + u(t.top1.url) + "\">" + esc(t.top1.name) + "</a> " +
        "<span class=\"tl-note\">6곳 중 " + t.top1.mentioned_surfaces + "곳 언급</span></span>";
    });
    return h + "</div>";
  }

  function shortNote(p) {
    if (p.status.state === "open") return "탈락 사유 없음 · 지금 접수 중 — " + (p.status.deadline_text || "") + " 마감";
    return "탈락 사유 없음 · 공고 전 — 2026년 공고 기준";
  }

  function rowHtml(p, r, g) {
    var h = "<li class=\"row row-" + g + "\" data-slug=\"" + esc(p.slug) + "\">";
    h += "<div class=\"row-main\">";
    h += "<div class=\"row-title\"><a href=\"" + u(p.url) + "\">" + esc(p.name) + "</a>" +
      "<span class=\"timing timing-" + esc(p.status.state) + "\">" + esc(p.status.label) + "</span></div>";
    h += "<p class=\"row-org\">" + esc(p.org) + " · " + esc(p.year) + "</p>";
    if (g === "fail") {
      h += "<ul class=\"reasons\">" + r.fails.map(function (x) { return reasonLi(resolveItem(x)); }).join("") + "</ul>";
    } else if (g === "caution") {
      h += "<ul class=\"reasons reasons-warn\">" + r.warns.map(function (x) { return reasonLi(resolveItem(x)); }).join("") + "</ul>";
    } else {
      h += "<p class=\"row-note\">" + esc(shortNote(p)) + "</p>";
    }
    if (g !== "fail") h += toolsLine(p);
    h += "</div>";
    h += "<div class=\"row-money\"><span class=\"m-label\">실부담 현금</span>" +
      "<span class=\"m-val\">" + esc(r.cost.main) + "</span>" +
      "<span class=\"m-sub\">" + esc(r.cost.sub) + "</span>" +
      "<a class=\"row-more\" href=\"" + u(p.url) + "\">" + esc(p.name) + " 자세히 →</a></div>";
    h += "</li>";
    return h;
  }

  function comboHtml(resultsBySlug) {
    var cum = 0;
    var rowsHtml = "";
    D.fanfanOrder.forEach(function (fo) {
      var p = D.programs.filter(function (x) { return x.slug === fo.slug; })[0];
      var r = resultsBySlug[fo.slug];
      if (!p || !r) return;
      var status = r.group;
      var mine = status === "pass" || status === "caution";
      var take = false, exceed = false;
      if (mine) {
        if (cum + fo.gov <= 6000000) { take = true; cum += fo.gov; } else { exceed = true; }
      }
      var label = status === "fail" ? "탈락" : status === "caution" ? "조건부" : "도전 가능";
      var last;
      if (!mine) last = "<span class=\"muted\">대상 아님</span>";
      else if (take) last = "<strong>합산 " + wonExact(cum) + "</strong>";
      else last = "<strong class=\"bad\">한도 초과 — 자동 탈락 예상</strong>";
      rowsHtml += "<tr class=\"" + (exceed ? "exceed" : "") + "\">" +
        "<td data-label=\"순서\">" + esc(fo.order) + "</td>" +
        "<td data-label=\"메뉴\"><a href=\"" + u("/programs/" + fo.slug + ".html") + "\">" + esc(p.name.replace("판판대로 · ", "")) + "</a></td>" +
        "<td data-label=\"정부지원금\" class=\"num\">" + wonExact(fo.gov) + "</td>" +
        "<td data-label=\"내 조건\">" + label + "</td>" +
        "<td data-label=\"합산 결과\">" + last + "</td></tr>";
    });
    var used = cum, remaining = 6000000 - cum;
    return "<section class=\"combo\" id=\"combo\">" +
      "<h3>판판대로 8개 메뉴 조합 — 연 600만 원 한도</h3>" +
      "<p class=\"combo-lead\">선정평가 순서(2026년 안내)대로 정부지원금 단가를 합산했습니다. 모두 70점 이상으로 통과했다고 가정하면 <strong>" +
      eokFmt(used) + " 사용, " + wonExact(remaining) + " 남음</strong>. 한도를 넘긴 뒤 순서의 메뉴는 자동 탈락 처리됩니다.</p>" +
      "<div class=\"table-scroll\"><table class=\"combo-table\"><thead><tr><th scope=\"col\">평가 순서</th><th scope=\"col\">메뉴</th><th scope=\"col\">정부지원금</th><th scope=\"col\">내 조건</th><th scope=\"col\">합산 결과</th></tr></thead><tbody>" +
      rowsHtml +
      "</tbody></table></div>" +
      "<p class=\"combo-note\">SNS 마케팅(247.5만 원)은 2026년 별도 차수(7.29~8.12)에 평가돼 위 순서에서 뺐습니다. 실제 평가 순서·일정·한도는 2027년 공고에서 달라질 수 있습니다.</p></section>";
  }

  function render() {
    var cond = state;
    var results = D.programs.map(function (p) { return { p: p, r: evaluate(p, cond) }; });
    var byGroup = { fail: [], caution: [], pass: [] };
    results.forEach(function (x) { byGroup[x.r.group].push(x); });
    ["fail", "caution", "pass"].forEach(function (g) {
      byGroup[g].sort(function (a, b) {
        return (a.p.family_order - b.p.family_order) || a.p.name.localeCompare(b.p.name, "ko");
      });
    });

    var countsEl = document.getElementById("results-counts");
    if (countsEl) {
      countsEl.innerHTML = "탈락 <b>" + byGroup.fail.length + "</b> · 조건부 <b>" + byGroup.caution.length +
        "</b> · 도전 가능 <b>" + byGroup.pass.length + "</b> <span class=\"of\">/ " + D.programs.length + "개 사업</span>";
    }
    var demoEl = document.getElementById("demo-label");
    if (demoEl) {
      var different = D.fields.some(function (f) { return String(state[f.key]) !== String(D.demo[f.key]); });
      demoEl.textContent = different ? "직접 입력한 조건으로 계산했습니다. 조건은 주소 링크에 담깁니다." : D.demoLabel;
    }

    var body = "";
    ["fail", "caution", "pass"].forEach(function (g) {
      body += "<section class=\"group group-" + g + "\" id=\"group-" + g + "\">";
      body += "<h3 class=\"group-title\"><span class=\"stamp " + g + "\">" + GROUP_TEXT[g][0] + "</span>" +
        "<span class=\"gt-text\">" + GROUP_TEXT[g][1] + "</span><span class=\"gt-count\">" + byGroup[g].length + "</span></h3>";
      if (byGroup[g].length) {
        body += "<ol class=\"rows\">";
        byGroup[g].forEach(function (x) { body += rowHtml(x.p, x.r, g); });
        body += "</ol>";
      } else {
        body += "<p class=\"empty\">이 조건에서는 해당하는 사업이 없습니다.</p>";
      }
      body += "</section>";
    });
    var bySlug = {};
    results.forEach(function (x) { bySlug[x.p.slug] = x.r; });
    body += comboHtml(bySlug);
    var wrap = document.getElementById("results-body");
    if (wrap) wrap.innerHTML = body;
    syncGroupsVisibility();
    writeQuery();
  }

  function syncGroupsVisibility() { /* 자리 표시: 그룹은 항상 보여 준다 */ }

  // ── 상태·URL·입력 동기화 ─────────────────────────────────────────
  var state = Object.assign({}, D.demo);

  function hasQueryParams() {
    return window.location.search.length > 1;
  }

  function readQuery() {
    var sp = new URLSearchParams(window.location.search);
    var has = false;
    D.fields.forEach(function (f) {
      if (!sp.has(f.key)) return;
      var raw = sp.get(f.key);
      var val = raw;
      if (FIELD_VALUE_TYPE[f.key] === "int") val = parseInt(raw, 10);
      var ok = f.options.some(function (o) { return String(o.value) === String(val); });
      if (ok) { state[f.key] = val; has = true; }
    });
    if (has && state.years === "pre") state.revenue = "none";
    return has;
  }

  function writeQuery() {
    var sp = new URLSearchParams();
    var different = D.fields.some(function (f) { return String(state[f.key]) !== String(D.demo[f.key]); });
    if (different) {
      D.fields.forEach(function (f) {
        if (f.key === "revenue" && state.years === "pre") return;
        sp.set(f.key, String(state[f.key]));
      });
    }
    var url = window.location.pathname + (different ? "?" + sp.toString() : "");
    window.history.replaceState(null, "", url);
  }

  function syncUI() {
    D.fields.forEach(function (f) {
      var inputs = document.querySelectorAll('input[name="' + f.key + '"]');
      var isPre = (f.key === "revenue" && state.years === "pre");
      inputs.forEach(function (inp) {
        inp.checked = String(inp.value) === String(state[f.key]);
        inp.disabled = isPre;
      });
      var fs = document.querySelector('.field[data-field="' + f.key + '"]');
      if (fs) fs.classList.toggle("is-disabled", isPre);
    });
  }

  function setField(field, value) {
    if (field === "cash") value = parseInt(value, 10);
    state[field] = value;
    if (field === "years") {
      if (value === "pre") state.revenue = "none";
      else if (state.revenue === "none") state.revenue = D.demo.revenue;
    }
    syncUI();
    render();
  }

  function bind() {
    var form = document.getElementById("filter-form");
    if (form) {
      form.addEventListener("change", function (e) {
        var t = e.target;
        if (!t || !t.name) return;
        var v = FIELD_VALUE_TYPE[t.name] === "int" ? parseInt(t.value, 10) : t.value;
        setField(t.name, v);
      });
      // 예비창업 안내 문구
      var revLegend = document.querySelector('.field[data-field="revenue"] legend');
      if (revLegend && !revLegend.querySelector(".pre-note")) {
        var s = document.createElement("span");
        s.className = "fine pre-note";
        s.textContent = " 예비창업자는 해당 없음";
        revLegend.appendChild(s);
      }
    }
    var results = document.getElementById("results");
    if (results) {
      results.addEventListener("click", function (e) {
        var btn = e.target.closest ? e.target.closest(".fix") : null;
        if (!btn) return;
        e.preventDefault();
        var field = btn.getAttribute("data-field");
        var value = btn.getAttribute("data-value");
        if (field) setField(field, value);
        // 바꾼 뒤 결과 요약을 스크린리더에 알린다
        var counts = document.getElementById("results-counts");
        if (counts) {
          counts.setAttribute("tabindex", "-1");
          counts.focus({ preventScroll: true });
        }
      });
    }
    var copyBtn = document.getElementById("btn-copy");
    var status = document.getElementById("copy-status");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var url = window.location.href;
        function done(ok) {
          if (status) {
            status.textContent = ok ? "조건 링크를 복사했습니다." : "주소창의 링크를 복사해 주세요: " + url;
            setTimeout(function () { status.textContent = ""; }, 5000);
          }
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url).then(function () { done(true); }, function () { done(false); });
        } else {
          done(false);
        }
      });
    }
    var resetBtn = document.getElementById("btn-reset");
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        state = Object.assign({}, D.demo);
        window.history.replaceState(null, "", window.location.pathname);
        syncUI();
        render();
      });
    }
  }

  function init() {
    readQuery();
    syncUI();
    bind();
    render();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
