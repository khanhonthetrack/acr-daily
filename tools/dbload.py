"""How busy the database is, and who asks it (docs/database-load.md). Only reads Cloudflare's figures and the Worker's log: no question to the database.

    python tools/dbload.py                    the last 40 minutes by five, then 30 seconds of the log
    python tools/dbload.py --since 180 --tail 0
    python tools/dbload.py saved.json         a log saved with `npx wrangler tail acr-daily --format json > saved.json`

CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN (Account Analytics: Read, Workers Tail: Read) in the environment. The names and the database's id are
wrangler.toml's. The log has drivers' addresses in it: a saved one is not for sharing; what is printed here has none."""
import argparse
import collections
import datetime
import json
import os
import re
import subprocess
import tomllib
import urllib.request

SERVER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server')
QUERY = '''query($a: string!, $d: string!, $w: string!, $s: Time!) { viewer { accounts(filter: {accountTag: $a}) {
  d1AnalyticsAdaptiveGroups(limit: 2000, filter: {databaseId: $d, datetime_geq: $s}) { count dimensions { datetimeFiveMinutes } sum { readQueries writeQueries } }
  workersInvocationsAdaptive(limit: 2000, filter: {scriptName: $w, datetime_geq: $s}) { dimensions { datetimeFiveMinutes status } sum { requests } } } } }'''


def figures(names, minutes):
    """Cloudflare's own, by five minutes. What the database refused is in none of them, and an error the Worker answered itself is a success there."""
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M:%SZ')
    v = {'a': os.environ['CLOUDFLARE_ACCOUNT_ID'], 'd': names['d1_databases'][0]['database_id'], 'w': names['name'], 's': since}
    req = urllib.request.Request('https://api.cloudflare.com/client/v4/graphql', data=json.dumps({'query': QUERY, 'variables': v}).encode(),
                                 headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + os.environ['CLOUDFLARE_API_TOKEN']})
    with urllib.request.urlopen(req, timeout=60) as r:
        got = json.load(r)
    if got.get('errors'):
        raise SystemExit('Cloudflare: ' + json.dumps(got['errors'])[:300])
    by, acc = collections.defaultdict(collections.Counter), got['data']['viewer']['accounts'][0]
    for r in acc['d1AnalyticsAdaptiveGroups']:
        by[r['dimensions']['datetimeFiveMinutes']].update(calls=r['count'], asks=r['sum']['readQueries'] + r['sum']['writeQueries'])
    for r in acc['workersInvocationsAdaptive']:
        by[r['dimensions']['datetimeFiveMinutes']].update(req=r['sum']['requests'], crashed=0 if r['dimensions']['status'] == 'success' else r['sum']['requests'])
    print('UTC    D1 calls/s  statements/s  requests/s  crashed   (the last line: not yet five minutes)')
    for t, c in sorted(by.items()):
        print(f"{t[11:16]}  {c['calls'] / 300:10.0f}  {c['asks'] / 300:12.0f}  {c['req'] / 300:10.0f}  {c['crashed']:7d}")


def events(text):
    """The requests in `wrangler tail --format json`: objects one after another, the last one maybe cut off."""
    d, i = json.JSONDecoder(), text.find('{')
    while i >= 0:
        try:
            o, i = d.raw_decode(text, i)
        except ValueError:
            return
        yield o
        i = text.find('{', i)


def bare(o):
    r = (o.get('event') or {}).get('request') or {}
    path = re.sub(r'https?://[^/]+', '', r.get('url', '')).split('?')[0]
    return r.get('method', '') + ' ' + re.sub(r'/(?=[^/]*\d)[^/]+', '/*', path)


def log(text, top=16):
    """What share got an error, and what the measured ones (DB_METER: one in so many) asked of the database, by route."""
    n, bad, status, where, routes = 0, 0, collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for o in events(text):
        st = ((o.get('event') or {}).get('response') or {}).get('status')
        if st is None and not (o.get('event') or {}).get('request'):
            continue                                   # (the cron, a Durable Object)
        n += 1
        status[st or o.get('outcome')] += 1
        if (st or 0) >= 500 or o.get('outcome') == 'exception':
            bad += 1
            where[bare(o)] += 1
        for line in (str(m) for entry in o.get('logs', []) for m in entry.get('message', [])):
            if line.startswith('db {'):
                j = json.loads(line[3:])
                routes[j['path']].update(n=1, calls=j['calls'], asks=j['asks'], refused=j['refused'], kb=j['kb'])
    print(f"\n{n} requests in the log: {100 * bad / max(1, n):.1f} % got an error.  {', '.join(f'{k}: {v}' for k, v in status.most_common(8))}")
    for k, v in where.most_common(8):
        print(f'{v:6d}  {k}')
    everything = sum(routes.values(), collections.Counter())
    print(f"\n{everything['n']} of them measured: {everything['calls'] / max(1, everything['n']):.1f} calls each, "
          f"{100 * everything['refused'] / max(1, everything['calls']):.1f} % of the calls refused\n  calls  requests  calls each  statements  kB each  route")
    for k, c in sorted(routes.items(), key=lambda x: -x[1]['calls'])[:top]:
        print(f"{c['calls']:7d}  {c['n']:8d}  {c['calls'] / c['n']:10.1f}  {c['asks'] / c['n']:10.1f}  {c['kb'] / c['n']:7.0f}  {k}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('saved', nargs='?', help='a saved log: nothing is asked of Cloudflare')
    ap.add_argument('--since', type=int, default=40, help='minutes of figures (0: none)')
    ap.add_argument('--tail', type=int, default=30, help='seconds of the log (0: none)')
    a = ap.parse_args()
    if a.saved:
        with open(a.saved, encoding='utf-8', errors='replace') as f:
            return log(f.read())
    with open(os.path.join(SERVER, 'wrangler.toml'), 'rb') as f:
        names = tomllib.load(f)
    if a.since:
        figures(names, a.since)
    if a.tail:
        p = subprocess.Popen(['npx', 'wrangler', 'tail', names['name'], '--format', 'json'], cwd=SERVER, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             env=dict(os.environ, WRANGLER_SEND_METRICS='false'), start_new_session=True)
        try:
            out, _ = p.communicate(timeout=a.tail)     # (it only ends by itself when it could not begin)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, 15)
            out, _ = p.communicate()
        log(out.decode('utf-8', 'replace'))


if __name__ == '__main__':
    main()
