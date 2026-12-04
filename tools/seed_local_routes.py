"""Generate a local D1 SQL seed with all official AC Rally stages from server/src/stages.js.

Uses real route points from repo routes/*.json and %APPDATA%\\ACR Daily\\routes\\*.json when
available, and synthetic straight-line points otherwise, so all 5 rallies (Alsace, Greece,
Monte Carlo, Wales, Sweden) and all 58 stages are available on the local dev server without
touching production.

Usage:
    python tools/seed_local_routes.py <output.sql>
"""
import json
import os
import re
import sys
import time
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGES_JS = os.path.join(ROOT, 'server', 'src', 'stages.js')
ROUTES_DIR = os.path.join(ROOT, 'routes')
APPDATA_ROUTES = os.path.join(os.environ.get('APPDATA') or '', 'ACR Daily', 'routes')

PREFIX_TO_RALLY = {
    'Alsace': 'Alsace',
    'Greece': 'Greece',
    'MonteCarlo': 'Monte Carlo',
    'Weles': 'Wales',
    'Sweden': 'Sweden',
}

# Map localized/short telemetry rally prefixes to canonical English rally names
RALLY_ALIASES = {
    'alsazia': 'alsace',
    'alsace': 'alsace',
    'galles': 'wales',
    'wales': 'wales',
    'grecia': 'greece',
    'greece': 'greece',
    'montecarlo': 'montecarlo',
    'svezia': 'sweden',
    'sweden': 'sweden',
}

# Exact overrides for localized cached route filenames -> stage_id
LOCAL_NAME_TO_ID = {
    'alsaziaforet': 'AlsaceS4SaverneFullForward',
    'alsazialuttenbach': 'AlsaceS2MunsterShort1Forward',
    'alsaziamontee': 'AlsaceS2MunsterFullForward',
    'alsaziaobersteigen': 'AlsaceS4SaverneShort1Forward',
    'alsaziasommet': 'AlsaceS2MunsterShort2Forward',
    'alsaziasteigenbach': 'AlsaceS4SaverneFullReverse',
    'gallesafonbidno': 'WelesS4HafrenSouthFullForward',
    'gallesafonbiga': 'WelesS3HafrenNorthFullReverse',
    'gallesbancgwyn': 'WelesS3HafrenNorthCut2Forward',
    'gallesfedwfain': 'WelesS3HafrenNorthCut1Reverse',
    'gallessevern': 'WelesS4HafrenSouthFullReverse',
    'greciaaghiitheodoriloutraki': 'GreeceS4LoutrakiFullReverse',
    'greciaaghiitheodorialcontrar': 'GreeceS4LoutrakiCut2Reverse',
    'greciaaghiitheodori': 'GreeceS4LoutrakiCut2Forward',
    'greciaelatiazeli': 'GreeceS3ElatiaFullForward',
    'greciaelatiaalcontrario': 'GreeceS3ElatiaCut1Reverse',
    'grecialoutrakiaghiitheodori': 'GreeceS4LoutrakiFullForward',
    'grecianewloutrakialcontrario': 'GreeceS4LoutrakiCut1Reverse',
    'greciazeliinversa': 'GreeceS3ElatiaCut2Reverse',
    'greciazeli': 'GreeceS3ElatiaCut2Forward',
    'montecarlosisteronmezien': 'MonteCarloS2SisteronCut1Forward',
    'montecarlosommetdeturini': 'MonteCarloS1BolleneCut3Reverse',
    'montecarlostgeniezmezien': 'MonteCarloS2SisteronCut2Reverse',
    'sveziaransbysatterovest': 'SwedenS1VargasenCut2Reverse',
    'sveziaransbysattersud': 'SwedenS1VargasenCut3Reverse',
    'sveziavargasvagenovest': 'SwedenS1VargasenCut2Forward',
    'sveziavargasvagen': 'SwedenS1VargasenFullForward',
    'sveziayxtjarnshojdenovest': 'SwedenS3FredriksbergCut1Forward',
}


def norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).lower()
    return re.sub(r'[^a-z0-9]', '', s)


def sql_str(s):
    return "'" + str(s).replace("'", "''") + "'"


def load_real_routes():
    by_id = {}
    # 1) %APPDATA%\ACR Daily\routes (user's own recorded routes)
    if os.path.isdir(APPDATA_ROUTES):
        for fn in os.listdir(APPDATA_ROUTES):
            if not fn.endswith('.json'):
                continue
            try:
                with open(os.path.join(APPDATA_ROUTES, fn), encoding='utf-8') as f:
                    d = json.load(f)
                pts = d.get('points')
                if not isinstance(pts, list) or len(pts) < 2:
                    continue
                sid = d.get('stageId') or d.get('stage_id') or LOCAL_NAME_TO_ID.get(norm(os.path.splitext(fn)[0]))
                if sid:
                    by_id[sid] = (None, pts, float(d.get('length') or 5000.0))
            except Exception:
                pass
    # 2) Repo routes/*.json (canonical English track names take precedence)
    if os.path.isdir(ROUTES_DIR):
        for fn in os.listdir(ROUTES_DIR):
            if not fn.endswith('.json'):
                continue
            try:
                with open(os.path.join(ROUTES_DIR, fn), encoding='utf-8') as f:
                    d = json.load(f)
                sid = d.get('stageId') or d.get('stage_id')
                pts = d.get('points')
                if sid and isinstance(pts, list) and len(pts) >= 2:
                    by_id[sid] = (d.get('track'), pts, float(d.get('length') or 5000.0))
            except Exception:
                pass
    return by_id


def parse_stages():
    with open(STAGES_JS, encoding='utf-8') as f:
        src = f.read()
    m = re.search(r'export const MENU_NAMES\s*=\s*\{(.*?)\n\};', src, re.S)
    if not m:
        raise RuntimeError('MENU_NAMES not found in server/src/stages.js')
    stages = []
    for line in m.group(1).splitlines():
        mm = re.match(r"^\s*([A-Za-z0-9_]+)\s*:\s*(['\"])(.+?)\2\s*,?\s*$", line)
        if not mm:
            continue
        sid, name = mm.group(1), mm.group(3)
        rally = next((v for k, v in PREFIX_TO_RALLY.items() if sid.startswith(k)), None)
        if rally:
            stages.append((sid, rally, name))
    return stages


def main():
    if len(sys.argv) < 2:
        print('Usage: python tools/seed_local_routes.py <output.sql>', file=sys.stderr)
        sys.exit(2)
    out_path = sys.argv[1]
    real_routes = load_real_routes()
    stages = parse_stages()
    now = int(time.time() * 1000)
    synth_pts = json.dumps([[0.0, float(i * 100)] for i in range(51)])
    lines = ['-- Local dev seed: all official AC Rally stages (generated from server/src/stages.js)']
    real_count = 0
    for sid, rally, menu_name in stages:
        if sid in real_routes:
            real_count += 1
            track, pts, length = real_routes[sid]
            track = track or f'{rally} {menu_name}'
            pts_json = json.dumps(pts)
            stmt = 'INSERT OR REPLACE INTO routes'
        else:
            track = f'{rally} {menu_name}'
            pts_json = synth_pts
            length = 5000.0
            stmt = 'INSERT OR IGNORE INTO routes'
        lines.append(
            f'{stmt} (track, points, length, updated, stage_id) '
            f'VALUES ({sql_str(track)}, {sql_str(pts_json)}, {length:.1f}, {now}, {sql_str(sid)});'
        )
        lines.append(
            f"INSERT OR IGNORE INTO pool (track, car, enabled) VALUES ({sql_str(track)}, '*', 1);"
        )
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'Wrote {len(stages)} stages ({real_count} with real routes) to {out_path}')


if __name__ == '__main__':
    main()
