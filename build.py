import time, datetime as dt, pathlib
from zoneinfo import ZoneInfo
import akshare as ak
import pandas as pd

now = dt.datetime.now(ZoneInfo("Asia/Shanghai"))
START = (now - dt.timedelta(days=200)).strftime("%Y%m%d")
END = now.strftime("%Y%m%d")
pool = ak.index_stock_cons(symbol="000300").drop_duplicates("品种代码")
rows = []
for c, name in zip(pool["品种代码"], pool["品种名称"]):
    try:
        sym = ("sh" if c.startswith("6") else "sz") + c
        df = ak.stock_zh_a_daily(symbol=sym, start_date=START, end_date=END, adjust="qfq")
        if len(df) < 62:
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

print("成功:", len(rows))
if len(rows) < 200:
    raise SystemExit("数据太少，保留原网页")

d = pd.DataFrame(rows)
latest = d["日期"].max()
d = d[d["日期"] == latest].drop(columns="日期")
hit = d[d["信号"] != ""].sort_values("量比", ascending=False)

html = f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A股观察</title>
<style>body{{font-family:sans-serif;margin:12px}}table{{border-collapse:collapse;font-size:13px;width:100%}}
td,th{{border:1px solid #ddd;padding:4px;text-align:left}}input{{width:100%;padding:8px;font-size:16px;box-sizing:border-box}}</style>
<h2>A股观察</h2><p>数据日期：{latest}　仅供观察，不是买卖建议。价格为前复权。</p>
<input placeholder="输入代码或名称查询" oninput="for(const r of document.querySelectorAll('tbody tr'))r.hidden=!r.textContent.includes(this.value.trim())">
<h3>今日异动（{len(hit)}）</h3>{hit.to_html(index=False)}
<h3>全部股票（{len(d)}）</h3>{d.sort_values("代码").to_html(index=False)}"""
pathlib.Path("public").mkdir(exist_ok=True)
pathlib.Path("public/index.html").write_text(html, encoding="utf-8")
