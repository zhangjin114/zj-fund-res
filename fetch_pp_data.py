# -*- coding: utf-8 -*-
"""抓取永久投资组合所需的月线前复权数据，生成 pp_data.js

数据源策略：东方财富优先（push2his 历史K线，人民币/美股均含分红前复权）；
东方财富接口不可用时，自动降级到腾讯行情。
  - 人民币腿：腾讯返回前复权月线(qfqmonth)，口径一致、正确。
  - 美股腿：腾讯月线不含分红（价格未复权），收益会偏低；meta 中会标注。

用法：python fetch_pp_data.py [--out 输出文件]
"""
import json, sys, time, urllib.request

UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}
TX_UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"}

INSTRUMENTS = {
    # key: (东财 secid, 腾讯代码, 名称, 代码, 币种)
    "cn_stock":      ("1.510300", "sh510300", "沪深300ETF(华泰柏瑞)", "510300", "CNY"),
    "cn_cash":       ("1.511880", "sh511880", "银华日利货币ETF", "511880", "CNY"),
    "cn_gold":       ("1.518880", "sh518880", "华安黄金ETF", "518880", "CNY"),
    "cn_bond_proxy": ("1.511010", "sh511010", "国债ETF国泰(5年期, 2013-2023代理)", "511010", "CNY"),
    "cn_bond_cur":   ("1.511090", "sh511090", "30年国债ETF(鹏扬)", "511090", "CNY"),
    "us_stock":      ("107.SPY",  "usSPY.AM", "标普500 ETF(SPDR)", "SPY", "USD"),
    "us_cash":       ("107.BIL",  "usBIL.AM", "1-3月美债ETF(SPDR)", "BIL", "USD"),
    "us_bond":       ("107.EDV",  "usEDV.AM", "超长期国债ETF(Vanguard)", "EDV", "USD"),
    "us_gold":       ("107.GLD",  "usGLD.AM", "黄金ETF(SPDR)", "GLD", "USD"),
}

START = "2013-07-31"  # 黄金ETF 518880 成立后的首个完整月，四腿齐全


def fetch_em(secid):
    """东方财富历史K线：月线、前复权（人民币/美股均含分红）。返回 date -> close。"""
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?"
           "secid=%s&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58"
           "&klt=103&fqt=1&beg=20130101&end=20500101&lmt=2000" % secid)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode("utf-8"))
    klines = (j.get("data") or {}).get("klines") or []
    if not klines:
        raise ValueError("empty klines")
    return {p[0]: float(p[2]) for p in (ln.split(",") for ln in klines)}


def fetch_tx(sym):
    """腾讯行情月线：人民币腿返回前复权(qfqmonth)，美股腿返回原始价(month，不含分红)。"""
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param="
           "%s,month,2013-01-01,2050-12-31,600,qfq" % sym)
    req = urllib.request.Request(url, headers=TX_UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode("utf-8"))
    node = (j.get("data") or {}).get(sym) or {}
    rows = node.get("qfqmonth") or node.get("month") or []
    if not rows:
        raise ValueError("empty tx rows")
    return {r[0]: float(r[2]) for r in rows}


def fetch_instrument(key):
    """东财优先，失败降级腾讯。返回 (date->close, 数据源)。"""
    secid, tx_sym, label, code, ccy = INSTRUMENTS[key]
    try:
        return fetch_em(secid), "东财"
    except Exception:
        pass
    try:
        return fetch_tx(tx_sym), "腾讯"
    except Exception as e:
        raise RuntimeError("%s(%s) 东财与腾讯均失败: %s" % (key, code, e))


def main():
    out_path = "pp_data.js"
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]

    raw, src = {}, {}
    for key in INSTRUMENTS:
        raw[key], src[key] = fetch_instrument(key)
        print("%-14s %-5s %4d bars  %s .. %s" % (
            key, INSTRUMENTS[key][3], len(raw[key]), min(raw[key]), max(raw[key])))
        time.sleep(0.3)

    # 拼接人民币债券腿：2013-2023 用 511010，2023-06 起用 511090（比值无缝拼接）
    bond = dict(raw["cn_bond_proxy"])
    cur = raw["cn_bond_cur"]
    splice = min(cur.keys())
    ratio = bond[splice] / cur[splice]
    for d, c in cur.items():
        bond[d] = c * ratio
    raw["cn_bond"] = bond
    print("cn_bond stitched @ %s ratio=%.6f  %s .. %s" % (splice, ratio, min(bond), max(bond)))

    canonical = ["cn_stock", "cn_bond", "cn_cash", "cn_gold",
                 "us_stock", "us_bond", "us_cash", "us_gold"]

    all_dates = set()
    for k in canonical:
        all_dates |= set(raw[k].keys())
    master = sorted(d for d in all_dates if d >= START)

    series = {}
    for k in canonical:
        if k == "cn_bond":
            label, code, ccy = "30年国债ETF(鹏扬)", "511090", "CNY"
        else:
            _, _, label, code, ccy = INSTRUMENTS[k]
        d = raw[k]
        ks = sorted(d.keys())
        closes = []
        j = 0
        last = None
        for m in master:
            while j < len(ks) and ks[j] <= m:
                last = d[ks[j]]
                j += 1
            closes.append(last)
        rets = [round(closes[i] / closes[i - 1] - 1.0, 6) for i in range(1, len(closes))]
        series[k] = {
            "key": k, "label": label, "code": code, "ccy": ccy,
            "returns": rets,
            "lastClose": closes[-1],
        }
        print("%-9s %-6s 最后收盘 %.4f  月数 %d" % (k, code, closes[-1], len(rets)))

    us_tx = [INSTRUMENTS[k][3] for k in ("us_stock", "us_cash", "us_bond", "us_gold")
             if src[k] == "腾讯"]
    note = ("人民币债券腿 2013-05~2023-05 用 511010 国债ETF(5年期)代理, "
            "2023-06 起用 511090 30年国债ETF, 比值拼接。")
    if us_tx:
        note += " 注意：美股腿 %s 本次来自腾讯(不含分红, 收益偏低)。" % ",".join(us_tx)

    meta = {
        "asOf": master[-1],
        "start": START,
        "source": "月线 · 前复权收盘（东财优先 / 腾讯降级）",
        "fxUSDCNY": 7.15,
        "note": note,
        "us_note": "美元现金腿用 BIL(1-3月美债), 债券腿用 EDV(超长期国债, 久期长于 TLT), 均为 2013 年起完整月线。",
    }

    out = {"meta": meta, "months": master, "series": series}
    js = "window.PP_DATA = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(js)
    print("written %s  %d months, %d bytes" % (out_path, len(master), len(js.encode("utf-8"))))


if __name__ == "__main__":
    main()
