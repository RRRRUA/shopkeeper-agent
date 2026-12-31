"use strict";
const $ = id => document.getElementById(id);
const pages = [...document.querySelectorAll("[data-page]")];
const menu = $("catalog"), jump = $("jump");
const sections = new Map();
for(const heading of document.querySelectorAll("article h2")) {
  const number = heading.textContent.match(/^\d{2}\.\d+/)?.[0];
  if(!number) continue;
  sections.set(number, heading);
  const anchor = document.createElement("a");
  anchor.href = "#" + number;
  anchor.textContent = "§";
  anchor.title = "定位到 " + number + "，可将此地址保存为书签";
  anchor.setAttribute("aria-label", anchor.title);
  anchor.className = "section-link";
  heading.append(anchor);
}
function toggleMenu(open) {
  menu.classList.toggle("show", open);
  jump.setAttribute("aria-expanded", String(open));
  jump.textContent = open ? "关闭" : "目录";
}
jump.onclick = () => toggleMenu(!menu.classList.contains("show"));
menu.onclick = () => toggleMenu(false);
document.addEventListener("keydown", e => { if(e.key === "Escape") toggleMenu(false); });
function showPage() {
  const id = location.hash.slice(1);
  const target = sections.get(id);
  const page = target?.closest("article") || pages.find(p => p.dataset.page === id) || pages[0];
  pages.forEach(p => { p.hidden = p !== page; });
  const n = page.dataset.page;
  document.querySelectorAll("[data-id]").forEach(a => {
    if(a.dataset.id === n) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  document.title = n + " · " + page.querySelector("h1").textContent + " | Shopkeeper Agent";
  try { localStorage.setItem("shopkeeper-last-opened", target ? id : n); } catch {}
  toggleMenu(false);
  if (target) target.scrollIntoView({block:"start"});
  else window.scrollTo(0, 0);
  const active = menu.querySelector("[aria-current]");
  if(active.offsetTop > menu.clientHeight - 80 || active.offsetTop < menu.scrollTop)
    menu.scrollTop = Math.max(0, active.offsetTop - menu.clientHeight/2);
}
window.addEventListener("hashchange", showPage);
showPage();

document.querySelectorAll("pre > code").forEach(code => {
  const lang = code.className.replace("language-", "");
  if(!["python","powershell","sql","json"].includes(lang)) return;
  const row = document.createElement("div"), btn = document.createElement("button");
  row.className = "copy";
  row.textContent = lang.toUpperCase();
  btn.textContent = "复制";
  btn.onclick = async () => {
    try {
      await navigator.clipboard.writeText(code.textContent.trimEnd());
      btn.textContent = "已复制";
    } catch {
      getSelection().selectAllChildren(code);
      btn.textContent = "已选中，按 Ctrl+C";
    }
    setTimeout(() => btn.textContent = "复制", 2400);
  };
  row.append(btn);
  code.parentElement.before(row);
});

const totals = JSON.parse($("totals").textContent);
$("sales").innerHTML = '<h3>换一组筛选条件，先估计再核算</h3>' +
  '<label>地区<select id="area"></select></label>' +
  '<label>月份<select id="month"><option value="0">2025 年一季度</option><option value="1">1 月</option><option value="2">2 月</option><option value="3">3 月</option></select></label>' +
  '<label><input id="double" type="checkbox">把地区记录复制一份</label>' +
  '<output id="numbers" aria-live="polite"></output><small>使用 dw.sql 的月度预计算结果，不连接数据库。</small>';
for(const area of new Set(totals.map(t => t.region))) $("area").add(new Option(area, area));
$("area").value = "华北";
function calculate() {
  const m = Number($("month").value), factor = $("double").checked ? 2 : 1;
  const data = totals.filter(t => t.region === $("area").value && (!m || m === t.m));
  const sum = k => data.reduce((a,t) => a+t[k],0)*factor;
  const amount = sum("sales").toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2});
  $("numbers").innerHTML = '<div class="values"><div>联表行数<b>'+sum("n")+'</b></div><div>件数合计<b>'+sum("units")+'</b></div><div>金额合计 / 元<b>'+amount+'</b></div></div>'+
    (factor===2 ? '同一订单出现两次，真实订单仍为 '+sum("n")/2+' 笔。比较平均值为什么不一定能发现这个错误？' : '当前一行一单，联表没有放大订单数。');
}
$("sales").onchange=calculate;
calculate();

$("cosine").innerHTML='<h3>二维示意 · 哪些候选能留下？</h3><label>阈值<input id="threshold" type="range" min="0" max="1" value="0.6" step="0.05"><b id="minimum"></b></label><output id="matched" aria-live="polite"></output>';
function similarity(){
  const cut=Number($("threshold").value);
  $("minimum").textContent=cut.toFixed(2);
  $("matched").innerHTML=[[4,3],[3,4],[0,2]].map(([x,y])=>{
    const s=x/Math.hypot(x,y);
    return '<div>('+x+', '+y+')　<progress value="'+s+'" max="1"></progress>　'+s.toFixed(2)+'　'+(s>=cut?'<strong>保留</strong>':'过滤')+'</div>';
  }).join("")+'<small>示意规则为分数 ≥ 阈值，未模拟向量索引或前 K 个限制。</small>';
}
$("threshold").oninput=similarity;
similarity();

$("graph").innerHTML='<h3>按轮走一遍 · 只看依赖顺序</h3><label>校验返回<select id="branch"><option value="pass">None</option><option value="fix">错误信息</option></select></label><output id="step" aria-live="polite"></output><div class="actions"><button id="back">上一步</button><span id="round"></span><button id="next">下一步</button></div>';
let tick=0;
function flow(){
  const fix=$("branch").value==="fix";
  const turns=[
    ["extract_keywords","保留原句，并提取检索线索。"],
    ["recall_column · recall_value · recall_metric","三个并行分支分别更新字段、取值与指标候选。"],
    ["merge_retrieved_info","按 ID 合并，补依赖和键，生成两个候选列表。"],
    ["filter_table · filter_metric","分别筛选表结构和指标。"],
    ["add_extra_context","补入日期和数据库信息。"],
    ["generate_sql","生成候选 sql。"],
    ["validate_sql",fix?"error 含错误文字，选择校正。":"error 为 None，选择执行。"],
    ...(fix?[["correct_sql","用新 SQL 替换旧 SQL，下一步直接执行。"]]:[]),
    ["run_sql","执行查询。正常时通过自定义事件返回结果。"]
  ];
  $("step").innerHTML='<div class="route">'+turns[tick][0]+'</div>'+turns[tick][1];
  $("round").textContent='第 '+(tick+1)+' / '+turns.length+' 轮';
  $("back").disabled=tick===0;
  $("next").textContent=tick===turns.length-1?"重走":"下一步";
  $("next").onclick=()=>{tick=(tick+1)%turns.length;flow();};
}
$("branch").onchange=()=>{tick=0;flow();};
$("back").onclick=()=>{tick--;flow();};
flow();

$("cases").innerHTML='<h3>预测最后一条事件</h3><label>情形<select id="scenario"><option>ok</option><option>wrong</option><option>repair</option><option>fail</option></select></label><div id="choices"></div><output id="feedback" aria-live="polite"></output>';
const options=["result · 41099.5","result · 82","error"];
const correct=[0,1,0,2];
const reasons=["正确汇总金额。","数量列存在，所以 SQL 能执行，结果却答非所问。","第一次校验失败，固定校正回答换回金额列。","校正仍引用不存在的列，执行节点抛错，服务层发 error。"];
options.forEach((label,i)=>{
  const button=document.createElement("button");
  button.textContent=label;
  button.onclick=()=>{
    const k=$("scenario").selectedIndex;
    $("feedback").textContent=(i===correct[k]?"正确。":"重新核对。末条是 "+options[correct[k]]+"。")+reasons[k];
  };
  $("choices").append(button);
});
$("scenario").onchange=()=>{$("feedback").textContent="";};

$("sse").innerHTML='<h3>把两个事件切成字节块</h3><label>每次读取<select id="bytes"><option>7</option><option>23</option><option>256</option></select>字节</label><button id="receive">读取下一块</button><button id="reset">重置</button><output id="offset"></output>尚未完成的文本<pre id="draft"></pre>已交付的事件<pre id="delivered"></pre><small>演示本项目的 LF 空行格式。UTF-8 字符也可能跨块。</small>';
const wire=new TextEncoder().encode('data: {"type":"progress","step":"执行SQL","status":"running"}\n\ndata: {"type":"result","data":[{"sales":41099.5}]}\n\n');
let offset,decoder,buf,events;
function renderStream(){
  $("offset").textContent="已接收 "+offset+" / "+wire.length+" 字节，已解析 "+events.length+" 条";
  $("draft").textContent=buf.replace(/\n/g,"↵")||"（空）";
  $("delivered").textContent=events.join("\n")||"（等待空行）";
  $("receive").disabled=offset===wire.length;
}
function resetStream(){
  decoder=new TextDecoder();buf="";events=[];offset=0;renderStream();
}
$("bytes").onchange=$("reset").onclick=resetStream;
$("receive").onclick=()=>{
  const tail=Math.min(wire.length,offset+Number($("bytes").value));
  buf+=decoder.decode(wire.slice(offset,tail),{stream:tail<wire.length});
  offset=tail;
  const chunks=buf.split("\n\n");
  buf=chunks.pop();
  for(const chunk of chunks)events.push(JSON.stringify(JSON.parse(chunk.slice(6))));
  renderStream();
};
resetStream();
