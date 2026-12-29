import time, datetime as dt, json, pathlib
from zoneinfo import ZoneInfo
import akshare as ak
import pandas as pd

def retry(fn, tries=3, delay=1.0):
    """新浪接口偶发返回空内容或非 JSON，重试几次，比直接丢掉整只股票稳"""
    for i in range(tries):
        try:
            return fn()
        except Exception as e:
            if i == tries - 1:
                raise
            print("重试", i + 1, str(e)[:80])
            time.sleep(delay * (i + 1))

def pool_300():
    """新浪成份股页只有 290 个唯一代码（重复 10 行），优先用中证指数官网的 300 只"""
    try:
        c = ak.index_stock_cons_csindex(symbol="000300")
        return pd.DataFrame({"品种代码": c["成分券代码"].astype(str).str.zfill(6),
                             "品种名称": c["成分券名称"]}).drop_duplicates("品种代码")
    except Exception as e:
        print("中证成份股失败，改用新浪:", str(e)[:80])
        return ak.index_stock_cons(symbol="000300").drop_duplicates("品种代码")[["品种代码", "品种名称"]]

now = dt.datetime.now(ZoneInfo("Asia/Shanghai"))
START = (now - dt.timedelta(days=200)).strftime("%Y%m%d")
END = now.strftime("%Y%m%d")
try:
    pool = retry(pool_300, tries=4, delay=3)
except Exception as e:
    raise SystemExit(f"成份股获取失败，保留原网页：{str(e)[:80]}")
rows, skipped = [], []
for c, name in zip(pool["品种代码"], pool["品种名称"]):
    try:
        sym = ("sh" if c.startswith("6") else "sz") + c
        df = retry(lambda: ak.stock_zh_a_daily(symbol=sym, start_date=START, end_date=END, adjust="qfq"))
        if len(df) < 62:
            skipped.append(c)
            continue
        close, vol = df["close"], df["volume"]
        ret = close.pct_change()
        ma20, ma60 = close.rolling(20).mean(), close.rolling(60).mean()
        ratio = vol.iloc[-1] / vol.iloc[-21:-1].mean()
        tags = []
        if ratio >= 2: tags.append("放量")
        if close.iloc[-2] <= ma20.iloc[-2] and close.iloc[-1] > ma20.iloc[-1]: tags.append("突破20日线")
        if close.iloc[-2] <= ma60.iloc[-2] and close.iloc[-1] > ma60.iloc[-1]: tags.append("突破60日线")
        if abs(ret.iloc[-1]) > 2.5 * ret.iloc[-61:-1].std(): tags.append("波动异常")
        rows.append({"日期": str(df["date"].iloc[-1])[:10], "代码": c, "名称": name,
                     "收盘": round(close.iloc[-1], 2), "涨跌%": round(ret.iloc[-1] * 100, 2),
                     "量比": round(ratio, 2), "信号": " ".join(tags)})
    except Exception as e:
        print(c, "失败", str(e)[:80])
    time.sleep(0.3)

print("成功:", len(rows), "数据不足:", len(skipped), skipped[:10])
if len(rows) < 200:
    raise SystemExit("数据太少，保留原网页")

d = pd.DataFrame(rows)
latest = d["日期"].max()
d = d[d["日期"] == latest].drop(columns="日期")
hit = d[d["信号"] != ""].sort_values("量比", ascending=False)

# 给 detail.py 的中间数据，避免它再去解析 index.html
pathlib.Path("public").mkdir(exist_ok=True)
pathlib.Path("public/data.json").write_text(json.dumps(
    {"日期": latest, "异动": hit.to_dict("records"), "全部": d.sort_values("代码").to_dict("records")},
    ensure_ascii=False), encoding="utf-8")

html = f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A股观察</title>
<style>body{{font-family:sans-serif;margin:12px}}table{{border-collapse:collapse;font-size:13px;width:100%}}
td,th{{border:1px solid #ddd;padding:4px;text-align:left}}input{{width:100%;padding:8px;font-size:16px;box-sizing:border-box}}</style>
<h2>A股观察</h2><p>数据日期：{latest}　仅供观察，不是买卖建议。价格为前复权。</p>
<input placeholder="输入代码或名称查询" oninput="for(const r of document.querySelectorAll('tbody tr'))r.hidden=!r.textContent.includes(this.value.trim())">
<h3>今日异动（{len(hit)}）</h3>{hit.to_html(index=False)}
<h3>全部股票（{len(d)}）</h3>{d.sort_values("代码").to_html(index=False)}"""
pathlib.Path("public/index.html").write_text(html, encoding="utf-8")
