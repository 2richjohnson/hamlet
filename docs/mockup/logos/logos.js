/* HAMLET logo options. Each draw(c) returns an <svg> in a 64x64 box.
   c = {ink, acc, bg}: line colour, accent colour, background (for knock-outs). */
(function () {
  function pt(cx, cy, r, deg) { var a = deg * Math.PI / 180; return [(cx + r * Math.cos(a)).toFixed(2), (cy - r * Math.sin(a)).toFixed(2)]; }
  // arc from angle a1 to a2 (degrees, counter-clockwise, 0 = right, 90 = up)
  function arc(cx, cy, r, a1, a2) {
    var p = pt(cx, cy, r, a1), q = pt(cx, cy, r, a2);
    return "M" + p[0] + " " + p[1] + " A" + r + " " + r + " 0 0 0 " + q[0] + " " + q[1];
  }
  function waves(cx, cy, rs, spread, col, w) {   // arcs both sides of a point
    return rs.map(function (r) {
      return "<path d='" + arc(cx, cy, r, 180 - spread, 180 + spread) + " M" + pt(cx, cy, r, -spread).join(" ") +
        " A" + r + " " + r + " 0 0 0 " + pt(cx, cy, r, spread).join(" ") + "' fill='none' stroke='" + col + "' stroke-width='" + w + "' stroke-linecap='round'/>";
    }).join("");
  }
  function svg(body) { return "<svg viewBox='0 0 64 64' width='100%' height='100%' aria-hidden='true'>" + body + "</svg>"; }

  window.HAMLET_LOGOS = [
    { id: "radios", name: "Three radios",
      idea: "Three handhelds standing together like a hamlet, antennas on the left like real HTs, with the tall one in the middle on the air. It's a little village of stations talking.",
      draw: function (c) {
        function ht(x, y, w, h, ant, fill, scr) {
          var ax = x + 2.2;   // antenna on the left of the radio, like a real handheld
          return "<rect x='" + ax + "' y='" + (y - ant) + "' width='3.2' height='" + (ant + 2) + "' rx='1.6' fill='" + fill + "'/>" +
            "<rect x='" + x + "' y='" + y + "' width='" + w + "' height='" + h + "' rx='2.6' fill='" + fill + "'/>" +
            "<rect x='" + (x + 2.6) + "' y='" + (y + 3) + "' width='" + (w - 5.2) + "' height='" + scr + "' rx='1' fill='" + c.bg + "'/>";
        }
        return svg(
          ht(5, 35, 15, 23, 9, c.ink, 6) + ht(44, 35, 15, 23, 9, c.ink, 6) + ht(23.5, 23, 17, 35, 12, c.acc, 8) +
          [6, 10.5].map(function (r) {   // waves from the middle radio's antenna tip, kept inside the 64x64 box
            return "<path d='" + arc(27.3, 11.5, r, 25, 70) + "' fill='none' stroke='" + c.acc + "' stroke-width='2.4' stroke-linecap='round'/>" +
                   "<path d='" + arc(27.3, 11.5, r, 110, 155) + "' fill='none' stroke='" + c.acc + "' stroke-width='2.4' stroke-linecap='round'/>"; }).join(""));
      } },
    { id: "bars", name: "Signal bars",
      idea: "Three little houses that double as signal-strength bars, with an antenna on the tallest. It still says hamlet, but it reads as radio first.",
      draw: function (c) {
        return svg(
          "<rect x='8' y='44' width='13' height='12' rx='1.5' fill='" + c.ink + "'/>" +
          "<rect x='25.5' y='36' width='13' height='20' rx='1.5' fill='" + c.ink + "'/>" +
          "<rect x='43' y='27' width='13' height='29' rx='1.5' fill='" + c.acc + "'/>" +
          "<path d='M49.5 27V11' stroke='" + c.ink + "' stroke-width='2.6' stroke-linecap='round'/>" +
          "<circle cx='49.5' cy='10' r='2.6' fill='" + c.ink + "'/>" +
          waves(49.5, 10, [7, 12.5], 40, c.acc, 2.4) +
          "<rect x='31' y='42' width='3' height='4' fill='" + c.bg + "'/><rect x='48.5' y='33' width='3' height='4' fill='" + c.bg + "'/>");
      } },
    { id: "mast", name: "Tower",
      idea: "A lattice tower radiating. It's the simplest and most classic choice, and it's easy to read at favicon size.",
      draw: function (c) {
        return svg(
          "<path d='M22 58L32 20L42 58M25.2 46H38.8M28.2 34.5H35.8M25.2 46L35.8 34.5M38.8 46L28.2 34.5' fill='none' stroke='" + c.ink + "' stroke-width='2.6' stroke-linejoin='round' stroke-linecap='round'/>" +
          "<path d='M14 58H50' stroke='" + c.ink + "' stroke-width='2.6' stroke-linecap='round'/>" +
          "<circle cx='32' cy='17' r='3.2' fill='" + c.acc + "'/>" +
          waves(32, 17, [8.5, 15], 42, c.acc, 2.6));
      } },
    { id: "signal-h", name: "Signal H",
      idea: "The H of HAMLET built from two antennas joined by a wave: two stations talking.",
      draw: function (c) {
        return svg(
          "<path d='M17 23V58M47 23V58' stroke='" + c.ink + "' stroke-width='4' stroke-linecap='round'/>" +
          "<path d='M17 41q3.75 -9 7.5 0t7.5 0t7.5 0t7.5 0' fill='none' stroke='" + c.acc + "' stroke-width='3.4' stroke-linecap='round'/>" +
          "<circle cx='17' cy='20' r='3' fill='" + c.ink + "'/><circle cx='47' cy='20' r='3' fill='" + c.ink + "'/>" +
          [7, 12].map(function (r) {
            return "<path d='" + arc(17, 20, r, 115, 205) + "' fill='none' stroke='" + c.acc + "' stroke-width='2.4' stroke-linecap='round'/>" +
                   "<path d='" + arc(47, 20, r, -25, 65) + "' fill='none' stroke='" + c.acc + "' stroke-width='2.4' stroke-linecap='round'/>"; }).join(""));
      } },
    { id: "dial", name: "Tuning dial",
      idea: "An analog dial with the needle on a signal. It suggests 'any mode, anywhere on the band'.",
      draw: function (c) {
        var ticks = "";
        for (var i = 0; i <= 12; i++) {
          var a = 200 - i * (220 / 12), p = pt(32, 36, 24, a), q = pt(32, 36, i % 3 ? 20.5 : 18.5, a);
          ticks += "<path d='M" + p.join(" ") + "L" + q.join(" ") + "' stroke='" + c.ink + "' stroke-width='" + (i % 3 ? 1.6 : 2.6) + "' stroke-linecap='round'/>";
        }
        var n = pt(32, 36, 22, 58);
        return svg(
          "<path d='" + arc(32, 36, 28, -20, 200).replace(/0 0 0/, "0 1 0") + "' fill='none' stroke='" + c.ink + "' stroke-width='2.6' stroke-linecap='round'/>" + ticks +
          "<path d='M32 36L" + n.join(" ") + "' stroke='" + c.acc + "' stroke-width='3' stroke-linecap='round'/>" +
          "<circle cx='32' cy='36' r='5' fill='" + c.ink + "'/>" +
          "<path d='M20 54H44' stroke='" + c.ink + "' stroke-width='2.6' stroke-linecap='round'/>");
      } },
    { id: "handheld", name: "Handheld",
      idea: "An HT with its screen lit: the radio most visitors will use. It's friendly, but more literal than the others.",
      draw: function (c) {
        return svg(
          "<rect x='24' y='4' width='5' height='17' rx='2.5' fill='" + c.ink + "'/>" +
          "<rect x='18' y='19' width='28' height='41' rx='5' fill='" + c.ink + "'/>" +
          "<rect x='22.5' y='24' width='19' height='12' rx='1.5' fill='" + c.acc + "'/>" +
          "<path d='M25.5 28.5h9M25.5 32h6' stroke='" + c.bg + "' stroke-width='1.6' stroke-linecap='round'/>" +
          [0, 1, 2].map(function (r) { return [0, 1, 2].map(function (k) {
            return "<circle cx='" + (25 + k * 7) + "' cy='" + (42 + r * 5.5) + "' r='1.6' fill='" + c.bg + "'/>"; }).join(""); }).join("") +
          "<path d='" + arc(26.5, 6, 9, -10, 45) + "' fill='none' stroke='" + c.acc + "' stroke-width='2.4' stroke-linecap='round'/>" +
          "<path d='" + arc(26.5, 6, 15.5, -5, 40) + "' fill='none' stroke='" + c.acc + "' stroke-width='2.4' stroke-linecap='round'/>");
      } },
    { id: "morse", name: "Morse H",
      idea: "H in Morse is four dots (····), sent under a signal. You'd notice it if you know it, and it looks clean if you don't.",
      draw: function (c) {
        return svg(
          [12, 24.5, 37, 49.5].map(function (x, i) { return "<circle cx='" + (x + 1.25) + "' cy='46' r='4.6' fill='" + (i === 3 ? c.acc : c.ink) + "'/>"; }).join("") +
          "<path d='M32 34V20' stroke='" + c.ink + "' stroke-width='2.6' stroke-linecap='round'/><circle cx='32' cy='18' r='2.8' fill='" + c.ink + "'/>" +
          waves(32, 18, [7.5, 13.5], 40, c.acc, 2.4) +
          "<path d='M8 57H56' stroke='" + c.ink + "' stroke-width='2' stroke-linecap='round' opacity='.35'/>");
      } }
  ];

  window.hamletLogo = function (id, c) {
    var L = window.HAMLET_LOGOS, l = L.filter(function (x) { return x.id === id; })[0] || L[0];
    return l.draw(c || { ink: "#1c1a17", acc: "#b8401a", bg: "#f5f0e6" });
  };
})();
