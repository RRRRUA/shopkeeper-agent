"""用当前 uv.lock 中的 markdown-it-py 生成可双击阅读的离线讲义。"""
from pathlib import Path
import html
import json
import re
from contextlib import closing
from markdown_it import MarkdownIt
from lab import warehouse, JOIN, rows

HERE = Path(__file__).resolve().parent
BOOK = HERE / "lessons"
md = MarkdownIt("commonmark", {"html": True}).enable("table")
names = []
pages = []
stages = ["基础与后端"] * 4 + ["知识库与检索"] * 2 + ["工作流与 SQL"] * 3 + ["交付与测试"] * 2 + ["个人项目"]
home = (HERE / "index.html").read_text(encoding="utf8")
titles = [json.loads(row.rstrip(","))[0] for row in home.splitlines() if row.startswith('["')]
assert len(titles) == 12
for i, title in enumerate(titles, 1):
    no = f"{i:02d}"
    source = (BOOK / f"{no}.md").read_text(encoding="utf8")
    assert source.splitlines()[0] == "# " + title
    assert source.count("<details>") == source.count("</details>")
    article = md.render(source)
    article = re.sub(r"<!-- widget:(\w+) -->",
                     r'<div class="demo" id="\1" aria-label="交互实验"></div>', article)
    article = article.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")
    article = article.replace("<h2>", '<h2 tabindex="-1">')
    names.append(f'<a href="#{no}" data-id="{no}"><span>{no}</span>{title}</a>')
    links = (f'<a href="#{i-1:02d}">← 上一课</a>' if i > 1 else '<a href="../index.html#start">← 启动手册</a>')
    links += (f'<a href="#{i+1:02d}">下一课 · {titles[i]} →</a>' if i < 12
              else '<a href="../index.html#plan">回到验收清单 →</a>')
    pages.append(f'''<article hidden data-page="{no}">
    <div class="eyebrow">第 {no} 课　 /　 {stages[i-1]} <a href="{no}.md">Markdown 原文 ↗</a></div>
    {article}
    <footer>{links}</footer></article>''')

with closing(warehouse()) as db:
    totals = rows(db, "SELECT region_name AS region, date_id/100%100 AS m, COUNT(*) AS n, "
                  "SUM(order_quantity) AS units, SUM(order_amount) AS sales " + JOIN +
                  " GROUP BY region_name, m ORDER BY region_name,m")
assert sum(x["n"] for x in totals) == 115
page = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Shopkeeper Agent · 自学讲义</title>
<link rel="stylesheet" href="reader.css">
</head>
<body>
<header><div><a href="../index.html">← 学习手册</a><b>SHOPKEEPER <span>/</span> 自学讲义</b>
<button id="jump" aria-controls="catalog" aria-expanded="false">目录</button>
<a class="wide" href="../index.html#plan">验收清单 ↗</a></div></header>
<div id="layout">
<aside id="catalog"><div class="label">课程目录　 /　 12 课</div><nav>{''.join(names)}</nav>
<div class="tools"><a href="../index.html#start">A–E 启动指南</a> · <a href="../lab.py">实验源码</a></div>
<p>PowerShell 工作目录<br><code>D:\\shopkeeper-agent</code></p>
<p>离线实验用项目虚拟环境。模型及检索命中固定，订单数据来自仓库。</p></aside>
<main>
<noscript>请开启 JavaScript，或从当前文件夹直接阅读 01.md 至 12.md。</noscript>
{''.join(pages)}
</main></div>
<script type="application/json" id="totals">{html.escape(json.dumps(totals, ensure_ascii=False), quote=False)}</script>
<script src="reader.js"></script></body></html>
"""
(BOOK / "index.html").write_text(page, encoding="utf8")
print(f"已生成 {len(pages)} 课，内含 {len(totals)} 组地区月度数据")
