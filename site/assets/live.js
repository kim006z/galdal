(function () {
  "use strict";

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

  var WEATHER = {
    0: "맑음", 1: "대체로 맑음", 2: "대체로 맑음", 3: "흐림", 45: "안개", 48: "안개",
    51: "이슬비", 53: "이슬비", 55: "이슬비", 56: "이슬비", 57: "이슬비",
    61: "비", 63: "비", 65: "비", 66: "비", 67: "비",
    71: "눈", 73: "눈", 75: "눈", 77: "눈",
    80: "소나기", 81: "소나기", 82: "소나기", 85: "소낙눈", 86: "소낙눈",
    95: "뇌우", 96: "뇌우", 99: "뇌우"
  };

  var lat = slugs.map(function (s) { return coords[s][0]; }).join(",");
  var lon = slugs.map(function (s) { return coords[s][1]; }).join(",");
  var url = "https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon +
    "&current=temperature_2m,weather_code&timezone=auto";

  function fail() {
    var rows = document.querySelector(".clist");
    var note = document.querySelector(".livefail");
    if (!note && rows) {
      note = document.createElement("p");
      note.className = "livefail";
      rows.parentNode.insertBefore(note, rows.nextSibling);
    }
    if (note) note.textContent = "지금 기온을 불러오지 못해 평년 기온만 보여 드립니다.";
  }

  var done = false;
  var timer = window.setTimeout(function () { if (!done) fail(); }, 8000);
  fetch(url, { mode: "cors" })
    .then(function (res) {
      if (!res.ok) throw new Error("bad status");
      return res.json();
    })
    .then(function (json) {
      done = true;
      window.clearTimeout(timer);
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
      if (!shown) fail();
    })
    .catch(function () {
      done = true;
      window.clearTimeout(timer);
      fail();
    });
})();
