(function () {
  "use strict";

  var LIVE_TIMEOUT_MS = 4000;

  var WEATHER = {
    0: "맑음", 1: "대체로 맑음", 2: "대체로 맑음", 3: "흐림", 45: "안개", 48: "안개",
    51: "이슬비", 53: "이슬비", 55: "이슬비", 56: "이슬비", 57: "이슬비",
    61: "비", 63: "비", 65: "비", 66: "비", 67: "비",
    71: "눈", 73: "눈", 75: "눈", 77: "눈",
    80: "소나기", 81: "소나기", 82: "소나기", 85: "소낙눈", 86: "소낙눈",
    95: "뇌우", 96: "뇌우", 99: "뇌우"
  };

  // ---------- 나라 쪽 관심 담기 단추 ----------

  function bindWatch() {
    var rawWatch = document.getElementById("watchData");
    var btn = document.getElementById("watchCountry");
    var status = document.getElementById("watchStatus");
    var W = window.GaldalWatch;
    if (!rawWatch || !btn || !W) return;

    var item;
    try { item = JSON.parse(rawWatch.textContent); } catch (err) { return; }

    function draw(message) {
      var on = W.has(item.slug);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.textContent = on ? "관심 담김" : "관심 담기";
      if (status) {
        if (message !== undefined) status.textContent = message;
        else if (on) status.textContent = "관심 나라에 담았습니다 (" + W.list().length + "/" + W.MAX + "). 처음 화면의 ‘내 관심 나라 추적함’에서 다시 열 때 순위와 기온을 견줘 봅니다.";
        else status.textContent = "관심 나라에 담으면 다음에 열 때 이 나라의 순위와 기온을 견줘 보여 줍니다.";
      }
    }

    btn.addEventListener("click", function (ev) {
      ev.preventDefault();
      if (W.has(item.slug)) {
        W.remove(item.slug);
        draw("관심 나라에서 뺐습니다.");
        return;
      }
      var saved = {
        slug: item.slug, name: item.name, city: item.city, rank: item.rank, week: item.week,
        month: item.month, tmax: item.tmax, outfit: item.outfit, outfitName: item.outfitName,
        savedAt: new Date().toISOString()
      };
      var res = W.add(saved);
      if (res.ok) draw();
      else if (res.reason === "full") draw("관심 나라는 최대 " + W.MAX + "곳까지 담을 수 있습니다. 처음 화면에서 하나를 빼고 담아 주세요.");
    });
    draw();
  }

  bindWatch();

  // ---------- 지금 기온 ----------

  var raw = document.getElementById("liveData");
  if (!raw || !window.fetch) return;

  var coords;
  try {
    coords = JSON.parse(raw.textContent);
  } catch (err) {
    return;
  }

  var slugs = Object.keys(coords);
  if (!slugs.length) return;

  var statusEl = document.getElementById("liveStatus");
  var failEl = document.getElementById("liveFail");
  var nowHere = document.getElementById("nowHere");

  if (statusEl) {
    statusEl.hidden = false;
    statusEl.textContent = "현재 기온을 불러오는 중…";
  }
  if (nowHere) nowHere.textContent = "현재 기온을 불러오는 중…";

  var lat = slugs.map(function (s) { return coords[s][0]; }).join(",");
  var lon = slugs.map(function (s) { return coords[s][1]; }).join(",");
  var url = "https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon +
    "&current=temperature_2m,weather_code&timezone=auto";

  var done = false;

  function fail(reason) {
    if (done) return;
    done = true;
    if (statusEl) statusEl.hidden = true;
    var note = failEl;
    if (!note) {
      var rows = document.querySelector(".clist");
      if (!rows) return;
      note = document.createElement("p");
      note.className = "livefail";
      note.id = "liveFail";
      rows.parentNode.insertBefore(note, rows.nextSibling);
    }
    note.hidden = false;
    note.textContent = "지금 기온을 불러오지 못해 평년 기온만 보여 드립니다. " +
      (reason === "timeout" ? "(4초 안에 응답이 없었습니다)" : "(연결이 끊어졌거나 응답 오류)");
    if (nowHere) nowHere.textContent = "지금 기온을 불러오지 못해 평년 기온만 보여 드립니다.";
  }

  var controller = null;
  var timedOut = false;
  try { controller = new AbortController(); } catch (err) { controller = null; }
  var timer = window.setTimeout(function () {
    timedOut = true;
    if (controller) { try { controller.abort(); } catch (err) { /* 무시 */ } }
    fail("timeout");
  }, LIVE_TIMEOUT_MS);

  var opts = { mode: "cors" };
  if (controller) opts.signal = controller.signal;

  fetch(url, opts)
    .then(function (res) {
      if (!res.ok) throw new Error("bad status");
      return res.json();
    })
    .then(function (json) {
      if (done) return;
      done = true;
      window.clearTimeout(timer);
      if (statusEl) statusEl.hidden = true;
      var arr = Array.isArray(json) ? json : [json];
      var shown = 0;
      arr.forEach(function (item, i) {
        var slug = slugs[i];
        if (!slug || !item || !item.current || typeof item.current.temperature_2m !== "number") return;
        var temp = item.current.temperature_2m;
        var code = item.current.weather_code;
        var word = WEATHER[code] || "";
        var offset = typeof item.utc_offset_seconds === "number" ? item.utc_offset_seconds : 0;
        var local = new Date(Date.now() + offset * 1000).toISOString().slice(11, 16);
        var text = "지금 " + Math.round(temp) + "°" + (word ? " " + word : "");
        var nodes = document.querySelectorAll('.crow[data-slug="' + slug.replace(/"/g, '\\"') + '"] .now');
        Array.prototype.forEach.call(nodes, function (n) {
          n.textContent = text;
          n.title = "현지 " + local + " · Open-Meteo";
        });
        var here = document.getElementById("nowHere");
        if (here) {
          here.textContent = "지금 " + temp.toFixed(1) + "°C" + (word ? " " + word : "") + " (현지 " + local + "). ";
        }
        shown += 1;
      });
      if (!shown) fail("network");
    })
    .catch(function () {
      window.clearTimeout(timer);
      fail(timedOut ? "timeout" : "network");
    });
})();
