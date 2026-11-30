(() => {
  "use strict";
  const T = {
    en: {
      title: "Hokkaido in pixels",
      lead: "GSI elevation data for all of Hokkaido, averaged into big pixels and painted with 16 colours. Slide to sharpen the pixels until the real relief appears.",
      sizeLabel: "Pixel size",
      tick: (km) => (km ? `${km} km` : "relief"),
      readout: (L, base) => L.km
        ? `1 pixel = <b>${L.km} km × ${L.km} km</b> · ${L.cols} × ${L.rows} pixels`
        : `Shaded relief, about <b>${base} m</b> per pixel · ${L.cols} × ${L.rows} pixels`,
      peak: (m) => `Highest pixel: <b>${m.toLocaleString("en")} m</b> (the real top of Hokkaido, Asahidake, is 2,291 m)`,
      labels: "Show names",
      legendTitle: "Colours (mean elevation)",
      sea: "Sea",
      range: (a, b) => (b == null ? `${a.toLocaleString("en")} m +` : `${a.toLocaleString("en")}–${b.toLocaleString("en")} m`),
      notesTitle: "Notes",
      note1: "Each pixel shows the mean elevation of the land inside it, so the higher a peak is, the lower it looks. A pixel counts as land when at least half of it is land.",
      note2: "The area is Hokkaido and the islands around it within the frame. Land outside Hokkaido that the frame catches is left out.",
      note3: "Source: Geospatial Information Authority of Japan (GSI), elevation tiles (DEM10B). Colours are original.",
      code: "Code and method",
      lang: "日本語",
    },
    ja: {
      title: "ピクセルの北海道",
      lead: "国土地理院の標高データで北海道全体を大きなピクセルに粗くし、16色で塗りました。スライダーを動かすと、ピクセルが細かくなり、本物の地形が現れます。",
      sizeLabel: "ピクセルの大きさ",
      tick: (km) => (km ? `${km}km` : "陰影図"),
      readout: (L, base) => L.km
        ? `1ピクセル = <b>${L.km}km × ${L.km}km</b>・${L.cols} × ${L.rows} ピクセル`
        : `陰影図、1ピクセル約<b>${base}m</b>・${L.cols} × ${L.rows} ピクセル`,
      peak: (m) => `最も高いピクセル：<b>${m.toLocaleString("ja")}m</b>（北海道の最高峰、旭岳の山頂は2,291m）`,
      labels: "名前を表示",
      legendTitle: "色（標高の平均）",
      sea: "海",
      range: (a, b) => (b == null ? `${a.toLocaleString("ja")}m 以上` : `${a.toLocaleString("ja")}〜${b.toLocaleString("ja")}m`),
      notesTitle: "注記",
      note1: "各ピクセルの色は、その範囲にある陸地の標高の平均で決めています。そのため、高い山頂ほど低く表示されます。範囲の半分以上が陸地のピクセルを陸としています。",
      note2: "範囲は、枠内の北海道本島と周辺の島です。枠に入る北海道以外の陸地は除いています。",
      note3: "出典：国土地理院 標高タイル（DEM10B）。色は独自に決めています。",
      code: "ソースコードと処理の方法",
      lang: "English",
    },
  };
  const params = new URLSearchParams(location.search);
  const state = { lang: params.get("lang") === "ja" ? "ja" : "en", level: 0, labels: params.get("labels") !== "0" };
  const $ = (id) => document.getElementById(id);
  let meta;

  const mercY = (lat) => { const s = Math.sin(lat * Math.PI / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };
  const pos = (lon, lat) => {
    const b = meta.bounds;
    return [(lon - b.west) / (b.east - b.west) * 100, (mercY(lat) - mercY(b.north)) / (mercY(b.south) - mercY(b.north)) * 100];
  };

  function render() {
    const L = T[state.lang];
    document.documentElement.lang = state.lang;
    document.title = L.title;
    document.querySelectorAll("[data-i18n]").forEach((el) => { const v = L[el.dataset.i18n]; if (typeof v === "string") el.textContent = v; });
    $("lang").textContent = L.lang;
    const lv = meta.levels[state.level];
    const img = $("map");
    img.src = lv.file;
    img.classList.toggle("smooth", lv.km === 0);
    img.alt = state.lang === "ja" ? `ピクセルの北海道（${L.tick(lv.km)}）` : `Hokkaido as pixel art (${L.tick(lv.km)})`;
    $("level").value = state.level;
    $("level").setAttribute("aria-valuetext", L.tick(lv.km));
    $("ticks").innerHTML = meta.levels.map((l, i) => `<span class="${i === state.level ? "on" : ""}">${L.tick(l.km)}</span>`).join("");
    $("readout").innerHTML = L.readout(lv, meta.base_m);
    $("peak").innerHTML = L.peak(lv.max);
    const counts = lv.counts;
    $("legend").innerHTML = [`<li><span class="sw" style="background:#${meta.sea}"></span>${L.sea}</li>`]
      .concat(meta.classes.map((c, i) => `<li class="${counts && !counts[i + 1] ? "off" : ""}"><span class="sw" style="background:#${c.color}"></span>${L.range(c.min, c.max)}</li>`)).join("");
    $("labels").innerHTML = meta.places.map((p) => {
      const [x, y] = pos(p.lon, p.lat);
      const left = x > 80 || p.en === "Asahikawa";
      return `<div class="place ${p.type}${left ? " left" : ""}" style="left:${x}%;top:${y}%"><span class="mk"></span><span class="tx">${state.lang === "ja" ? p.ja : p.en}</span></div>`;
    }).join("");
    $("labels").classList.toggle("hidden", !state.labels);
    $("showLabels").checked = state.labels;
  }

  async function init() {
    meta = await (await fetch("data/meta.json")).json();
    const lv = parseInt(params.get("level"), 10);
    if (Number.isFinite(lv)) state.level = Math.min(Math.max(lv, 0), meta.levels.length - 1);
    $("level").max = meta.levels.length - 1;
    meta.levels.forEach((l) => { const im = new Image(); im.src = l.file; });
    render();
    $("level").addEventListener("input", (e) => { state.level = +e.target.value; render(); });
    $("showLabels").addEventListener("change", (e) => { state.labels = e.target.checked; render(); });
    $("lang").addEventListener("click", () => { state.lang = state.lang === "en" ? "ja" : "en"; render(); });
  }
  init().catch((e) => console.error(e));
})();
