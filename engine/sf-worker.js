/* Stockfish 19 (NNUE, "lite", single-threaded) — WASM build.
 *
 * Worker entry point kept at the historical path (engine/sf-worker.js), so every page
 * (coach.html, road.html, lichess.html, course.html, index.html) keeps using
 *   new Worker('engine/sf-worker.js')
 * and talks plain UCI strings to it. The engine itself sits next to this file as
 *   stockfish-19-lite-single.js  +  stockfish-19-lite-single.wasm
 * (nmrugg/stockfish.js v19.0.1 — Stockfish 19, GPLv3, source: github.com/nmrugg/stockfish.js)
 *
 * The build resolves its wasm file from the URL of the script that started the worker
 * (it would ask for sf-worker.wasm), so that one request is redirected to the real file.
 */
(function () {
  var wasm = new URL("stockfish-19-lite-single.wasm", self.location).href;
  var realFetch = self.fetch;
  self.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || "";
    if (/sf-worker\.wasm($|\?)/.test(url)) return realFetch(wasm, init);
    return realFetch(input, init);
  };
  importScripts(new URL("stockfish-19-lite-single.js", self.location).href);
})();
