(function () {
  "use strict";

  var raw = document.getElementById("appData");
  if (!raw) return;

  var data;
  try {
    data = JSON.parse(raw.textContent);
  } catch (err) {
    return;
  }

  var root = document.documentElement.getAttribute("data-root") || "./";
  var OUTFITS = ["tee", "long", "jacket", "coat", "padded"];
  var OUTFIT_NAME = {};
  var OUTFIT_RANGE = {};
  data.outfits.forEach(function (o) {
    OUTFIT_NAME[o.code] = o.name;
    OUTFIT_RANGE[o.code] = o.range;
  });

  function clampMonth(n) {
    n = parseInt(n, 10);
    return n >= 1 && n <= 12 ? n : null;
  }

  var params = new URLSearchParams(window.location.search);
  var now = new Date();
  var state = {
    outfit: OUTFITS.indexOf(params.get("outfit")) >= 0 ? params.get("outfit") : "tee",
    month: clampMonth(params.get("month")) || data.buildMonth || now.getMonth() + 1,
    dry: params.get("dry") === "1"
  };
  // 주소에 달을 적지 않았으면 오늘이 있는 달을 쓴다 (한국 시간 기준은 브라우저의 현지 날짜).
  if (!clampMonth(params.get("month"))) {
    state.month = now.getMonth() + 1;
  }

  var el = {
    outfitWrap: document.getElementById("outfitChips"),
    monthWrap: document.getElementById("monthChips"),
    dry: document.getElementById("dryFilter"),
    title: document.getElementById("resultTitle"),
    note: document.getElementById("resultNote"),
    rows: document.getElementById("rows"),
    liveFail: document.getElementById("liveFail")
  };

  var live = {}; // slug -> {temp, code, local}
  var liveState = "idle"; // idle | loading | ok | failed

  var WEATHER = {
    0: "맑음", 1: "대체로 맑음", 2: "대체로 맑음", 3: "흐림", 45: "안개", 48: "안개",
    51: "이슬비", 53: "이슬비", 55: "이슬비", 56: "이슬비", 57: "이슬비",
    61: "비", 63: "비", 65: "비", 66: "비", 67: "비",
    71: "눈", 73: "눈", 75: "눈", 77: "눈",
    80: "소나기", 81: "소나기", 82: "소나기", 85: "소낙눈", 86: "소낙눈",
    95: "뇌우", 96: "뇌우", 99: "뇌우"
  };

  function filtered() {
    var m = state.month - 1;
    return data.countries.filter(function (c) {
      var row = c.months[m];
      if (row[3] !== state.outfit) return false;
      if (state.dry && row[2] > 10) return false;
      return true;
    });
  }

  function fmt(x) {
    return (Math.round(x * 10) / 10).toFixed(1).replace(/\.0$/, "");
  }

  function make(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function buildRow(c, m) {
    var row = c.months[m];
    var li = make("li", "crow");
    li.setAttribute("data-slug", c.slug);

    var rank = make("span", "ai-rank");
    var rankLink = make("a", null, c.rank + "위");
    rankLink.href = "https://www.genrank.com/ko-kr/e/" + encodeURIComponent(c.slug);
    rankLink.rel = "noopener";
    rankLink.title = "GenRank.com 국가 순위 " + c.rank + "위 (측정 주 " + data.week + ")";
    rank.appendChild(rankLink);
    if (c.prev !== null && c.prev !== undefined && c.prev !== c.rank) {
      var d = c.prev - c.rank;
      var mv = make("span", "mv " + (d > 0 ? "up" : "down"), (d > 0 ? "▲" : "▼") + Math.abs(d));
      mv.title = "지난주 " + c.prev + "위 → 이번 주 " + c.rank + "위";
      rank.appendChild(mv);
    }
    li.appendChild(rank);

    var who = make("span", "who");
    var name = make("a", "cname", c.name);
    name.href = root + "c/" + encodeURIComponent(c.slug) + "/";
    who.appendChild(name);
    who.appendChild(make("span", "city", c.city));
    li.appendChild(who);

    var temp = make("span", "temp");
    temp.appendChild(make("strong", "band-" + row[3], Math.round(row[0]) + "°"));
    temp.appendChild(make("span", "tmin", "밤 " + Math.round(row[1]) + "°"));
    li.appendChild(temp);

    li.appendChild(make("span", "rain", "비 " + row[2] + "일"));

    var why = make("span", "why");
    if (c.best && c.best.label) {
      if (c.best.slug) {
        var wl = make("a", null, c.best.label + " " + c.best.rank + "위");
        wl.href = "https://www.genrank.com/ko-kr/q/" + encodeURIComponent(c.best.slug);
        wl.rel = "noopener";
        why.appendChild(wl);
      } else {
        why.appendChild(document.createTextNode(c.best.label + " " + c.best.rank + "위"));
      }
      if (c.best.named) {
        why.appendChild(document.createTextNode(" · " + (c.best.named === 6 ? "6곳 모두" : c.best.named + "곳")));
      }
    } else {
      why.textContent = "GenRank.com 질문에 이름이 나오지 않았습니다";
    }
    li.appendChild(why);

    var nowSpan = make("span", "now");
    if (live[c.slug]) {
      var L = live[c.slug];
      var text = "지금 " + Math.round(L.temp) + "°";
      if (WEATHER[L.code]) text += " " + WEATHER[L.code];
      nowSpan.textContent = text;
      nowSpan.title = c.city + " 현지 " + L.local + " · Open-Meteo";
    } else if (liveState === "failed") {
      nowSpan.textContent = "";
    }
    li.appendChild(nowSpan);
    return li;
  }

  function render() {
    var list = filtered();
    var m = state.month - 1;
    var name = OUTFIT_NAME[state.outfit];

    if (el.outfitWrap) {
      Array.prototype.forEach.call(el.outfitWrap.querySelectorAll(".chip"), function (b) {
        b.setAttribute("aria-pressed", b.getAttribute("data-outfit") === state.outfit ? "true" : "false");
      });
    }
    if (el.monthWrap) {
      Array.prototype.forEach.call(el.monthWrap.querySelectorAll(".mchip"), function (b) {
        b.setAttribute("aria-pressed", Number(b.getAttribute("data-month")) === state.month ? "true" : "false");
      });
    }
    if (el.dry) el.dry.checked = state.dry;

    if (el.title) {
      el.title.textContent = state.month + "월 · " + name + " " + list.length + "곳" + (state.dry ? " · 비 오는 날 10일 이하" : "");
    }
    if (el.note) {
      var base = "낮 최고기온 평균이 " + OUTFIT_RANGE[state.outfit] + "인 나라입니다.";
      var sameMonth = data.countries.filter(function (c) { return c.months[m][3] === state.outfit; });
      var dryCount = sameMonth.filter(function (c) { return c.months[m][2] <= 10; }).length;
      if (state.dry) {
        base += " " + state.month + "월 " + name + "인 " + sameMonth.length + "곳 가운데 비 오는 날이 10일 이하인 곳만 골랐습니다.";
      } else {
        base += " 비 오는 날 10일 이하만 보면 " + dryCount + "곳입니다.";
      }
      el.note.textContent = base + " 측정 주 " + data.week + " · 출처: GenRank.com";
    }

    if (el.rows) {
      el.rows.textContent = "";
      if (!list.length) {
        var empty = make("li", "empty", "이 달에 " + name + " 차림인 나라는 없습니다. 다른 달이나 다른 옷을 골라 보세요.");
        el.rows.appendChild(empty);
      } else {
        var frag = document.createDocumentFragment();
        list.forEach(function (c) { frag.appendChild(buildRow(c, m)); });
        el.rows.appendChild(frag);
      }
    }

    try {
      var q = "?outfit=" + encodeURIComponent(state.outfit) + "&month=" + state.month + (state.dry ? "&dry=1" : "");
      window.history.replaceState(null, "", window.location.pathname + q);
    } catch (err) { /* 파일 주소 등에서 실패해도 화면은 그대로 둔다 */ }
  }

  function bind() {
    if (el.outfitWrap) {
      el.outfitWrap.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest(".chip") : null;
        if (!btn) return;
        state.outfit = btn.getAttribute("data-outfit");
        render();
      });
    }
    if (el.monthWrap) {
      el.monthWrap.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest(".mchip") : null;
        if (!btn) return;
        state.month = Number(btn.getAttribute("data-month"));
        render();
      });
    }
    if (el.dry) {
      el.dry.addEventListener("change", function () {
        state.dry = el.dry.checked;
        render();
      });
    }
  }

  function loadLive() {
    if (!window.fetch || !data.countries.length) return;
    liveState = "loading";
    var lat = data.countries.map(function (c) { return c.lat; }).join(",");
    var lon = data.countries.map(function (c) { return c.lon; }).join(",");
    var url = "https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon +
      "&current=temperature_2m,weather_code&timezone=auto";
    var timer = window.setTimeout(function () { if (liveState === "loading") failLive(); }, 8000);
    fetch(url, { mode: "cors" })
      .then(function (res) {
        if (!res.ok) throw new Error("bad status");
        return res.json();
      })
      .then(function (json) {
        window.clearTimeout(timer);
        var arr = Array.isArray(json) ? json : [json];
        arr.forEach(function (item, i) {
          var c = data.countries[i];
          if (!c || !item || !item.current || typeof item.current.temperature_2m !== "number") return;
          var offset = typeof item.utc_offset_seconds === "number" ? item.utc_offset_seconds : 0;
          var local = new Date(Date.now() + offset * 1000).toISOString().slice(11, 16);
          live[c.slug] = { temp: item.current.temperature_2m, code: item.current.weather_code, local: local };
        });
        if (Object.keys(live).length) {
          liveState = "ok";
          render();
        } else {
          failLive();
        }
      })
      .catch(function () {
        window.clearTimeout(timer);
        failLive();
      });
  }

  function failLive() {
    liveState = "failed";
    if (el.liveFail) el.liveFail.hidden = false;
    render();
  }

  // 새 측정 주가 지났는데 이 쪽이 지난 판이면 알려 준다 (한국 시간 기준 날짜)
  var newWeekEl = document.getElementById("newWeek");
  if (newWeekEl && data.nextWeek) {
    var kstDay = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
    if (kstDay >= data.nextWeek) {
      newWeekEl.hidden = false;
      newWeekEl.textContent = "새 측정 주(" + data.nextWeek + ")가 시작되었습니다. 이 쪽은 " + data.week +
        "판입니다. 새 판은 매주 월요일 08시(한국 시간)에 갱신됩니다.";
    }
  }

  bind();
  render();
  loadLive();
})();
