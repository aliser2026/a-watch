import json, pathlib, datetime as dt
from zoneinfo import ZoneInfo
import akshare as ak

home = pathlib.Path("public/index.html")
try:
    df = ak.stock_zh_a_spot()
    rows = [[str(r["代码"]), str(r["名称"]), float(r["最新价"]), float(r["涨跌幅"])] for _, r in df.iterrows()]
except Exception as e:
    print("全部A股获取失败", e)
    raise SystemExit(0)

now = dt.datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M")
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
info.textContent="抓取时间(北京) __NOW__，共"+a.length+"只，最多显示200只；价格未复权";
t.innerHTML=a.slice(0,200).map(r=>`<tr><td>${r[0].slice(2)}</td><td><a href="https://finance.sina.com.cn/realstock/company/${r[0]}/nc.shtml">${r[1]}</a></td><td>${r[2]}</td><td>${r[3].toFixed(2)}%</td></tr>`).join("")}
q.oninput=m.onchange=show;show()
</script>"""
pathlib.Path("public/all.html").write_text(page.replace("__DATA__", data).replace("__NOW__", now), encoding="utf-8")

text = home.read_text(encoding="utf-8")
link = '<p><a href="all.html">查看全部A股 ›</a></p>'
home.write_text(text.replace("</h2>", "</h2>" + link, 1), encoding="utf-8")
print("全部A股:", len(rows))
