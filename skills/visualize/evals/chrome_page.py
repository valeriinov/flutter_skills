"""Open a rendered page in headless Chrome and return what a JS expression reads from it.

Needs Google Chrome and network access for the Mermaid script and the fonts.
"""

import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
PROBE = """
<script>
(async () => {
  const count = selector => document.querySelectorAll(selector).length;
  for (let i = 0; i < 200 && (!count('.mermaid-src') || count('.diagram svg') < count('.mermaid-src')); i += 1) {
    await new Promise(done => setTimeout(done, 100));
  }
  document.querySelectorAll('details').forEach(details => { details.open = true; });
  await document.fonts.ready;
  // The page places arrow labels in a ResizeObserver callback, which needs a new frame.
  await new Promise(done => setTimeout(done, 1500));
  const out = document.createElement('pre');
  out.id = 'probe';
  out.textContent = JSON.stringify({ drawn: count('.diagram svg g.node') > 0, data: EXPRESSION });
  document.body.appendChild(out);
})();
</script>
"""


def read_page(page, expression):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'page.html'
        path.write_text(page.replace('</body>', PROBE.replace('EXPRESSION', expression) + '</body>'), encoding='utf-8')
        dom = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--window-size=1280,2400',
                              '--virtual-time-budget=30000', f'--user-data-dir={folder}/profile',
                              '--dump-dom', path.as_uri()], capture_output=True, text=True, timeout=120).stdout
    match = re.search(r'<pre id="probe">(.*?)</pre>', dom, re.S)
    result = json.loads(html.unescape(match.group(1))) if match else {'drawn': False}
    if not result['drawn']:
        sys.exit('FAIL probe: no diagram on the page (Chrome or network missing?)')
    return result['data']
