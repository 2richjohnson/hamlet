/* Illustrations for HAMLET mockup 2: radios, the Pi, laptops, phones, and the diagrams built from them.
   Each ART[screen] returns an <svg> string. The drawing style matches the design-notes diagrams. */
(function () {
  var C = { bg: "#121418", panel: "#1b1f25", line: "#3b424c", edge: "#4a525d", text: "#e9e4da", dim: "#8d96a1",
            lcd: "#ffb547", phos: "#7ee2a8", cyan: "#67d3e0", rust: "#e0673a", ok: "#7ee2a8" };
  var MONO = "ui-monospace,'JetBrains Mono','DejaVu Sans Mono',monospace";
  function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;"); }
  function T(x, y, s, o) {
    o = o || {};
    return `<text x="${x}" y="${y}" font-size="${o.size || 11}" fill="${o.fill || C.text}" text-anchor="${o.anchor || "start"}" font-weight="${o.weight || 400}" font-family="${MONO}">${esc(s)}</text>`;
  }
  function wrap(w, h, body, label) {
    return `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(label)}" xmlns="http://www.w3.org/2000/svg">
      <rect width="${w}" height="${h}" rx="12" fill="${C.bg}"/>
      <path d="M0 0" fill="none"/>${body}</svg>`;
  }
  function g(x, y, s, body) { return `<g transform="translate(${x} ${y}) scale(${s})">${body}</g>`; }
  function cap(x, y, title, sub, anchor) {
    return T(x, y, title, { size: 12, weight: 700, anchor: anchor || "middle" }) + (sub ? T(x, y + 15, sub, { size: 10, fill: C.dim, anchor: anchor || "middle" }) : "");
  }

  // handheld: 64 x 150
  function HT(lines) {
    var keys = "";
    for (var r = 0; r < 4; r++) for (var k = 0; k < 3; k++)
      keys += `<rect x="${9 + k * 16}" y="${88 + r * 12}" width="13" height="8" rx="2" fill="#14171b" stroke="#3a414b"/>`;
    return `<rect x="10" y="0" width="9" height="36" rx="4.5" fill="#2a2f37" stroke="${C.edge}"/>
      <rect x="-4" y="58" width="5" height="22" rx="2" fill="#2a2f37"/>
      <rect x="0" y="30" width="64" height="120" rx="11" fill="#23272d" stroke="${C.edge}" stroke-width="1.5"/>
      <rect x="6" y="39" width="52" height="41" rx="3" fill="#2a2105" stroke="#4a3a10"/>
      ${lines.map(function (l, i) { return T(10, 49 + i * 8.6, l, { size: 6.6, fill: i % 2 ? "#ffd796" : C.lcd }); }).join("")}
      ${keys}`;
  }
  // HF transceiver: 300 x 118
  function RIG(freq, mode) {
    var btn = "";
    for (var i = 0; i < 6; i++) btn += `<rect x="${40 + i * 25}" y="84" width="21" height="9" rx="2" fill="#2a2f37" stroke="${C.edge}"/>`;
    return `<rect width="300" height="118" rx="9" fill="#23272d" stroke="${C.edge}" stroke-width="1.5"/>
      <rect x="8" y="8" width="284" height="102" rx="6" fill="#181b20"/>
      <circle cx="22" cy="30" r="8" fill="#2a2f37" stroke="${C.edge}"/><circle cx="22" cy="58" r="8" fill="#2a2f37" stroke="${C.edge}"/>
      <rect x="40" y="17" width="150" height="58" rx="3" fill="#072a3a" stroke="#1f5a72"/>
      ${T(46, 28, "VFO-A", { size: 7, fill: C.cyan })}${T(184, 28, mode, { size: 7, fill: C.cyan, anchor: "end" })}
      ${T(46, 56, freq, { size: 23, fill: "#8fe3ff", weight: 700 })}
      <rect x="46" y="63" width="90" height="4" rx="2" fill="#0d3d50"/><rect x="46" y="63" width="52" height="4" rx="2" fill="#2b9bc2"/>
      ${btn}
      <circle cx="245" cy="54" r="33" fill="#2a2f37" stroke="${C.edge}" stroke-width="1.5"/><circle cx="245" cy="54" r="26" fill="#1f2328"/>
      <circle cx="257" cy="41" r="3.2" fill="#3b424c"/>
      <circle cx="282" cy="16" r="2.4" fill="${C.phos}"/>`;
  }
  // Raspberry Pi: 130 x 84
  function PI() {
    var pins = "";
    for (var i = 0; i < 20; i++) pins += `<rect x="${10 + i * 4.6}" y="6" width="3" height="3" fill="#facc15"/><rect x="${10 + i * 4.6}" y="11" width="3" height="3" fill="#facc15"/>`;
    return `<rect width="130" height="84" rx="6" fill="#14532d" stroke="#22c55e" stroke-width="1.5"/>${pins}
      <rect x="40" y="30" width="28" height="24" rx="2" fill="#9ca3af"/><rect x="76" y="32" width="16" height="20" rx="1" fill="#0b0d10"/>
      <rect x="112" y="18" width="22" height="14" rx="2" fill="#cbd5e1"/><rect x="112" y="38" width="22" height="14" rx="2" fill="#cbd5e1"/>
      <rect x="112" y="58" width="22" height="16" rx="2" fill="#e2e8f0"/>${T(10, 75, "Raspberry Pi", { size: 8.5, fill: "#dcfce7", weight: 700 })}`;
  }
  // laptop: 200 x 140. body(x,y) draws into the 184x108 screen area at (8,8)
  function LAPTOP(title, inner) {
    return `<rect width="200" height="126" rx="7" fill="${C.panel}" stroke="${C.edge}" stroke-width="1.5"/>
      <rect x="8" y="8" width="184" height="110" rx="3" fill="#0b0d10"/>
      <rect x="8" y="8" width="184" height="13" rx="3" fill="#20252c"/>
      <circle cx="16" cy="14.5" r="2.2" fill="#4a525d"/><circle cx="23" cy="14.5" r="2.2" fill="#4a525d"/>${T(100, 17.5, title, { size: 7.5, fill: C.dim, anchor: "middle" })}
      ${inner}
      <path d="M-14 128H214L224 140H-24Z" fill="#2a2f37" stroke="${C.edge}"/>`;
  }
  function lines(x, y, arr, step, size) {
    return arr.map(function (l, i) {
      var o = typeof l === "string" ? { t: l } : l;
      return T(x, y + i * (step || 11), o.t, { size: size || 7.6, fill: o.c || C.phos, weight: o.b ? 700 : 400 });
    }).join("");
  }
  function waterfall(x, y, w, h, sigs) {
    var s = `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#06122a"/>`;
    for (var r = 0; r < h; r += 3) s += `<rect x="${x}" y="${y + r}" width="${w}" height="1.5" fill="#0b2150" opacity="${0.4 + 0.3 * Math.sin(r)}"/>`;
    sigs.forEach(function (q) { s += `<rect x="${x + q[0] * w}" y="${y + q[1] * h}" width="${q[2]}" height="${q[3] * h}" rx="1" fill="${q[4] || C.lcd}" opacity=".9"/>`; });
    return s;
  }
  // phone: 56 x 104
  function PHONE(arr) {
    return `<rect width="56" height="104" rx="9" fill="${C.panel}" stroke="${C.cyan}" stroke-width="1.3"/>
      <rect x="5" y="11" width="46" height="82" rx="3" fill="#0b0d10"/>
      ${arr.map(function (l, i) { return `<rect x="9" y="${26 + i * 15}" width="38" height="11" rx="2" fill="${i ? "#163b44" : "#1f5a72"}"/>` + T(12, 34 + i * 15, l, { size: 6.4, fill: C.text }); }).join("")}
      ${T(9, 21, "W4ERJ", { size: 6.6, fill: C.cyan, weight: 700 })}<rect x="20" y="96" width="16" height="3" rx="1.5" fill="#4a525d"/>`;
  }
  function ANT(x, y, h) {
    return `<path d="M${x} ${y}V${y - h}" stroke="#9aa3ad" stroke-width="3" stroke-linecap="round"/>
      <path d="M${x - 9} ${y - h + 16}L${x} ${y - h + 4}L${x + 9} ${y - h + 16}" stroke="#9aa3ad" stroke-width="1.6" fill="none"/>
      <circle class="ping p1" cx="${x}" cy="${y - h}" r="12" fill="none" stroke="${C.lcd}" stroke-width="1.4"/>
      <circle class="ping p2" cx="${x}" cy="${y - h}" r="12" fill="none" stroke="${C.lcd}" stroke-width="1.4"/>`;
  }
  function RF(x1, y1, x2, y2, lift) {
    var mx = (x1 + x2) / 2, my = Math.min(y1, y2) - (lift || 40);
    return `<path class="flow" d="M${x1} ${y1}Q${mx} ${my} ${x2} ${y2}" fill="none" stroke="${C.lcd}" stroke-width="2" stroke-dasharray="6 6"/>`;
  }
  function CABLE(x1, y1, x2, y2, label, col) {
    return `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${col || "#cbd5e1"}" stroke-width="2.5"/>` + (label ? T((x1 + x2) / 2, Math.min(y1, y2) - 6, label, { size: 8.5, fill: C.dim, anchor: "middle" }) : "");
  }
  function CABLE2(x1, y, x2, l1, l2) {   // a cable with a two-line label underneath
    return `<path d="M${x1} ${y}L${x2} ${y}" stroke="#cbd5e1" stroke-width="2.5"/>` +
      T((x1 + x2) / 2, y + 16, l1, { size: 8.5, fill: C.dim, anchor: "middle" }) + (l2 ? T((x1 + x2) / 2, y + 27, l2, { size: 8.5, fill: C.dim, anchor: "middle" }) : "");
  }
  function LAN(x1, y1, x2, y2, label) {
    return `<path class="flow" d="M${x1} ${y1}L${x2} ${y2}" stroke="${C.cyan}" stroke-width="2" stroke-dasharray="3 5"/>` + (label ? T((x1 + x2) / 2, Math.min(y1, y2) - 7, label, { size: 8.5, fill: C.dim, anchor: "middle" }) : "");
  }
  function box(x, y, w, h, col) { return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${C.panel}" stroke="${col || C.edge}" stroke-width="1.5"/>`; }

  function stationRow(withVisitor) {   // radio -> USB -> Pi -> LAN -> phone
    var ox = withVisitor ? 0 : -60, s = "";
    s += ANT(300 + ox, 122, 74);
    s += `<path d="M${300 + ox} 122V128" stroke="#7a6a55" stroke-width="3"/>`;
    s += g(206 + ox, 128, 0.64, RIG("14.105.00", "LSB"));
    s += CABLE(398 + ox, 164, 432 + ox, 164, "USB");
    s += g(432 + ox, 130, 0.82, PI());
    s += LAN(546 + ox, 150, 566 + ox, 150, "Wi-Fi");
    s += g(568 + ox, 104, 0.92, PHONE(["Inbox (1)", "Heard map", "Monitor", "Radios"]));
    s += cap(302 + ox, 228, "Your radio", "FT-991A, an HT, a TNC");
    s += cap(485 + ox, 228, "HAMLET", "on a Pi or a PC");
    s += cap(594 + ox, 228, "You", "console");
    return s;
  }

  var ART = {};

  ART.homeOld = function () {
    var s = g(42, 40, 0.98, HT(["To:W4ERJ-10", "?", "W4ERJ hamlet,", "1=News 2=Stn"]));
    s += RF(76, 44, 288, 52, 34);
    s += cap(74, 228, "A visitor", "any APRS radio");
    s += T(178, 22, "RF · no internet", { size: 9, fill: C.lcd, anchor: "middle" });
    s += stationRow(true);
    return wrap(640, 256, s, "A visitor's handheld reaches your radio over the air; HAMLET runs on a Pi and you watch from your phone");
  };

  ART.what = function () {
    var s = "";
    s += box(236, 96, 168, 88, C.lcd);
    s += T(320, 128, "YOUR HAMLET", { size: 13, weight: 700, fill: C.lcd, anchor: "middle" });
    s += T(320, 146, "site.txt · inbox", { size: 9.5, fill: C.dim, anchor: "middle" });
    s += T(320, 163, "written once", { size: 9.5, fill: C.dim, anchor: "middle" });
    // four visitors
    s += g(70, 18, 0.62, HT(["W4ERJ hamlet", "1=News 2=Stn", "3=HAMLET", "MSG/? any"]));
    s += cap(90, 132, "APRS", "a 67-char card");
    s += RF(118, 50, 236, 112, 10);
    s += g(456, 26, 0.6, LAPTOP("JS8Call", waterfall(8, 21, 184, 26, [[.2, .1, 6, .8], [.55, .2, 8, .7, C.cyan], [.78, .05, 5, .9]]) +
      lines(14, 60, ["W4ERJ MENU", { t: "W4ERJ: 1=NEWS 2=STATION", c: C.lcd }, "W4ERJ 3"], 11)));
    s += cap(516, 132, "JS8", "short lines, slow HF");
    s += RF(456, 60, 404, 112, 10);
    s += g(40, 176, 0.56, LAPTOP("terminal", lines(14, 34, ["cmd: C W4ERJ-7", { t: "*** CONNECTED", c: C.lcd }, " 1 Station news", " 2 About the station", " 3 What is HAMLET?", "W4ERJ-7>"], 11.5)));
    s += cap(96, 274, "Packet", "a numbered menu", "middle");
    s += RF(152, 186, 236, 160, 6);
    s += g(456, 176, 0.56, LAPTOP("VarAC", lines(14, 34, [{ t: "Welcome to W4ERJ's hamlet", c: C.text }, { t: "in Johnston, South Carolina.", c: C.text }, "1 Station news", "2 About the station", "3 What is HAMLET?", { t: "> MSG heard you fine", c: C.lcd }], 11.5)));
    s += cap(512, 274, "VARA", "the full page");
    s += RF(456, 186, 404, 160, 6);
    return wrap(640, 292, s, "One hamlet served to four modes: APRS cards, JS8 lines, packet menus and full VARA pages");
  };

  ART.rules = function () {
    var x0 = 40, kHz = 560 / 75; function X(mhz) { return x0 + (mhz - 7.050) * 1000 * kHz; }
    var s = T(24, 30, "40 METRES · 7.050–7.125 MHz", { size: 11, weight: 700, fill: C.dim });
    s += `<path d="M${x0} 120H600" stroke="${C.edge}" stroke-width="2"/>`;
    for (var f = 7.050; f <= 7.1251; f += 0.005) {
      var big = Math.round(f * 1000) % 25 === 0;
      s += `<path d="M${X(f)} 120V${big ? 128 : 124}" stroke="${C.edge}" stroke-width="${big ? 2 : 1}"/>`;
      if (big) s += T(X(f), 142, f.toFixed(3), { size: 9.5, fill: C.dim, anchor: "middle" });
    }
    // auto-control segment
    s += `<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="3" height="6" fill="${C.lcd}" opacity=".35"/></pattern></defs>`;
    s += `<rect x="${X(7.100)}" y="62" width="${X(7.105) - X(7.100)}" height="58" fill="url(#hatch)" stroke="${C.lcd}" stroke-width="1.2"/>`;
    s += T(X(7.100) - 6, 56, "automatic-control segment", { size: 9.5, fill: C.lcd, anchor: "end" });
    s += T(X(7.100) - 6, 69, "7.100–7.105 · §97.221(b)", { size: 9.5, fill: C.lcd, anchor: "end" });
    // JS8 and VARA signals
    s += `<rect x="${X(7.0795)}" y="86" width="${X(7.0815) - X(7.0795)}" height="34" rx="2" fill="${C.cyan}" opacity=".85"/>`;
    s += T(X(7.0805), 80, "JS8 · 7.078 dial", { size: 9.5, fill: C.cyan, anchor: "middle" });
    s += `<rect x="${X(7.1062)}" y="80" width="${Math.max(4, X(7.1068) - X(7.1062))}" height="40" rx="2" fill="${C.rust}"/>`;
    s += T(X(7.1065) + 8, 92, "VARA 500 Hz", { size: 9.5, fill: C.rust });
    s += T(X(7.1065) + 8, 105, "7.105 dial", { size: 9.5, fill: C.rust });
    // rules
    s += `<circle cx="34" cy="176" r="6" fill="${C.ok}"/>` + T(48, 180, "Answering a call: OK unattended at 500 Hz or narrower (§97.221(c))", { size: 10.5 });
    s += `<circle cx="34" cy="202" r="6" fill="${C.lcd}"/>` + T(48, 206, "Unprompted (CQ, beacon, @ALLCALL): in the segment, or with you there", { size: 10.5 });
    s += `<circle cx="34" cy="228" r="6" fill="${C.rust}"/>` + T(48, 232, "Station ID: CW every 9 minutes in long sessions, and after each CQ", { size: 10.5 });
    return wrap(640, 252, s, "Band chart of 40 metres showing the automatic-control segment, JS8 and VARA, with HAMLET's transmit rules");
  };

  ART.looks = null;

  ART["v-aprs"] = function () {
    var s = g(60, 16, 1.38, HT(["To:W4ERJ-10", "?", "W4ERJ-10:", "1=News 2=Stn"]));
    s += cap(104, 244, "Your HT", "APRS message screen");
    function bubble(x, y, w, me, l1, l2) {
      return `<rect x="${x}" y="${y}" width="${w}" height="${l2 ? 40 : 26}" rx="8" fill="${me ? "#3a2a0c" : C.panel}" stroke="${me ? C.lcd : C.edge}"/>` +
        T(x + 12, y + 17, l1, { size: 10.5, fill: me ? C.lcd : C.text }) + (l2 ? T(x + 12, y + 31, l2, { size: 10.5, fill: C.text }) : "");
    }
    s += bubble(400, 22, 170, true, "you → W4ERJ-10:  ?");
    s += bubble(210, 58, 360, false, "W4ERJ hamlet, Johnston SC:", "1=News 2=Station 3=HAMLET. MSG/? any");
    s += bubble(400, 110, 170, true, "you → W4ERJ-10:  1");
    s += bubble(210, 146, 360, false, "NEWS: Hamlet testing on APRS,", "145.010 pkt & Net 105. 0=Menu");
    s += T(390, 214, "144.390 MHz · each reply is one acked message", { size: 9.5, fill: C.dim, anchor: "middle" });
    return wrap(640, 270, s, "An APRS handheld sends a question mark to W4ERJ-10 and gets the menu back as messages");
  };

  function hfVisit(freq, mode, title, inner, foot, label) {
    var s = ANT(170, 70, 50);
    s += g(30, 72, 0.9, RIG(freq, mode));
    s += cap(165, 200, "Your radio", foot);
    s += CABLE2(300, 126, 372, "USB", "audio + CAT");
    s += g(380, 34, 1.14, LAPTOP(title, inner));
    s += cap(494, 222, title, "on your PC");
    return wrap(640, 240, s, label);
  }
  ART["v-pkt"] = function () {
    return hfVisit("14.105.00", "LSB", "terminal", lines(14, 34, ["cmd: C W4ERJ-7", { t: "*** CONNECTED to W4ERJ-7", c: C.lcd }, " 1 Station news", " 2 About the station", " 3 What is HAMLET?", "W4ERJ-7> 1", "Hamlet on the air for testing..."], 11.2),
      "Net 105 · 300 baud", "Your radio on 14.105 connected to a packet terminal showing W4ERJ-7's menu");
  };
  ART["v-js8"] = function () {
    return hfVisit("7.078.00", "DATA-U", "JS8Call", waterfall(8, 21, 184, 34, [[.18, .1, 6, .8], [.46, .25, 7, .7, C.cyan], [.74, .05, 5, .9]]) +
      lines(14, 68, ["YOU: W4ERJ MENU", { t: "W4ERJ: YOU W4ERJ HAMLET, JOHNSTON", c: C.lcd }, { t: "  SC: 1=NEWS 2=STATION 3=HAMLET", c: C.lcd }, "YOU: W4ERJ 1"], 11),
      "DATA-USB · 3 kHz filter", "Your radio on 7.078 and JS8Call asking W4ERJ for its menu");
  };
  ART["v-vara"] = function () {
    return hfVisit("7.105.00", "DATA-U", "VarAC", lines(14, 34, [{ t: "*** connected W4ERJ · 500 Hz", c: C.dim }, { t: "Welcome to W4ERJ's hamlet in", c: C.text }, { t: "Johnston, South Carolina (EM93).", c: C.text }, "1 Station news  2 About", "3 What is HAMLET?", { t: "> MSG heard you fine on 40, 73", c: C.lcd }, "Stored for W4ERJ. Tnx!"], 11.2),
      "DATA-USB · VARA 500", "Your radio on 7.105 and VarAC connected to W4ERJ's hamlet");
  };

  ART["v-psk"] = function () {
    return hfVisit("7.070.00", "DATA-U", "fldigi · BPSK31", waterfall(8, 21, 184, 30, [[.12, .02, 3, .7], [.43, .02, 3, .95, C.lcd], [.7, .02, 3, .6]]) +
      lines(14, 64, ["W4ERJ DE K1ABC MENU K", { t: "K1ABC DE W4ERJ", c: C.lcd }, { t: "1 NEWS 2 ABOUT 3 HAMLET?", c: C.lcd }, { t: "K1ABC DE W4ERJ K", c: C.lcd }], 11),
      "DATA-USB · cursor at 1500 Hz", "Your radio on 7.070 and fldigi calling W4ERJ's hamlet in PSK31");
  };

  ART["r-win"] = function () {
    var s = g(36, 30, 1.2, LAPTOP("HAMLET setup", lines(14, 36, [{ t: "Set up your station", c: C.text, b: 1 }, "1 Radio      FT-991A        ✓", "2 Sound      USB Audio CODEC ✓", "3 PTT        COM4 · RTS     ✓", { t: "4 Channels   APRS, HF packet", c: C.lcd }, { t: "[ Apply ]", c: C.text }], 12)));
    s += cap(156, 226, "Windows PC", "HAMLET.exe · opens in your browser");
    s += CABLE2(306, 150, 360, "one", "USB cable");
    s += ANT(500, 90, 50);
    s += g(360, 92, 0.9, RIG("7.078.00", "DATA-U"));
    s += cap(496, 222, "Your radio", "audio + CAT + PTT");
    return wrap(640, 244, s, "A Windows PC running HAMLET's browser setup, connected to the radio by one USB cable");
  };
  ART["r-pi"] = function () { return wrap(640, 256, stationRow(false) + T(240, 30, "runs as background services · starts on boot", { size: 9.5, fill: C.dim, anchor: "middle" }), "Radio connected to a Raspberry Pi running HAMLET, with the console on a phone"); };
  ART["r-sim"] = function () {
    var s = g(150, 24, 1.7, LAPTOP("hamlet --sim", waterfall(8, 21, 184, 40, [[.12, .1, 5, .7], [.33, .3, 6, .6, C.cyan], [.6, .05, 5, .9], [.82, .4, 4, .5, C.cyan]]) +
      lines(14, 74, [{ t: "SIMULATED BAND", c: C.dim }, "K4ABC-7 connected · reading News", { t: "N3XYZ left you a message", c: C.lcd }], 11)));
    return wrap(640, 270, s, "A laptop running HAMLET in simulator mode with a simulated waterfall");
  };
  ART["r-need"] = function () {
    var s = g(40, 40, 0.9, HT(["APRS", "144.390", "", ""]));
    s += `<rect x="108" y="150" width="44" height="22" rx="4" fill="#2a2f37" stroke="${C.edge}"/>` + T(130, 165, "AIOC", { size: 9, anchor: "middle", fill: C.dim });
    s += CABLE(92, 150, 108, 160);
    s += cap(96, 222, "HT + AIOC", "APRS, VHF packet");
    s += g(196, 70, 0.8, RIG("7.105.00", "DATA-U"));
    s += cap(316, 200, "HF rig with USB", "FT-991A and similar");
    s += box(470, 96, 130, 64);
    s += T(535, 124, "TNC / Digirig", { size: 11, weight: 700, anchor: "middle" });
    s += T(535, 142, "Mobilinkd · any KISS", { size: 9, fill: C.dim, anchor: "middle" });
    s += cap(535, 200, "Interfaces", "for any other radio");
    return wrap(640, 244, s, "Radios and interfaces that work with HAMLET");
  };


  // ---------- cross-mode ----------
  var MOTION = !(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
  function KEY() {   // a straight key, 120 x 60
    return `<rect x="0" y="44" width="120" height="14" rx="3" fill="#2a2f37" stroke="${C.edge}"/>
      <path d="M14 40L104 30" stroke="#c9a227" stroke-width="5" stroke-linecap="round"/>
      <circle cx="104" cy="26" r="9" fill="#14171b" stroke="${C.edge}" stroke-width="1.5"/>
      <rect x="54" y="32" width="10" height="13" fill="#9aa3ad"/><circle cx="20" cy="40" r="4" fill="#9aa3ad"/>`;
  }
  function TERM() {  // small packet terminal + TNC, 130 x 90
    return `<rect x="0" y="0" width="130" height="72" rx="5" fill="${C.panel}" stroke="${C.edge}" stroke-width="1.5"/>
      <rect x="6" y="6" width="118" height="60" rx="2" fill="#0b0d10"/>` +
      lines(11, 19, ["cmd: C W4ERJ-7", { t: "*** CONNECTED", c: C.lcd }, " 1 News  2 Station", "W4ERJ-7> R"], 11, 7.4) +
      `<rect x="36" y="76" width="58" height="14" rx="3" fill="#2a2f37" stroke="${C.edge}"/>` + T(65, 86, "TNC", { size: 7.5, fill: C.dim, anchor: "middle" });
  }
  function hubBox(cx, cy, w, h) {
    var mark = window.hamletLogo ? hamletLogo("radios", { ink: "#e9e4da", acc: C.lcd, bg: C.panel }).replace("<svg ", `<svg x="${cx - 26}" y="${cy - h / 2 + 12}" width="52" height="52" `) : "";
    return `<rect x="${cx - w / 2}" y="${cy - h / 2}" width="${w}" height="${h}" rx="14" fill="${C.panel}" stroke="${C.lcd}" stroke-width="2"/>` + mark +
      T(cx, cy + 22, "W4ERJ's HAMLET", { size: 14, weight: 700, fill: C.lcd, anchor: "middle" }) +
      T(cx, cy + 40, "one mailbox · every mode", { size: 10.5, fill: C.dim, anchor: "middle" });
  }
  function bubble(x, y, w, txt, col, anchor) {
    var bx = anchor === "end" ? x - w : x;
    return `<rect x="${bx}" y="${y}" width="${w}" height="24" rx="12" fill="#0b0d10" stroke="${col}" stroke-width="1.3"/>` +
      T(bx + w / 2, y + 16, txt, { size: 10, fill: col, anchor: "middle" });
  }
  function traveller(d, col, dur, begin) {
    if (!MOTION) return "";
    return `<circle r="6" fill="${col}"><animateMotion dur="${dur}s" begin="${begin}s" repeatCount="indefinite" path="${d}" keyPoints="0;1;1" keyTimes="0;.7;1" calcMode="linear"/></circle>`;
  }

  ART.home = function () {
    var W = 900, H = 450, hx = 450, hy = 225, s = "";
    var link = {
      aprs: "M150 150 C 250 150, 300 200, 450 225",
      cw:   "M150 345 C 250 345, 300 260, 450 225",
      js8:  "M750 150 C 650 150, 600 200, 450 225",
      vara: "M750 345 C 650 345, 600 260, 450 225",
      pkt:  "M450 395 L 450 225"
    };
    var col = { aprs: C.lcd, cw: "#c9a227", js8: C.cyan, vara: C.rust, pkt: C.phos };
    Object.keys(link).forEach(function (k) {
      s += `<path d="${link[k]}" fill="none" stroke="${col[k]}" stroke-width="2.5" ${k === "cw" ? 'stroke-dasharray="4 7"' : 'stroke-dasharray="10 6" class="flow"'} opacity=".85"/>`;
    });
    // message dots: JS8 -> hamlet -> APRS, VARA -> hamlet -> packet
    s += traveller("M750 150 C 650 150, 600 200, 450 225 C 300 200, 250 150, 150 150", C.cyan, 5, 0);
    s += traveller("M750 345 C 650 345, 600 260, 450 225 L 450 395", C.rust, 5, 2.5);
    s += hubBox(hx, hy, 230, 132);
    // nodes
    s += g(70, 40, 0.78, HT(["To:W4ERJ-10", "R", "N3XYZ: SEE", "YOU ON 7.105"]));
    s += cap(98, 175, "APRS", "144.390 · any HT", "middle");
    s += g(42, 318, 0.95, KEY());
    s += cap(98, 395, "CW", "by ear · coming", "middle");
    s += g(735, 82, 0.66, LAPTOP("JS8Call", waterfall(8, 21, 184, 24, [[.2, .1, 6, .8], [.55, .2, 8, .7, C.cyan], [.78, .05, 5, .9]]) +
      lines(14, 60, ["W4ERJ MSG K4ABC", "SEE YOU ON 7.105", { t: "STORED FOR K4ABC", c: C.lcd }], 11)));
    s += cap(801, 190, "JS8", "7.078 · HF keyboard");
    s += g(735, 282, 0.66, LAPTOP("VarAC", lines(14, 34, [{ t: "*** connected W4ERJ", c: C.dim }, "> MSG W1AW tnx for", "  the QSO, 73", { t: "Stored for W1AW at", c: C.lcd }, { t: "W4ERJ.", c: C.lcd }], 11.5)));
    s += cap(801, 390, "VARA", "7.105 · HF ARQ");
    s += g(385, 352, 1, TERM());
    s += T(560, 380, "Packet", { size: 12, weight: 700 }) + T(560, 395, "W1AW reads it: R", { size: 10, fill: C.dim });
    // the story
    s += bubble(712, 104, 165, "JS8: MSG K4ABC …", C.cyan, "end");
    s += bubble(176, 104, 185, "→ APRS: N3XYZ: see you…", C.lcd);
    s += bubble(712, 300, 160, "VARA: MSG W1AW …", C.rust, "end");
    s += T(W / 2, 30, "SEND IN ONE MODE · READ IN ANOTHER", { size: 13, weight: 700, fill: C.text, anchor: "middle" });
    s += T(W / 2, 48, "messages wait at the hamlet until the other ham shows up, on whatever they run", { size: 10.5, fill: C.dim, anchor: "middle" });
    s += T(W - 16, H - 12, "example calls", { size: 8.5, fill: "#5b636e", anchor: "end" });
    return wrap(W, H, s, "Cross-mode: a JS8 station leaves a message that an APRS station receives, and a VARA station leaves one that a packet user reads, all through W4ERJ's hamlet");
  };

  ART.across = function () {
    var W = 900, H = 470, lanes = [[150, "N3XYZ", "JS8 · 40 m", C.cyan], [450, "W4ERJ's hamlet", "stores and forwards", C.lcd], [750, "K4ABC-9", "APRS · 2 m mobile", C.lcd]];
    var s = "";
    lanes.forEach(function (l) {
      s += `<rect x="${l[0] - 110}" y="20" width="220" height="50" rx="10" fill="${C.panel}" stroke="${l[3]}" stroke-width="1.5"/>`;
      s += T(l[0], 42, l[1], { size: 13, weight: 700, fill: l[3], anchor: "middle" }) + T(l[0], 59, l[2], { size: 10, fill: C.dim, anchor: "middle" });
      s += `<path d="M${l[0]} 70V${H - 50}" stroke="${C.line}" stroke-width="2" stroke-dasharray="3 6"/>`;
    });
    function arrow(y, from, to, time, text, col, note) {
      var x1 = lanes[from][0], x2 = lanes[to][0], dir = x2 > x1 ? 1 : -1;
      var r = `<path d="M${x1 + dir * 6} ${y}L${x2 - dir * 12} ${y}" stroke="${col}" stroke-width="2.2"/>` +
        `<path d="M${x2 - dir * 4} ${y}l${-dir * 11} -6v12z" fill="${col}"/>` +
        T((x1 + x2) / 2, y - 9, text, { size: 11, fill: C.text, anchor: "middle" }) +
        T(24, y + 4, time, { size: 10, fill: C.dim });
      if (note) r += T((x1 + x2) / 2, y + 17, note, { size: 9.5, fill: C.dim, anchor: "middle" });
      return r;
    }
    function mark(y, lane, text, col) {
      return `<rect x="${lanes[lane][0] - 120}" y="${y - 14}" width="240" height="26" rx="13" fill="#0b0d10" stroke="${col}"/>` +
        T(lanes[lane][0], y + 3, text, { size: 10.5, fill: col, anchor: "middle" });
    }
    s += arrow(110, 0, 1, "1902Z", "W4ERJ MSG K4ABC SEE YOU ON 7.105 AT 2100Z", C.cyan, "a directed JS8 message");
    s += arrow(160, 1, 0, "1903Z", "STORED FOR K4ABC AT W4ERJ.", C.lcd);
    s += mark(212, 1, "waiting for K4ABC…", C.dim);
    s += arrow(268, 2, 1, "1940Z", "K4ABC-9 position beacon", C.lcd, "heard on 144.390: K4ABC is around");
    s += arrow(330, 1, 2, "1940Z", "N3XYZ: SEE YOU ON 7.105 AT 2100Z", C.lcd, "fits one APRS message, so it goes out live");
    s += arrow(384, 2, 1, "1940Z", "ack", C.lcd);
    s += mark(424, 1, "delivered", C.ok);
    s += T(W / 2, H - 18, "Too long for APRS? K4ABC gets “1 msg for you at W4ERJ-10. R=read” and reads it in any mode.", { size: 10.5, fill: C.dim, anchor: "middle" });
    return wrap(W, H, s, "Sequence: a JS8 station leaves a message for an APRS mobile; the hamlet holds it and delivers it over APRS when the mobile is heard");
  };

  ART.inside = function () {
    var W = 900, H = 300, s = "";
    function col(x, title, sub) { return T(x, 268, title, { size: 13, weight: 700, anchor: "middle" }) + T(x, 284, sub, { size: 10, fill: C.dim, anchor: "middle" }); }
    // pages: one file, many sizes
    s += `<rect x="40" y="40" width="120" height="150" rx="4" fill="#efe9de"/><path d="M130 40v30h30" fill="#cfc6b6"/>`;
    s += ["=== news", "NEWS: Hamlet", "testing on APRS…", "", "=== station", "STN: FT-991A…"].map(function (l, i) { return T(50, 64 + i * 15, l, { size: 9, fill: "#1c1a17" }); }).join("");
    s += T(100, 210, "site.txt", { size: 10.5, fill: C.dim, anchor: "middle" });
    [["APRS card", 70], ["JS8 line", 112], ["menu", 154], ["full page", 196]].forEach(function (t, i) {
      s += `<path d="M162 ${115}C190 115 190 ${t[1]} 214 ${t[1]}" fill="none" stroke="${[C.lcd, C.cyan, C.phos, C.rust][i]}" stroke-width="2"/>`;
      s += `<rect x="214" y="${t[1] - 12}" width="${60 + i * 14}" height="24" rx="5" fill="${C.panel}" stroke="${[C.lcd, C.cyan, C.phos, C.rust][i]}"/>` + T(222, t[1] + 4, t[0], { size: 10 });
    });
    s += col(170, "Pages", "written once, sized per mode");
    // mailbox
    s += `<path d="M420 110a50 50 0 0 1 100 0v80h-100z" fill="${C.panel}" stroke="${C.lcd}" stroke-width="2"/>`;
    s += `<path d="M470 190v60" stroke="#7a6a55" stroke-width="6"/><path d="M528 160V92" stroke="#9aa3ad" stroke-width="3"/><rect x="528" y="92" width="22" height="13" fill="${C.rust}"/>`;
    s += `<rect x="436" y="126" width="68" height="42" rx="3" fill="#efe9de"/><path d="M436 126l34 24 34-24" fill="none" stroke="#1c1a17" stroke-width="1.5"/>`;
    s += T(470, 92, "MSG · R", { size: 10.5, fill: C.lcd, anchor: "middle" });
    s += col(470, "Messages", "for you, or for any ham who stops by");
    // paging
    s += g(700, 54, 1.2, PHONE(["CHAT K4ABC", "Answer", "Later"]));
    s += `<circle cx="780" cy="66" r="15" fill="${C.rust}"/>` + T(780, 71, "!", { size: 15, weight: 700, anchor: "middle" });
    s += `<circle class="ping p1" cx="780" cy="66" r="16" fill="none" stroke="${C.rust}" stroke-width="1.5"/>`;
    s += col(735, "Paging", "CHAT rings your console");
    return wrap(W, H, s, "Inside a hamlet: one page file served at four sizes, a mailbox, and paging to your phone");
  };

  ART.run = function () { return wrap(640, 256, stationRow(false), "Your radio, HAMLET on a Pi or PC, and the console on your phone"); };

  window.HAMLET_ART = ART;
})();
