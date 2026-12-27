import datetime as dt, html, pathlib
from io import StringIO
import akshare as ak
import pandas as pd

page = pathlib.Path("public/index.html")
text = page.read_text(encoding="utf-8")
hit = pd.read_html(StringIO(text), converters={"代码": str})[0]
start = (dt.date.today() - dt.timedelta(days=500)).strftime("%Y%m%d")

def pattern(sym):
    df = ak.stock_zh_a_daily(symbol=sym, start_date=start, adjust="qfq")
    c, v = df["close"], df["volume"]
    last, out = c.iloc[-1], []
    for n in (20, 60, 120):
        out.append(f"{'高于' if last > c.tail(n).mean() else '低于'}{n}日线")
    if last > c.iloc[-61:-1].max():
        out.append("创60日收盘新高")
    out.append(f"距250日高点 {(last / c.tail(250).max() - 1):.1%}")
    out.append(f"量比 {v.iloc[-1] / v.iloc[-21:-1].mean():.2f}")
    return last, "；".join(out)

def basics(code, price):
    f = ak.stock_financial_abstract(symbol=code)
    f = f.drop_duplicates("指标").set_index("指标").drop(columns="选项")
    cols = sorted([x for x in f.columns if str(x).isdigit()], reverse=True)
    get = lambda k, d: pd.to_numeric(f.at[k, d], errors="coerce")
    now = next(d for d in cols if pd.notna(get("归母净利润", d)))
    years = [d for d in cols if d.endswith("1231")][:5]
    prev = str(int(now[:4]) - 1) + now[4:]
    def ttm(k):
        if now.endswith("1231"):
            return get(k, now)
        return get(k, now) + get(k, years[0]) - get(k, prev)
    eps, bvps = ttm("基本每股收益"), get("每股净资产", now)
    pe = price / eps if eps > 0 else None
    pb = price / bvps if bvps > 0 else None
    growth = get("归母净利润", now) / get("归母净利润", prev) - 1 if get("归母净利润", prev) > 0 else None
    roe = get("净资产收益率(ROE)", years[0])
    debt = get("资产负债率", now)
    profits = [get("归母净利润", y) for y in years]
    info = (f"财报期 {now}；市盈率 {f'{pe:.1f}' if pe else '亏损/缺失'}；"
            f"市净率 {f'{pb:.2f}' if pb else '缺失'}；上年ROE {roe:.1f}%；"
            f"净利润同比 {f'{growth:.1%}' if growth is not None else '无法计算'}；资产负债率 {debt:.1f}%")
    checks = {
        "市盈率≤15": bool(pe and pe <= 15),
        "市盈率×市净率≤22.5": bool(pe and pb and pe * pb <= 22.5),
        "近5年年报都盈利": len(profits) == 5 and all(p > 0 for p in profits),
        "5年利润增长": len(profits) == 5 and profits[0] > profits[-1],
    }
    return info, checks

def news(code):
    n = ak.stock_news_em(symbol=code).sort_values("发布时间", ascending=False).head(3)
    return "".join(
        f'<li><a href="{html.escape(str(r["新闻链接"]))}">{html.escape(str(r["新闻标题"]))}</a> '
        f'{str(r["发布时间"])[:10]}</li>' for _, r in n.iterrows())

cards = []
for _, r in hit.iterrows():
    code = r["代码"].zfill(6)
    sym = ("sh" if code.startswith("6") else "sz") + code
    price, shape, info, verdict, items = None, "暂缺", "暂缺", "数据不足，无法判断", "<li>暂缺</li>"
    try:
        price, shape = pattern(sym)
        info, checks = basics(code, price)
        score = sum(checks.values())
        label = {4: "符合全部条件，可进一步研究", 3: "符合多数条件，可进一步研究"}.get(score, "不符合防御型标准，宜谨慎")
        marks = "；".join(f"{'✅' if ok else '❌'}{k}" for k, ok in checks.items())
        verdict = f"{score}/4，{label}<br>{marks}"
    except Exception as e:
        print(code, "财务失败", e)
    try:
        items = news(code) or "<li>无</li>"
    except Exception as e:
        print(code, "新闻失败", e)
    cards.append(f"<details><summary><b>{r['名称']} {code}</b></summary>"
                 f"<p><b>形态：</b>{shape}</p><p><b>基本面：</b>{info}</p>"
                 f"<p><b>格雷厄姆简化检查：</b>{verdict}</p><p><b>最新动态：</b></p><ul>{items}</ul></details>")

block = ("<h3>个股详情（点名称展开）</h3><p>参考《聪明的投资者》的防御型思路做的简化筛选，"
         "未检查分红和流动比率，银行、保险、券商需另看行业指标。不是买卖建议。</p>" + "".join(cards))
page.write_text(text.replace("<h3>全部股票", block + "<h3>全部股票", 1), encoding="utf-8")
