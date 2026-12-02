#!/usr/bin/env python3
"""FC27 price tracker collector v1 (stdlib only). Public price feed only: no EA login, no trading.
Run every 10 min. Keeps rolling history per player; snipe = price well below rolling MEDIAN. Writes data/data.json (page) and data/alerts.txt (Arabic, ready for Telegram)."""
import json, urllib.request, time, os, sys, statistics
UA = {'User-Agent': 'Mozilla/5.0 (FC27ArabTracker/0.2)'}
CDN = 'https://r2.fut.gg/27'
BASE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(BASE, 'data'); os.makedirs(DATA, exist_ok=True)
CFG = json.load(open(os.path.join(BASE, 'config.json')))
def jl(p, d):
    return json.load(open(p)) if os.path.exists(p) else d
def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read())
def snapshot(plat):
    m = get(f'{CDN}/manifest.json'); v = m['_version']
    idx = get(f"{CDN}/player-prices-index.v{v}.{m['player-prices-index']}.json")
    dyn = get(f"{CDN}/player-prices-{plat}-dyn.v{v}.{m[f'player-prices-{plat}-dyn']}.json")
    ids = [idx['id0']]
    for g in idx['d']: ids.append(ids[-1] + g)
    prices = {i: p for i, p, s in zip(ids, dyn['p'], dyn['s']) if p > 0 and s == 0}
    return prices, m['_published_at'].get(f'player-prices-{plat}-dyn', 0)
def meta(eids, cache):
    need = [e for e in eids if str(e) not in cache]
    for i in range(0, len(need), 30):
        try: d = get('https://www.fut.gg/api/fut/players/v2/27/?ids=' + ','.join(map(str, need[i:i+30])))['data']
        except Exception as ex: print('meta fail', ex, file=sys.stderr); continue
        got = set()
        for p in d:
            got.add(p['eaId']); cache[str(p['eaId'])] = {'n': p.get('commonName') or p.get('lastName'), 'o': p['overall'], 'r': p.get('rarityName')}
        for e in need[i:i+30]:
            if e not in got: cache[str(e)] = None   # non-player item, don't retry
        time.sleep(1.0)
def fmt(n): return f'{n:,}'
def main():
    c = CFG; hp = os.path.join(DATA, 'history.json'); H = jl(hp, {'pubs': [], 'p': {}})
    cache = jl(os.path.join(DATA, 'meta.json'), {}); sent = jl(os.path.join(DATA, 'alerted.json'), {})
    prices, pub = snapshot(c['platform'])
    if pub and pub in H['pubs']:
        print('feed unchanged, skip'); return
    cand = []
    for e, p in prices.items():
        hist = H['p'].get(str(e), [])
        if len(hist) >= c['min_samples'] and c['min_price'] <= p <= c['max_price']:
            med = statistics.median(hist)
            drop = (med - p) / med * 100
            profit = int(med * (1 - c['tax']) - p)
            if drop >= c['min_drop_pct'] and profit >= c['min_profit']:
                cand.append((e, p, int(med), round(-drop, 1), profit))
    cand.sort(key=lambda r: -r[4])
    # rolling update
    for e, p in prices.items():
        L = H['p'].setdefault(str(e), []); L.append(p); del L[:-c['history_len']]
    for k in [k for k in H['p'] if int(k) not in prices and len(H['p'][k]) and False]: pass
    H['pubs'] = (H['pubs'] + [pub])[-c['history_len']:]
    meta([r[0] for r in cand[:60]] + [e for e, _ in sorted(prices.items(), key=lambda kv: -kv[1])[:200]], cache)
    def row(e, p, med=None, chg=None, profit=None):
        m = cache.get(str(e)) or {}
        return {'id': e, 'price': p, 'name': m.get('n'), 'ovr': m.get('o'), 'rarity': m.get('r'), 'prev': med, 'chg': chg, 'profit': profit}
    snipes = [x for x in (row(*r) for r in cand) if x['name']][:40]
    top = [x for x in (row(e, p) for e, p in sorted(prices.items(), key=lambda kv: -kv[1])[:200]) if x['name']][:100]
    now = time.time()
    json.dump({'updated': int(now), 'platform': c['platform'].upper(), 'count': len(prices), 'samples': len(H['pubs']), 'snipes': snipes, 'top': top, 'cfg': c}, open(os.path.join(DATA, 'data.json'), 'w'), ensure_ascii=False)
    new = [s for s in snipes if now - sent.get(str(s['id']), 0) > c['realert_hours'] * 3600][:c['max_alerts']]
    lines = [f"🎯 {s['name']} ({s['ovr']}) {s['rarity']}\nالسعر الحالي: {fmt(s['price'])} | المتوسط: {fmt(s['prev'])} ({s['chg']}%)\nربح محتمل بعد الضريبة: {fmt(s['profit'])}" for s in new]
    open(os.path.join(DATA, 'alerts.txt'), 'w').write('\n\n'.join(lines))
    for s in new: sent[str(s['id'])] = now
    json.dump(sent, open(os.path.join(DATA, 'alerted.json'), 'w'))
    json.dump(H, open(hp, 'w')); json.dump(cache, open(os.path.join(DATA, 'meta.json'), 'w'), ensure_ascii=False)
    print(f"ok prices={len(prices)} samples={len(H['pubs'])} snipes={len(snipes)} new_alerts={len(new)}")
if __name__ == '__main__': main()
