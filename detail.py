import datetime as dt, html, json, pathlib
import akshare as ak
import pandas as pd

COLS = ["代码", "名称", "收盘", "涨跌%", "量比", "信号"]
data = json.loads(pathlib.Path("public/data.json").read_text(encoding="utf-8"))
hit = pd.DataFrame(data["异动"], columns=COLS)
full = pd.DataFrame(data["全部"], columns=COLS)
day = data["日期"]
page = pathlib.Path("public/index.html")
start = (dt.date.today() - dt.timedelta(days=500)).strftime("%Y%m%d")

RULES = {"银行": "银行", "保险": "人保 平安 太保 人寿 新华保险", "券商": "证券 申万宏源 中金公司",
         "稀土": "稀土", "能源电力": "石油 石化 神华 煤 核电 电力 能源 燃气", "有色钢铁": "铜 铝 黄金 钢 锂 钴 钼",
         "汽车": "汽车 比亚迪", "通信": "移动 电信 联通 通信", "交通运输": "铁路 航空 港 高速 海控",
         "家电": "电器 美的 海尔", "酒类食品": "茅台 五粮液 汾酒 老窖 啤酒 伊利", "医药": "药 医 生物", "半导体": "芯 微 半导体"}

def sector(code, name):
    for group, words in RULES.items():
        if any(w in name for w in words.split()):
            return group
    try:
        return str(ak.stock_profile_cninfo(symbol=code)["所属行业"].iloc[0])
    except Exception:
        return "其他"

def technical(code):
    sym = ("sh" if code.startswith("6") else "sz") + code
    df = ak.stock_zh_a_daily(symbol=sym, start_date=start, adjust="qfq")
    c, v = df["close"], df["volume"]
    last, y = c.iloc[-1], c.tail(250)
    diff = c.diff().tail(14)
    moves = diff.abs().sum()
    rows = {f"{n}日均线": f"{c.tail(n).mean():.2f}（{'上方' if last > c.tail(n).mean() else '下方'}）" for n in (5, 20, 60, 120)}
    rows.update({f"近{n}日涨跌": f"{last / c.iloc[-n-1] - 1:.1%}" for n in (5, 20, 60)})
    rows["量比20日"] = f"{v.iloc[-1] / v.iloc[-21:-1].mean():.2f}"
    rows["RSI(14，简单算法)"] = f"{diff.clip(lower=0).sum() / moves * 100:.0f}" if moves else "—"
    rows["年化波动率"] = f"{c.pct_change().tail(60).std() * 15.6:.0%}"
    rows["250日区间位置"] = f"{(last - y.min()) / (y.max() - y.min()):.0%}"
    rows["距250日高点"] = f"{last / y.max() - 1:.1%}"
    rows["60日新高"] = "是" if last > c.iloc[-61:-1].max() else "否"
    return last, rows

def fundamental(code, price, financial):
    f = ak.stock_financial_abstract(symbol=code).drop_duplicates("指标").set_index("指标").drop(columns="选项")
    cols = sorted([x for x in f.columns if str(x).isdigit()], reverse=True)
    def get(k, d):
        return pd.to_numeric(f.at[k, d], errors="coerce") if k in f.index and d in f.columns else float("nan")
    now = next(d for d in cols if pd.notna(get("归母净利润", d)))
    ys = [d for d in cols if d.endswith("1231")][:5]
    prev = str(int(now[:4]) - 1) + now[4:]
    eps = get("基本每股收益", now)
    if not now.endswith("1231"):
        eps += get("基本每股收益", ys[0]) - get("基本每股收益", prev)
    bv = get("每股净资产", now)
    pe = price / eps if eps > 0 else float("nan")
    pb = price / bv if bv > 0 else float("nan")
    roe = [get("净资产收益率(ROE)", y) for y in ys]
    profit = [get("归母净利润", y) for y in ys]
    def grow(k):
        a, b = get(k, now), get(k, prev)
        return a / b - 1 if b > 0 else float("nan")
    gross, debt = get("毛利率", now), get("资产负债率", now)
    cash = get("经营现金流量净额", ys[0]) / profit[0] if profit[0] > 0 else float("nan")
    fmt = lambda x, p="{:.1f}": "缺失" if pd.isna(x) else p.format(x)
    rows = {"财报期": now, "市盈率": fmt(pe), "市净率": fmt(pb, "{:.2f}"),
            "营收同比": fmt(grow("营业总收入"), "{:.1%}"), "净利润同比": fmt(grow("归母净利润"), "{:.1%}"),
            "毛利率": fmt(gross, "{:.1f}%"), "净利率": fmt(get("销售净利率", now), "{:.1f}%"),
            "资产负债率": fmt(debt, "{:.1f}%"), "经营现金流/净利润": fmt(cash, "{:.2f}"),
            "近年ROE": " / ".join(f"{y[:4]}: {fmt(r)}%" for y, r in zip(ys, roe))}
    def check(x, ok):
        return None if pd.isna(x) else bool(ok)
    five = len(ys) == 5 and not any(pd.isna(x) for x in profit)
    graham = {"市盈率≤15": check(pe, pe <= 15), "市盈率×市净率≤22.5": check(pe * pb, pe * pb <= 22.5),
              "近5年都盈利": all(p > 0 for p in profit) if five else None,
              "5年利润增长": profit[0] > profit[-1] if five else None}
    buffett = {"近5年ROE都≥15%": all(r >= 15 for r in roe) if len(roe) == 5 and not any(pd.isna(r) for r in roe) else None,
               "5年利润增长": graham["5年利润增长"]}
    if not financial:
        buffett.update({"毛利率≥40%": check(gross, gross >= 40), "负债率≤50%": check(debt, debt <= 50),
                        "现金流≥净利润": check(cash, cash >= 1)})
    return rows, graham, buffett

def table(rows):
    return "<table>" + "".join(f"<tr><td>{k}</td><td>{html.escape(str(v))}</td></tr>" for k, v in rows.items()) + "</table>"

def score(title, checks):
    marks = "<br>".join(f"{'➖' if v is None else '✅' if v else '❌'} {k}" for k, v in checks.items())
    known = [v for v in checks.values() if v is not None]
    return f"<h4>{title}：{sum(known)}/{len(known)}</h4><p>{marks}</p>"

full["分类"] = [sector(c.zfill(6), n) for c, n in zip(full["代码"], full["名称"])]
groups = dict(zip(full["代码"], full["分类"]))
details = []
for _, r in hit.iterrows():
    code = r["代码"].zfill(6)
    body, price = "", None
    try:
        price, rows = technical(code)
        body += "<h4>突破形态与技术指标</h4>" + table(rows)
    except Exception as e:
        print(code, "形态失败", e)
        body += "<p>形态数据暂缺</p>"
    try:
        financial = groups.get(r["代码"]) in ("银行", "保险", "券商")
        rows, graham, buffett = fundamental(code, price, financial)
        body += "<h4>基本面</h4>" + table(rows) + score("格雷厄姆（便宜、稳健）", graham) + score("巴菲特思路（好生意）", buffett)
        body += "<p>护城河、管理层、是否看得懂这门生意，需要您自己判断。" + ("金融股另看资本充足、不良率或偿付能力。" if financial else "") + "</p>"
    except Exception as e:
        print(code, "财务失败", e)
        body += "<p>财务数据暂缺</p>"
    try:
        n = ak.stock_news_em(symbol=code).sort_values("发布时间", ascending=False).head(5)
        body += "<h4>最新动态</h4><ul>" + "".join(
            f'<li><a href="{html.escape(str(x["新闻链接"]))}">{html.escape(str(x["新闻标题"]))}</a> {str(x["发布时间"])[:10]}</li>'
            for _, x in n.iterrows()) + "</ul>"
    except Exception as e:
        print(code, "新闻失败", e)
    details.append(f'<section id="s{code}" hidden><button onclick="location.hash=\'\'">← 返回</button>'
                   f"<h2>{r['名称']} {code}</h2>{body}</section>")

def listing(data, linked):
    out = ""
    for group, part in data.groupby("分类"):
        out += f"<details{' open' if linked else ''}><summary><b>{html.escape(group)}（{len(part)}）</b></summary><table>"
        for _, r in part.iterrows():
            code = r["代码"].zfill(6)
            name = f'<a href="#s{code}">{r["名称"]} ›</a>' if code in linked else r["名称"]
            signal = "" if pd.isna(r["信号"]) else r["信号"]
            out += f'<tr class="row"><td>{code} {name}</td><td>{r["收盘"]}</td><td>{r["涨跌%"]}%</td><td>{signal}</td></tr>'
        out += "</table></details>"
    return out

hit["分类"] = [groups.get(c, "其他") for c in hit["代码"]]
linked = {c.zfill(6) for c in hit["代码"]}
page.write_text(f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>A股观察</title><style>body{{font-family:sans-serif;margin:12px}}table{{border-collapse:collapse;width:100%;font-size:14px}}
td{{border:1px solid #ddd;padding:6px}}summary{{padding:8px 0}}input,button{{font-size:16px;padding:8px}}input{{width:100%;box-sizing:border-box}}</style>
<div id="home"><h2>A股观察</h2><p>数据日期：{day}　仅供观察，不是买卖建议。</p>
<input placeholder="输入代码、名称或信号" oninput="find(this.value.trim())">
<h3>今日异动（{len(hit)}），点名称看详情</h3>{listing(hit, linked)}
<h3>全部股票</h3>{listing(full, linked)}</div>{''.join(details)}
<script>
function find(q){{for(const r of document.querySelectorAll('.row'))r.hidden=!r.textContent.includes(q);
for(const d of document.querySelectorAll('details'))if(q)d.open=true}}
let y=0;
function show(){{const s=document.getElementById(location.hash.slice(1));
if(s&&!home.hidden)y=scrollY;
for(const x of document.querySelectorAll('section'))x.hidden=x!==s;
home.hidden=!!s;scrollTo(0,s?0:y)}}
onhashchange=show;show()
</script>""", encoding="utf-8")
