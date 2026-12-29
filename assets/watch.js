(function () {
  "use strict";

  var KEY = "galdal.watch.v1";
  var MAX = 5;
  var memory = [];

  function valid(x) {
    return x && typeof x.slug === "string" && typeof x.name === "string" && typeof x.rank === "number";
  }

  function load() {
    var raw = null;
    try { raw = window.localStorage.getItem(KEY); } catch (err) { raw = null; }
    if (raw === null) return memory.slice();
    try {
      var arr = JSON.parse(raw);
      return Array.isArray(arr) ? arr.filter(valid) : [];
    } catch (err) {
      return [];
    }
  }

  function save(list) {
    memory = list.slice();
    try { window.localStorage.setItem(KEY, JSON.stringify(list)); return true; } catch (err) { return false; }
  }

  function has(slug) {
    return load().some(function (i) { return i.slug === slug; });
  }

  function add(item) {
    var list = load();
    if (list.some(function (i) { return i.slug === item.slug; })) return { ok: true, list: list, reason: "already" };
    if (list.length >= MAX) return { ok: false, list: list, reason: "full" };
    list.push(item);
    save(list);
    return { ok: true, list: list, reason: "added" };
  }

  function remove(slug) {
    var list = load().filter(function (i) { return i.slug !== slug; });
    save(list);
    return list;
  }

  function pad(n) { return (n < 10 ? "0" : "") + n; }

  // 다음 월요일 08시(한국 시간)를 UTC Date로 돌려준다. 월요일 08시가 지났으면 다음 주 월요일.
  function nextMondayKst(now) {
    var t = now || new Date();
    var k = new Date(t.getTime() + 9 * 3600 * 1000);
    var day = k.getUTCDay(); // 0 일요일 .. 6 토요일
    var add = (1 - day + 7) % 7;
    if (add === 0 && k.getUTCHours() >= 8) add = 7;
    var targetK = Date.UTC(k.getUTCFullYear(), k.getUTCMonth(), k.getUTCDate() + add, 8, 0, 0);
    return new Date(targetK - 9 * 3600 * 1000);
  }

  function icsDate(d) {
    return d.getUTCFullYear() + pad(d.getUTCMonth() + 1) + pad(d.getUTCDate()) +
      "T" + pad(d.getUTCHours()) + pad(d.getUTCMinutes()) + "00Z";
  }

  function icsEscape(s) {
    return String(s).replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
  }

  function icsHref(items, week, baseUrl, now) {
    var t = now || new Date();
    var start = nextMondayKst(t);
    var end = new Date(start.getTime() + 30 * 60 * 1000);
    var names = items.map(function (i) { return i.name + "(" + i.rank + "위)"; }).join(", ");
    var desc = "관심 나라 " + items.length + "곳: " + names + " · 갈 달 " + baseUrl +
      " · 측정 주 " + week + " · 출처: GenRank.com";
    var lines = [
      "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//galdal//watchlist//KO", "CALSCALE:GREGORIAN",
      "BEGIN:VEVENT",
      "UID:galdal-watch-" + icsDate(start) + "-" + items.length + "@kim006z.github.io",
      "DTSTAMP:" + icsDate(t),
      "DTSTART:" + icsDate(start),
      "DTEND:" + icsDate(end),
      "SUMMARY:" + icsEscape("갈 달 관심 나라 순위 확인 (" + items.length + "곳)"),
      "DESCRIPTION:" + icsEscape(desc),
      "URL:" + baseUrl,
      "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:PT0M",
      "DESCRIPTION:" + icsEscape("갈 달 관심 나라 순위 확인"), "END:VALARM",
      "END:VEVENT", "END:VCALENDAR", ""
    ];
    return "data:text/calendar;charset=utf-8," + encodeURIComponent(lines.join("\r\n"));
  }

  window.GaldalWatch = {
    KEY: KEY, MAX: MAX,
    list: load, has: has, add: add, remove: remove,
    icsHref: icsHref, nextMondayKst: nextMondayKst
  };
})();
