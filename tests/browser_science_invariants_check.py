"""Deterministic parameter sweep and invariant checks of local analytical models."""
import math
import os
import random
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
RAW = (ROOT / 'super_professeur/professeur_ui.html').read_text(encoding='utf-8')
rng = random.Random(20261217)


def close(a, b):
    assert math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9), (a, b)


cases = []
for _ in range(40):
    cases.extend([
        ('projectile', dict(v=rng.uniform(1, 150), angle=rng.uniform(1, 89))),
        ('pendulum', dict(length=rng.uniform(.05, 20), angle=rng.uniform(.1, 10))),
        ('rc', dict(r=rng.uniform(10, 10000), c=rng.uniform(.1, 1000), u=rng.uniform(.1, 48))),
        ('dilution', dict(c=rng.uniform(.001, 5), v=50, vf=rng.uniform(50, 1000))),
        ('beam', dict(f=rng.uniform(10, 1000), l=rng.uniform(.1, 3), e=rng.uniform(50, 220), i=rng.uniform(1000, 5000))),
        ('gas', dict(n=rng.uniform(.01, 10), t=rng.uniform(200, 600), v=rng.uniform(1, 100)))
    ])
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE', '/usr/bin/chromium'), args=['--no-sandbox'])
    page = browser.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_content(RAW)
    reports = page.evaluate('(cases)=>cases.map(([k,p])=>scienceRun(k,p))', cases)
    for (kind, p), report in zip(cases, reports, strict=True):
        points = report['points']; values = [v for _, v in report['results']]
        assert len(points) == 101 and all(math.isfinite(v) for pair in points for v in pair)
        assert all(a[0] <= b[0] for a, b in zip(points, points[1:]))
        if kind == 'projectile':
            close(points[0][1], 0); close(points[-1][1], 0)
            close(points[50][1], values[1]); close(points[-1][0], values[0])
            close(values[0], p['v'] ** 2 * math.sin(math.radians(2*p['angle']))/9.81)
        elif kind == 'pendulum':
            close(points[0][1], p['angle']); close(points[25][1], -p['angle'])
            close(points[50][1], p['angle']); close(values[0]*values[1], 1)
        elif kind == 'rc':
            close(points[0][1], 0); close(points[20][1], values[1])
            assert all(a[1] <= b[1] <= p['u'] for a,b in zip(points,points[1:]))
            close(values[0], p['r']*p['c']/1e6)
        elif kind == 'dilution':
            close(points[-1][1], values[0]); close(values[0]*p['vf']/1000, values[1])
            for x,y in points: close(x*y, p['c']*p['v'])
        elif kind == 'beam':
            close(points[0][1], 0); close(points[-1][1], 0)
            close(points[50][1], values[0]); close(values[2]*2, p['f'])
            for a,b in zip(points, reversed(points)): close(a[1], b[1])
        else:
            close(values[0], 2*values[1]); close(points[0][1], values[0])
            for x,y in points: close(x*y, p['n']*8.314462618*p['t'])
    assert not errors, errors
    browser.close()
print('PASS: 240 reproducible parameter sets; 24,240 finite curve points; six model-specific invariant families.')
