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

  var W = window.GaldalWatch || null;
  var MAX_WATCH = W ? W.MAX : 5;
  var SITE_URL = "https://kim006z.github.io/galdal/";
  var LIVE_TIMEOUT_MS = 4000;

  function clampMonth(n) {
    n = parseInt(n, 10);
    return n >= 1 && n <= 12 ? n : null;
  }

  var params = new URLSearchParams(window.location.search);
  var now = new Date();
  var state = {
    outfit: OUTFITS.indexOf(params.get("outfit")) >= 0 ? params.get("outfit") : "tee",
    month: clampMonth(params.get("month")) || data.buildMonth || now.getMonth() + 1,
    dry: params.get("dry") === "1",
    cheap: params.get("cheap") === "1"
  };
  // 주소에 달을 적지 않았으면 오늘이 있는 달을 쓴다 (한국 시간 기준은 브라우저의 현지 날짜).
  if (!clampMonth(params.get("month"))) {
    state.month = now.getMonth() + 1;
  }

  var el = {
    outfitWrap: document.getElementById("outfitChips"),
    monthWrap: document.getElementById("monthChips"),
    dry: document.getElementById("dryFilter"),
    cheap: document.getElementById("priceFilter"),
    title: document.getElementById("resultTitle"),
    note: document.getElementById("resultNote"),
    rows: document.getElementById("rows"),
    liveFail: document.getElementById("liveFail"),
    liveStatus: document.getElementById("liveStatus"),
    invertTitle: document.getElementById("invertTitle"),
    invertNote: document.getElementById("invertNote"),
    invertMiss: document.getElementById("invertMiss"),
    invertHidden: document.getElementById("invertHidden"),
    watchList: document.getElementById("watchList"),
    watchCount: document.getElementById("watchCount"),
    watchMsg: document.getElementById("watchMsg"),
    watchTopMsg: document.getElementById("watchTopMsg"),
    watchIcs: document.getElementById("watchIcs"),
    doll: document.getElementById("doll"),
    dollCaption: document.getElementById("dollCaption"),
    dollNote: document.getElementById("dollNote")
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

  function bySlug(slug) {
    for (var i = 0; i < data.countries.length; i += 1) {
      if (data.countries[i].slug === slug) return data.countries[i];
    }
    return null;
  }

  function isCheap(c) {
    return typeof c.price === "number" && c.price < data.koreaPrice;
  }

  function filtered() {
    var m = state.month - 1;
    return data.countries.filter(function (c) {
      var row = c.months[m];
      if (row[3] !== state.outfit) return false;
      if (state.dry && row[2] > 10) return false;
      if (state.cheap && !isCheap(c)) return false;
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
    var saved = W && W.has(c.slug);
    var wb = make("button", "watchbtn", saved ? "관심 담김" : "관심 담기");
    wb.type = "button";
    wb.setAttribute("data-watch-slug", c.slug);
    wb.setAttribute("aria-pressed", saved ? "true" : "false");
    wb.title = "관심 나라에 담기 (이 브라우저에 최대 5곳)";
    who.appendChild(wb);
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

  // ---------- AI 순위 역전 검산 ----------

  function inversionData() {
    var m = state.month - 1;
    var ranked = data.countries.slice().sort(function (a, b) { return a.rank - b.rank; });
    var top10 = ranked.slice(0, 10);
    var fit = top10.filter(function (c) { return c.months[m][3] === state.outfit; });
    var miss = top10.filter(function (c) { return c.months[m][3] !== state.outfit; });
    var pool = data.countries.filter(function (c) {
      if (c.months[m][3] !== state.outfit) return false;
      if (state.dry && c.months[m][2] > 10) return false;
      if (state.cheap && !isCheap(c)) return false;
      return true;
    });
    var hidden = pool.filter(function (c) { return c.rank > 10; }).sort(function (a, b) {
      var d = b.months[m][4] - a.months[m][4];
      if (Math.abs(d) > 1e-9) return d;
      return a.rank - b.rank;
    }).slice(0, 3);
    return { m: m, fit: fit, miss: miss, hidden: hidden, pool: pool };
  }

  function renderInvert() {
    if (!el.invertTitle) return;
    var inv = inversionData();
    var m = inv.m;
    var mname = state.month + "월";
    var oname = OUTFIT_NAME[state.outfit];
    var rng = OUTFIT_RANGE[state.outfit];

    el.invertTitle.textContent = mname + " " + oname + ": AI 상위 10곳 중 " + inv.fit.length +
      "곳이 맞고 " + inv.miss.length + "곳은 다릅니다";

    var note = "GenRank.com 국가 순위 1~10위 가운데 " + mname + "에 " + oname + "(" + rng + ")인 곳은 " +
      inv.fit.length + "곳입니다. ";
    if (inv.hidden.length) {
      note += "상위 10곳 밖에서 기온이 가장 잘 맞는 곳은 " + inv.hidden.map(function (c) {
        var r = c.months[m];
        return c.name + "(" + c.rank + "위, " + c.city + " " + fmt(r[0]) + "°C·비 " + r[2] + "일·점수 " + fmt(r[4]) + ")";
      }).join(", ") + "입니다.";
    } else {
      note += "이 달에 " + oname + "인 나라는 " + inv.pool.length + "곳입니다.";
    }
    el.invertNote.textContent = note + " 측정 주 " + data.week + " · 출처: GenRank.com";

    if (el.invertMiss) {
      el.invertMiss.textContent = "";
      if (!inv.miss.length) {
        el.invertMiss.appendChild(make("li", "empty", "AI 상위 10곳 모두 이 달 옷차림이 맞습니다."));
      } else {
        inv.miss.forEach(function (c) {
          var r = c.months[m];
          var li = make("li", null);
          li.appendChild(make("span", "irank", c.rank + "위"));
          li.appendChild(document.createTextNode(" "));
          var a = make("a", null, c.name);
          a.href = root + "c/" + encodeURIComponent(c.slug) + "/";
          li.appendChild(a);
          li.appendChild(make("span", "city", " " + c.city + " "));
          li.appendChild(make("strong", "band-" + r[3], fmt(r[0]) + "°C"));
          li.appendChild(document.createTextNode(" "));
          li.appendChild(make("span", "tagon band-soft-" + r[3], OUTFIT_NAME[r[3]]));
          el.invertMiss.appendChild(li);
        });
      }
    }

    if (el.invertHidden) {
      el.invertHidden.textContent = "";
      if (!inv.hidden.length) {
        el.invertHidden.appendChild(make("li", "empty", "이 달에 " + oname + "인 나라가 없습니다."));
      } else {
        inv.hidden.forEach(function (c) {
          var r = c.months[m];
          var li = make("li", null);
          li.appendChild(make("span", "irank", c.rank + "위"));
          li.appendChild(document.createTextNode(" "));
          var a = make("a", null, c.name);
          a.href = root + "c/" + encodeURIComponent(c.slug) + "/";
          li.appendChild(a);
          li.appendChild(make("span", "city", " " + c.city + " "));
          li.appendChild(make("strong", "band-" + r[3], fmt(r[0]) + "°C "));
          li.appendChild(make("span", "muted", "비 " + r[2] + "일 · 점수 " + fmt(r[4])));
          el.invertHidden.appendChild(li);
        });
      }
    }
  }

  // ---------- 관심 나라 추적함 ----------

  function watchItemFor(c, month) {
    var r = c.months[month - 1];
    return {
      slug: c.slug, name: c.name, city: c.city, rank: c.rank, week: data.week,
      month: month, tmax: r[0], outfit: r[3], outfitName: OUTFIT_NAME[r[3]],
      savedAt: new Date().toISOString()
    };
  }

  function setWatchMsg(text) {
    if (el.watchMsg) el.watchMsg.textContent = text;
    if (el.watchTopMsg) el.watchTopMsg.textContent = text;
  }

  function updateWatchButtons() {
    if (!W) return;
    var saved = {};
    W.list().forEach(function (i) { saved[i.slug] = 1; });
    Array.prototype.forEach.call(document.querySelectorAll(".watchbtn[data-watch-slug]"), function (b) {
      var on = !!saved[b.getAttribute("data-watch-slug")];
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.textContent = on ? "관심 담김" : "관심 담기";
    });
  }

  function renderWatch() {
    if (!W || !el.watchList) return;
    var items = W.list();
    if (el.watchCount) el.watchCount.textContent = items.length + "/" + MAX_WATCH;
    el.watchList.textContent = "";
    if (!items.length) {
      el.watchList.appendChild(make("li", "empty",
        "아직 담은 나라가 없습니다. 목록의 ‘관심 담기’를 누르면 여기에 최대 5곳까지 담깁니다."));
    } else {
      items.forEach(function (it) {
        var cur = bySlug(it.slug);
        var li = make("li", "watchitem");
        li.setAttribute("data-slug", it.slug);
        var top = make("div", "wtop");
        if (cur) {
          var a = make("a", "cname", it.name);
          a.href = root + "c/" + encodeURIComponent(it.slug) + "/";
          top.appendChild(a);
        } else {
          top.appendChild(make("strong", "cname", it.name));
        }
        top.appendChild(make("span", "city", " " + (it.city || "")));
        li.appendChild(top);

        var cmp = make("div", "wcmp");
        if (!cur) {
          cmp.textContent = "이번 판에 이 나라가 없습니다.";
        } else {
          var day = String(it.savedAt || "").slice(0, 10);
          var rankTxt = "저장 " + day + " " + it.rank + "위 → 지금 " + cur.rank + "위 ";
          if (cur.rank === it.rank) {
            rankTxt += "(그대로)";
          } else {
            var d = it.rank - cur.rank;
            rankTxt += (d > 0 ? "▲" + d + " 올랐습니다" : "▼" + Math.abs(d) + " 내렸습니다");
          }
          cmp.appendChild(make("span", "wrank", rankTxt));
          var mi = (it.month || 1) - 1;
          var row = cur.months[mi];
          var same = Math.abs(row[0] - it.tmax) < 0.05 && row[3] === it.outfit;
          var tmpTxt = " · " + (it.month || 1) + "월 " + fmt(it.tmax) + "°C " + (it.outfitName || "") +
            " → 지금 " + fmt(row[0]) + "°C " + OUTFIT_NAME[row[3]] + (same ? " (그대로)" : " (달라짐)");
          if (it.week && it.week !== data.week) tmpTxt += " · 저장한 판 " + it.week + ", 지금 " + data.week + "판";
          cmp.appendChild(make("span", "wtmp", tmpTxt));
        }
        li.appendChild(cmp);
        var del = make("button", "watchdel", "빼기");
        del.type = "button";
        del.setAttribute("data-watch-remove", it.slug);
        del.setAttribute("aria-label", it.name + " 관심에서 빼기");
        li.appendChild(del);
        el.watchList.appendChild(li);
      });
    }
    if (el.watchIcs) {
      if (items.length) {
        el.watchIcs.hidden = false;
        el.watchIcs.href = W.icsHref(items, data.week, SITE_URL);
        el.watchIcs.download = "galdal-watchlist.ics";
      } else {
        el.watchIcs.hidden = true;
        el.watchIcs.setAttribute("href", "#");
      }
    }
    updateWatchButtons();
  }

  function toggleWatch(slug) {
    if (!W) return;
    var c = bySlug(slug);
    if (!c) return;
    if (W.has(slug)) {
      W.remove(slug);
      renderWatch();
      setWatchMsg("‘" + c.name + "’을(를) 관심 나라에서 뺐습니다.");
      return;
    }
    var res = W.add(watchItemFor(c, state.month));
    if (res.ok) {
      renderWatch();
      setWatchMsg("‘" + c.name + "’을(를) 관심 나라에 담았습니다. (" + res.list.length + "/" + MAX_WATCH + ") 다시 열 때 순위와 기온을 견줘 보여 줍니다.");
    } else if (res.reason === "full") {
      setWatchMsg("관심 나라는 최대 " + MAX_WATCH + "곳까지 담을 수 있습니다. 하나를 빼고 담아 주세요.");
    }
  }

  // ---------- 그리기 ----------

  function render() {
    var list = filtered();
    var m = state.month - 1;
    var name = OUTFIT_NAME[state.outfit];
    var sameMonth = data.countries.filter(function (c) { return c.months[m][3] === state.outfit; });

    if (el.doll) {
      el.doll.setAttribute("data-outfit", state.outfit);
      el.doll.setAttribute("aria-label", state.month + "월 " + name + " 차림 종이 인형");
    }
    if (el.dollCaption) el.dollCaption.textContent = state.month + "월 · " + name + " 차림";
    if (el.dollNote) el.dollNote.textContent = "44곳 중 " + sameMonth.length + "곳이 이 차림입니다";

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
    if (el.cheap) el.cheap.checked = state.cheap;

    if (el.title) {
      el.title.textContent = state.month + "월 · " + name + " " + list.length + "곳" + (state.dry ? " · 비 오는 날 10일 이하" : "") + (state.cheap ? " · 물가가 한국보다 싼 곳" : "");
    }
    if (el.note) {
      var base = "낮 최고기온 평균이 " + OUTFIT_RANGE[state.outfit] + "인 나라입니다.";
      var dryCount = sameMonth.filter(function (c) { return c.months[m][2] <= 10; }).length;
      var cheapCount = sameMonth.filter(isCheap).length;
      if (state.dry) {
        base += " " + state.month + "월 " + name + "인 " + sameMonth.length + "곳 가운데 비 오는 날이 10일 이하인 곳만 골랐습니다.";
      } else {
        base += " 비 오는 날 10일 이하만 보면 " + dryCount + "곳입니다.";
      }
      if (state.cheap) {
        base += " 물가가 한국보다 싼 곳(세계은행 가격 수준, 한국 " + fmt(data.koreaPrice) + ")만 골랐습니다.";
      } else {
        base += " 물가가 한국보다 싼 곳만 보면 " + cheapCount + "곳입니다.";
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

    renderInvert();
    updateWatchButtons();

    try {
      var q = "?outfit=" + encodeURIComponent(state.outfit) + "&month=" + state.month + (state.dry ? "&dry=1" : "") + (state.cheap ? "&cheap=1" : "");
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
    if (el.cheap) {
      el.cheap.addEventListener("change", function () {
        state.cheap = el.cheap.checked;
        render();
      });
    }
    document.addEventListener("click", function (ev) {
      var target = ev.target;
      if (!target || !target.closest) return;
      var wb = target.closest(".watchbtn[data-watch-slug]");
      if (wb) {
        ev.preventDefault();
        toggleWatch(wb.getAttribute("data-watch-slug"));
        return;
      }
      var del = target.closest("[data-watch-remove]");
      if (del) {
        ev.preventDefault();
        var slug = del.getAttribute("data-watch-remove");
        if (W) {
          W.remove(slug);
          renderWatch();
          var c = bySlug(slug);
          setWatchMsg(c ? "‘" + c.name + "’을(를) 관심 나라에서 뺐습니다." : "관심 나라에서 뺐습니다.");
        }
      }
    });
  }

  // ---------- 지금 기온 (4초 제한, 로딩·실패 안내) ----------

  function failLive(reason) {
    liveState = "failed";
    if (el.liveStatus) el.liveStatus.hidden = true;
    if (el.liveFail) {
      el.liveFail.hidden = false;
      el.liveFail.textContent = "지금 기온을 불러오지 못해 평년 기온만 보여 드립니다. " +
        (reason === "timeout" ? "(4초 안에 응답이 없었습니다)" : "(연결이 끊어졌거나 응답 오류)");
    }
    render();
  }

  function loadLive() {
    if (!window.fetch || !data.countries.length) {
      failLive("network");
      return;
    }
    liveState = "loading";
    if (el.liveStatus) {
      el.liveStatus.hidden = false;
      el.liveStatus.textContent = "현재 기온을 불러오는 중…";
    }
    if (el.liveFail) el.liveFail.hidden = true;

    var lat = data.countries.map(function (c) { return c.lat; }).join(",");
    var lon = data.countries.map(function (c) { return c.lon; }).join(",");
    var url = "https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon +
      "&current=temperature_2m,weather_code&timezone=auto";

    var controller = null;
    var timedOut = false;
    try {
      controller = new AbortController();
    } catch (err) {
      controller = null;
    }
    var timer = window.setTimeout(function () {
      timedOut = true;
      if (controller) {
        try { controller.abort(); } catch (err) { /* 이미 끝났으면 무시 */ }
      }
      if (liveState === "loading") failLive("timeout");
    }, LIVE_TIMEOUT_MS);

    var opts = { mode: "cors" };
    if (controller) opts.signal = controller.signal;

    fetch(url, opts)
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
          if (el.liveStatus) el.liveStatus.hidden = true;
          if (el.liveFail) el.liveFail.hidden = true;
          render();
        } else {
          failLive("network");
        }
      })
      .catch(function () {
        window.clearTimeout(timer);
        if (liveState !== "failed") failLive(timedOut ? "timeout" : "network");
      });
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
  renderWatch();
  loadLive();
})();
