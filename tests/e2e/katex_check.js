// Typesets every LaTeX segment listed in a JSON file with KaTeX (run by tests/test_latex.py).
// argv: katex.min.js, segments.json. Prints one JSON line {ok, failed: [[segment, error], ...]}.
const katex = require(process.argv[2]);
const segs = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
const failed = [];
for (const [src, display] of segs) {
  try { katex.renderToString(src, { output: 'mathml', displayMode: display, throwOnError: true, strict: 'error' }); }
  catch (e) { failed.push([src, String(e.message || e).slice(0, 200)]); }
}
console.log(JSON.stringify({ ok: segs.length - failed.length, failed: failed.slice(0, 20), nfailed: failed.length }));
