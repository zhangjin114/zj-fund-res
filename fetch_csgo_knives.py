# -*- coding: utf-8 -*-
"""抓取 CS2 刀皮近一年价格走势 -> csgo_knives.js

数据源：
  现价/样本：TastyRock 公开 API  GET /api/public/prices/730 （Steam 最低价，USD 美分）
  历史走势：OpenSkin 公共 API    POST /v1/history/batch   （marketplace=steam, daily, 一年）
样本：Steam 现价折人民币在 500-3000 元的刀皮，按 Steam 成交量取前 MAX_ITEMS 个。
汇率：USD -> CNY 固定 7.15。OpenSkin 偶发超时，脚本带重试 + 本地缓存。
"""
import urllib.request, json, os, time
from datetime import date, timedelta

CACHE = '_csgo_cache'
os.makedirs(CACHE, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0'}

RATE = 7.15
TODAY = date(2026, 12, 29)
FROM = TODAY - timedelta(days=365)
PRICE_MIN, PRICE_MAX = 500, 3000
MAX_ITEMS = 150
KNIFE_KW = ['Knife', 'Bayonet', 'Karambit', 'Shadow Daggers']


def post_json(url, payload, timeout=90, tries=10, tag=''):
    data = json.dumps(payload).encode()
    h = dict(UA); h['Content-Type'] = 'application/json'
    for i in range(tries):
        try:
            t0 = time.time()
            r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout)
            b = r.read()
            print('  [ok] %s %.1fs %d bytes' % (tag or url, time.time() - t0, len(b)), flush=True)
            return json.loads(b.decode('utf-8', 'ignore'))
        except Exception as e:
            print('  [retry %d] %s %s' % (i + 1, tag or url, type(e).__name__), flush=True)
            time.sleep(2 + i * 0.5)
    raise RuntimeError('failed ' + (tag or url))


WEAPON_CN = {
    'Karambit': '爪子刀', 'M9 Bayonet': 'M9 刺刀', 'Bayonet': '刺刀', 'Flip Knife': '折叠刀',
    'Gut Knife': '穿肠刀', 'Huntsman Knife': '猎杀者匕首', 'Falchion Knife': '弯刀',
    'Bowie Knife': '鲍伊猎刀', 'Butterfly Knife': '蝴蝶刀', 'Shadow Daggers': '暗影双匕',
    'Paracord Knife': '系绳匕首', 'Survival Knife': '求生匕首', 'Ursus Knife': '熊刀',
    'Navaja Knife': '折刀', 'Stiletto Knife': '短剑', 'Talon Knife': '锯齿爪刀',
    'Classic Knife': '海豹短刀', 'Nomad Knife': '流浪者匕首', 'Skeleton Knife': '骷髅匕首',
    'Kukri Knife': '廓尔喀刀',
}
WEAR_CN = {
    'Factory New': '崭新出厂', 'Minimal Wear': '略有磨损', 'Field-Tested': '久经沙场',
    'Well-Worn': '破损不堪', 'Battle-Scarred': '战痕累累',
}
SKIN_CN = {
    'Doppler': '多普勒', 'Gamma Doppler': '伽马多普勒', 'Marble Fade': '大理石渐变',
    'Tiger Tooth': '虎牙', 'Crimson Web': '深红之网', 'Fade': '渐变之色', 'Slaughter': '屠夫',
    'Case Hardened': '表面淬火', 'Blue Steel': '蓝钢', 'Stained': '锈蚀', 'Night': '夜色',
    'Ultraviolet': '紫外线', 'Damascus Steel': '大马士革钢', 'Rust Coat': '锈迹斑斑',
    'Black Laminate': '黑色层压板', 'Bright Water': '澄澈之水', 'Freehand': '自由之手',
    'Autotronic': '自动强化', 'Lore': '传说', 'Boreal Forest': '森林 DDPAT', 'Scorched': '焦炭',
    'Safari Mesh': '狩猎网格', 'Urban Masked': '都市伪装', 'Night Stripe': '夜色条纹',
    'Forest DDPAT': '森林 DDPAT', 'Emerald': '绿宝石', 'Black Pearl': '黑珍珠',
    'Ruby': '红宝石', 'Sapphire': '蓝宝石',
}


def parse_name(n):
    st = 'StatTrak' in n
    s = n.replace('StatTrak™ ', '').replace('StatTrak ', '').replace('★ ', '').replace('★', '')
    if ' | ' in s:
        weapon, skin = s.split(' | ', 1)
    else:
        weapon, skin = s, ''
    wear = ''
    if skin.endswith(')') and '(' in skin:
        i = skin.rfind('(')
        wear = skin[i + 1:-1]
        skin = skin[:i].strip()
    return st, weapon.strip(), skin.strip(), wear.strip()


def to_cn(n):
    st, weapon, skin, wear = parse_name(n)
    cw = WEAPON_CN.get(weapon, weapon)
    cs = SKIN_CN.get(skin, skin)
    ce = WEAR_CN.get(wear, wear)
    return (('暗金 ' if st else '') + cw + (' | ' + cs if cs else '') + (' (' + ce + ')' if ce else ''))


def main():
    pj = json.load(open(os.path.join(CACHE, 'tasty_prices_730.json'), encoding='utf-8'))
    items = pj.get('items') or []
    kn = [x for x in items if '★' in x['market_hash_name'] and any(k in x['market_hash_name'] for k in KNIFE_KW)
          and isinstance(x.get('price_cents'), (int, float))]
    cand = [x for x in kn if PRICE_MIN <= x['price_cents'] / 100 * RATE <= PRICE_MAX]
    cand.sort(key=lambda x: -(x.get('volume') or 0))
    cand = cand[:MAX_ITEMS]
    names = [x['market_hash_name'] for x in cand]
    print('knives with price:', len(kn), '| in range:', sum(1 for x in kn if PRICE_MIN <= x['price_cents'] / 100 * RATE <= PRICE_MAX),
          '| picked:', len(names), flush=True)

    hp = os.path.join(CACHE, 'openskin_history_steam.json')
    if os.path.exists(hp):
        hj = json.load(open(hp, encoding='utf-8'))
    else:
        hj = post_json('https://api.openskin.dev/v1/history/batch', {
            'items': names, 'marketplace': 'steam', 'interval': 'daily',
            'from': FROM.isoformat(), 'to': TODAY.isoformat()
        }, timeout=120, tries=12, tag='history/batch(%d)' % len(names))
        json.dump(hj, open(hp, 'w', encoding='utf-8'), ensure_ascii=False)
    hdata = hj.get('data') or {}
    print('history returned for', len(hdata), 'items', flush=True)

    dates = [(FROM + timedelta(days=i)).isoformat() for i in range((TODAY - FROM).days + 1)]
    didx = {d: i for i, d in enumerate(dates)}

    def clean(ser):
        """剔除 1-2 天的异常尖峰：该日值偏离相邻 ±7 天中位数 2.5 倍以上则视为异常。"""
        n = len(ser)
        out = [None] * n
        for i, v in enumerate(ser):
            if v is None:
                continue
            nb = [ser[j] for j in range(max(0, i - 7), min(n, i + 8)) if j != i and ser[j] is not None]
            if len(nb) >= 3:
                nb.sort()
                med = nb[len(nb) // 2]
                if med > 0 and (v > med * 2.5 or v < med / 2.5):
                    continue
            out[i] = v
        return out

    out_items = []
    for x in cand:
        name = x['market_hash_name']
        arr = hdata.get(name) or []
        ser = [None] * len(dates)
        for p in arr:
            ts = p.get('timestamp') or ''
            d = ts[:10]
            if d in didx and p.get('price') is not None:
                ser[didx[d]] = p['price'] * RATE
        ser = clean(ser)
        # 为了对齐，先对缺失日用前值/后值填充
        last = None
        for i, v in enumerate(ser):
            if v is None:
                ser[i] = last
            else:
                last = v
            if ser[i] is not None:
                ser[i] = round(ser[i])
        nxt = None
        for i in range(len(ser) - 1, -1, -1):
            if ser[i] is None:
                ser[i] = nxt
            else:
                nxt = ser[i]
        vals = [v for v in ser if v is not None]
        if len(vals) < 30:
            continue
        first, lastv = vals[0], vals[-1]
        st, weapon, skin, wear = parse_name(name)
        out_items.append({
            'n': name,
            'cn': to_cn(name),
            'w': weapon,
            'wc': WEAPON_CN.get(weapon, weapon),
            'e': wear,
            'ec': WEAR_CN.get(wear, wear),
            'st': 1 if st else 0,
            'p': lastv,
            'chg': round((lastv / first - 1) * 100, 1) if first else None,
            'hi': max(vals), 'lo': min(vals),
            'vol': x.get('volume') or 0,
            's': ser,
        })
    print('items with history:', len(out_items), flush=True)

    out = {
        'meta': {
            'asOf': TODAY.isoformat(), 'from': dates[0], 'to': dates[-1],
            'priceMin': PRICE_MIN, 'priceMax': PRICE_MAX, 'rate': RATE,
            'source': 'TastyRock 现价 + OpenSkin 一年 Steam 日线（折人民币 %.2f）' % RATE,
            'note': '样本：Steam 现价折人民币 500-3000 元的刀皮，按 Steam 成交量取前 %d。走势为 Steam 每日最低价折人民币，缺失日以前值填充。仅供参考。' % MAX_ITEMS,
        },
        'dates': dates,
        'items': out_items,
    }
    js = 'window.CSGO_KNIVES = ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n'
    open('csgo_knives.js', 'w', encoding='utf-8').write(js)
    print('written csgo_knives.js', len(js.encode('utf-8')), 'bytes', flush=True)


if __name__ == '__main__':
    main()
