"""行情数据层：腾讯行情 + 日线 + 基金净值（带内存缓存）。"""
import json
import threading
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

import pandas as pd

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

QUOTE_TTL = 15
KLINE_TTL = 600          # 收盘后：10 分钟
KLINE_TTL_LIVE = 60      # 盘中：1 分钟（尾盘决策要新数据）
NAV_TTL = 1800

_cache: dict = {}
_lock = threading.Lock()


def is_trading_now() -> bool:
    now = datetime.now()
    m = now.hour * 60 + now.minute
    return (9 * 60 + 25) <= m <= (11 * 60 + 30) or (13 * 60) <= m <= (15 * 60 + 5)


def _ttl_for(kind: str) -> float:
    if kind == "q":
        return QUOTE_TTL
    if kind == "k":
        return KLINE_TTL_LIVE if is_trading_now() else KLINE_TTL
    if kind == "n":
        return NAV_TTL
    return 60


def _cache_get(key):
    with _lock:
        item = _cache.get(key)
    if not item:
        return None
    ts, val = item
    kind = key[0] if isinstance(key, tuple) else ""
    if time.time() - ts > _ttl_for(kind):
        return None
    return val


def _cache_set(key, val):
    with _lock:
        _cache[key] = (time.time(), val)


def today():
    return date.today()


def session_frac() -> float:
    """当前时刻已走完全天交易时间的比例（盘中量能折算用）。"""
    now = datetime.now()
    m = now.hour * 60 + now.minute
    if m < 570:      # 9:30 前
        return 0.0
    if m <= 690:     # 11:30
        e = m - 570
    elif m < 780:    # 午休
        e = 120
    elif m <= 900:   # 15:00
        e = 120 + (m - 780)
    else:
        e = 240
    return max(0.0, min(e, 240)) / 240.0


def _sym(code: str) -> str:
    return f"{'sh' if code[0] in '569' else 'sz'}{code}"


def _get(url: str, encoding: str = "utf-8", referer: str = "https://gu.qq.com/") -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer})
    return urllib.request.urlopen(req, timeout=12).read().decode(encoding, "ignore")


def get_quotes(codes: list) -> dict:
    """返回 {code: {name, price, prev, chg, high, low, turnover, amount, amp, liangbi, time}}"""
    key = ("q", tuple(sorted(codes)))
    cached = _cache_get(key)
    if cached is not None:
        return cached

    out = {}
    for i in range(0, len(codes), 30):
        chunk = codes[i:i + 30]
        url = "https://qt.gtimg.cn/q=" + ",".join(_sym(c) for c in chunk)
        try:
            txt = _get(url, encoding="gbk")
        except Exception:
            continue
        for line in txt.split(";"):
            if "~" not in line:
                continue
            p = line.split("~")
            if len(p) < 50 or not p[2]:
                continue
            try:
                price = float(p[3])
            except ValueError:
                continue
            if price <= 0:          # 停牌
                continue
            out[p[2]] = {
                "name": p[1], "price": price, "prev": float(p[4] or 0),
                "open": float(p[5] or 0), "chg": float(p[32] or 0),
                "volume": float(p[6] or 0),
                "high": float(p[33] or 0), "low": float(p[34] or 0),
                "amount": float(p[37] or 0), "turnover": float(p[38] or 0),
                "amp": float(p[43] or 0), "liangbi": float(p[49] or 0),
                "time": p[30],
                # 五档盘口：买一~买五在 p[9..18]，卖一~卖五在 p[19..28]
                "bid1": float(p[9] or 0), "ask1": float(p[19] or 0),
                "bid": [[float(p[9 + 2 * i] or 0), float(p[10 + 2 * i] or 0)] for i in range(5)],
                "ask": [[float(p[19 + 2 * i] or 0), float(p[20 + 2 * i] or 0)] for i in range(5)],
            }
    if out:
        _cache_set(key, out)
    return out


_kline_block_until = 0.0
_kline_fail_streak = 0

KLINE_HOSTS = [
    "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param={sym},day,,,{n},qfq",
    "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,,,{n},qfq",
]

KDIR = Path(__file__).resolve().parents[1] / "data" / "kline"


def _disk_load(code: str):
    p = KDIR / f"{code}.csv"
    if not p.exists():
        return None
    try:
        df = pd.read_csv(p, parse_dates=["date"], index_col="date")
        if len(df) == 0:
            return None
        return df
    except Exception:
        return None


def _disk_save(code: str, df: pd.DataFrame) -> None:
    # 盘中不写盘：此时最后一根 K 线是"半天的"，写进去会被当成当天收盘价，
    # 导致收盘后所有信号都用错数据（2026-11-11 华能水电就是这么错的）。
    if is_trading_now():
        return
    try:
        KDIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(KDIR / f"{code}.csv", encoding="utf-8-sig")
    except Exception:
        pass


def _disk_fresh(df: pd.DataFrame, code: str = "") -> bool:
    """收盘后要求：最后一根是今天，且文件是收盘后（15:30 之后）写的。"""
    if df is None or len(df) == 0:
        return False
    now = datetime.now()
    minutes = now.hour * 60 + now.minute
    last = df.index[-1].date()
    if minutes >= 15 * 60 + 35:
        if last != today():
            return False
        # 关键：文件必须在收盘后写。盘中写入的是残缺日线，不能用。
        if code:
            try:
                mt = datetime.fromtimestamp((KDIR / f"{code}.csv").stat().st_mtime)
                return mt.hour * 60 + mt.minute >= 15 * 60 + 30 and mt.date() == now.date()
            except Exception:
                return False
        return True
    if minutes < 9 * 60 + 30:            # 开盘前
        return (today() - last).days <= 4
    return False                          # 盘中不用磁盘缓存


def get_kline(code: str, n: int = 250) -> pd.DataFrame:
    """日线（前复权）。内存 → 磁盘 → 网络，逐级回退。

    熔断只在"连续多次网络异常"时触发。某只票没有数据（停牌/新股）是正常情况，
    不能让它把后面上百只票全挡掉。
    """
    global _kline_block_until, _kline_fail_streak
    key = ("k", code, n)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    disk = _disk_load(code)
    if _disk_fresh(disk, code):
        _cache_set(key, disk)
        return disk

    empty = pd.DataFrame(columns=["date", "open", "close", "high", "low", "volume"])
    if time.time() < _kline_block_until:
        return disk if disk is not None else empty

    sym = _sym(code)
    rows = []
    network_err = False
    for host in KLINE_HOSTS:
        try:
            j = json.loads(_get(host.format(sym=sym, n=n)))
            block = j.get("data", {}).get(sym, {})
            rows = block.get("qfqday") or block.get("day") or []
            network_err = False
            if rows:
                break
        except Exception:
            network_err = True
            continue

    if network_err and not rows:
        _kline_fail_streak += 1
        if _kline_fail_streak >= 5:      # 连续 5 次才认为是真挂了
            _kline_block_until = time.time() + 15
            _kline_fail_streak = 0
        return disk if disk is not None else empty

    _kline_fail_streak = 0
    df = empty
    if rows:
        df = pd.DataFrame([r[:6] for r in rows],
                          columns=["date", "open", "close", "high", "low", "volume"])
        df["date"] = pd.to_datetime(df["date"])
        for c in ["open", "close", "high", "low", "volume"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.dropna(subset=["close"]).set_index("date").sort_index()
        _cache_set(key, df)      # 只在成功时缓存，避免把"限流空结果"写进缓存
        _disk_save(code, df)     # 落盘，同一天不用再请求
    return df


def index_bull() -> dict:
    """大盘状态：沪深300 是否在 MA60 上方，以及近 20 日涨跌。
    """
    key = ("i", "bull")
    cached = _cache_get(key)
    if cached is not None:
        return cached
    out = {"bull": True, "idx20": 0.0, "close": 0.0, "ma60": 0.0}
    try:
        k = get_kline("510300", n=250)
        close = k["close"]
        if len(close) >= 61:
            c = float(close.iloc[-1])
            ma60 = float(close.iloc[-60:].mean())
            prev20 = float(close.iloc[-21]) if len(close) >= 21 else c
            out = {"bull": c > ma60, "idx20": c / prev20 - 1 if prev20 else 0.0,
                   "close": round(c, 3), "ma60": round(ma60, 3)}
    except Exception:
        pass
    _cache_set(key, out)
    return out


def get_nav(code: str):
    """最新单位净值（用于 ETF 溢价），返回 (nav, date) 或 (None, None)。"""
    key = ("n", code)
    cached = _cache_get(key)
    if cached is not None:
        return cached
    try:
        import datafeed
        df = datafeed.fetch_fund(code)
        val = (float(df["nav"].iloc[-1]), df.index[-1].strftime("%Y-%m-%d"))
    except Exception:
        val = (None, None)
    _cache_set(key, val)
    return val


def get_minute_raw(code: str) -> dict:
    """分时原始数据。第一个点（09:30）的累计量就是集合竞价成交量。"""
    key = ("m", code, str(today()))
    cached = _cache_get(key)
    if cached is not None:
        return cached

    sym = _sym(code)
    hosts = [
        f"https://proxy.finance.qq.com/ifzqgtimg/appstock/app/minute/query?code={sym}",
        f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={sym}",
    ]
    j = None
    for url in hosts:
        try:
            j = json.loads(_get(url))
            if (j.get("data") or {}).get(sym):
                break
        except Exception:
            j = None
    if not j:
        return {"points": [], "first_vol": 0.0, "first_amt": 0.0, "prev": None}

    block = (j.get("data") or {}).get(sym) or {}
    rows = ((block.get("data") or {}).get("data")) or []
    prev = None
    try:
        qt = (block.get("qt") or {}).get(sym) or []
        if len(qt) > 4:
            prev = float(qt[4])
    except Exception:
        pass

    pts, first_vol, first_amt = [], 0.0, 0.0
    for i, r in enumerate(rows):
        parts = r.split()
        if len(parts) < 4:
            continue
        try:
            t, price = parts[0], float(parts[1])
            vol, amt = float(parts[2]), float(parts[3])
        except ValueError:
            continue
        avg = amt / (vol * 100) if vol > 0 else price
        pts.append([f"{t[:2]}:{t[2:]}", round(price, 2), round(avg, 3)])
        if i == 0:
            first_vol, first_amt = vol, amt

    out = {"points": pts, "first_vol": first_vol, "first_amt": first_amt, "prev": prev}
    if pts:
        _cache_set(key, out)
    return out


def snapshot(codes: list) -> list:
    """一次性取行情 + 日线，返回原始数据行。"""
    quotes = get_quotes(codes)
    out = []
    for code in codes:
        q = quotes.get(code)
        if not q:
            continue
        k = get_kline(code)
        out.append({"code": code, **q, "kline": k})
    return out
