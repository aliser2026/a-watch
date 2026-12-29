import json, time, pathlib, datetime as dt
from zoneinfo import ZoneInfo
import requests

URL = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"

def fetch(page):
    for t in range(5):
        try:
            r = requests.get(URL, params={"page": page, "num": 80, "sort": "symbol", "asc": 1, "node": "hs_a"},
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            data = r.json()
            if isinstance(data, list):
                return data
        except Exception as e:
            print("第", page, "页重试", e)
        time.sleep(15 * (t + 1))
    return None

rows, complete, bad = [], False, 0
for page in range(1, 101):
    data = fetch(page)
    if data is None:
        break
    if not data:
        complete = True
        break
    for x in data:
        try:
            rows.append([x["symbol"], x["name"], float(x["trade"]), float(x["changepercent"])])
        except (KeyError, TypeError, ValueError):
            bad += 1
    time.sleep(2)

print("全部A股:", len(rows), "完整:", complete, "字段异常跳过:", bad)
if not rows:
    raise SystemExit(0)

now = dt.datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M")
note = "" if complete else "（本次名单不完整）"
data = json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
page = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>全部A股</title><style>body{font-family:sans-serif;margin:12px}table{border-collapse:collapse;width:100%}
td{border:1px solid #ddd;padding:6px}input,select{font-size:16px;padding:8px;margin:4px 0;width:100%;box-sizing:border-box}</style>
<p><a href="./">← 返回</a></p><h2>全部A股</h2><p id="info"></p>
<input id="q" placeholder="输入代码或名称">
<select id="m"><option value="">全部板块</option><option value="sh60">沪市主板</option><option value="sz00">深市主板</option>
<option value="sz30">创业板</option><option value="sh68">科创板</option><option value="bj">北交所</option></select>
<table id="t"></table><script>
const D=__DATA__;
function show(){const k=q.value.trim(),a=D.filter(r=>r[0].startsWith(m.value)&&(r[0]+r[1]).includes(k));
info.textContent="抓取时间(北京) __NOW____NOTE__，共"+a.length+"只，最多显示200只；价格未复权，停牌股可能显示0";
t.innerHTML=a.slice(0,200).map(r=>`<tr><td>${r[0].slice(2)}</td><td><a href="https://finance.sina.com.cn/realstock/company/${r[0]}/nc.shtml">${r[1]}</a></td><td>${r[2]}</td><td>${r[3].toFixed(2)}%</td></tr>`).join("")}
q.oninput=m.onchange=show;show()
</script>"""
page = page.replace("__DATA__", data).replace("__NOW__", now).replace("__NOTE__", note)
pathlib.Path("public").mkdir(parents=True, exist_ok=True)
pathlib.Path("public/all.html").write_text(page, encoding="utf-8")

home = pathlib.Path("public/index.html")
text = home.read_text(encoding="utf-8")
if "all.html" not in text:
    home.write_text(text.replace("</h2>", '</h2><p><a href="all.html">查看全部A股 ›</a></p>', 1), encoding="utf-8")
