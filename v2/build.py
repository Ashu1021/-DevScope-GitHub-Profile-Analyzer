"""Inline all code, fonts, notices and public starter snapshots. No build dependencies."""
import json
import base64
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def build():
    def b64(path):
        return base64.b64encode((ROOT / path).read_bytes()).decode('ascii')
    def read(path):
        return (ROOT / path).read_text(encoding='utf-8-sig')
    def safe_json(value):
        return json.dumps(value, separators=(',', ':')).replace('<', r'\u003c')
    samples = {p.stem.lower(): json.loads(read(p)) for p in sorted((ROOT/'sample').glob('*.json'))}
    tokens = dict(MARK=b64('assets/mark.svg'), FONT=b64('assets/inter.woff2'),
                  CSS=read('web/style.css'), APP=read('web/app.js'), LOGIC=read('web/model.js'),
                  ICONS=safe_json(json.loads(read('assets/icons.json'))), SAMPLES=safe_json(samples),
                  LICENSES='\n'.join(read(p) for p in sorted((ROOT/'assets').glob('*license.txt'))).replace('--', '- -'))
    page = read('web/template.html')
    for k, v in tokens.items():
        page = page.replace('%%'+k+'%%', v)
    return page.encode('utf-8')

if __name__=='__main__':
    (ROOT/'DevScope.html').write_bytes(build())
