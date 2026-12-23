from pathlib import Path
import csv

rows = list(csv.DictReader(Path("expanded/route.csv").open()))
html = """<!doctype html><html lang="zh"><meta charset="utf-8"><style>
body{margin:0;font-family:var(--font-sans);color:var(--foreground);font-size:14px}
.small{font-size:12px;color:var(--muted-foreground);line-height:1.6}
section{margin:14px 0}.top{display:flex;justify-content:space-between;align-items:center;gap:5px}
.num{font-variant-numeric:tabular-nums;font-size:13px}
.bar{display:flex;height:14px;border-radius:3px;overflow:hidden;margin-top:6px}
.a{background:var(--chart-2,#088370)}.b{background:var(--chart-5,#cf6326)}.c{background:var(--border,#d6e0e5)}
i{display:inline-block;width:10px;height:10px;margin:0 5px 0 10px;border-radius:2px}
.k{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:8px;font-size:12px}
strong{font-size:15px}label{display:flex;align-items:center;gap:6px}input{accent-color:var(--chart-2);width:115px}
output{font-variant-numeric:tabular-nums}#desc{margin-top:7px;line-height:1.6}
</style><body><strong>同一批 3,072 次仿真任务</strong>
<div class="small">128 个新布局，各有三组任务。横条和右侧数字按相同顺序排列。</div>
<div class="k"><span><i class="a"></i>成功</span><span><i class="b"></i>接触</span><span><i class="c"></i>未执行</span></div>"""
scores = []
for m,n in [("summary","始终局部精扫"),("uniform","始终均匀扫描"),("route","按任务选择")]:
    sub = [r for r in rows if r["shift"]=="base"]
    s,h = (sum(int(r[m+"_"+k]) for r in sub) for k in ("success","hit"))
    total = len(sub)*8
    counts = [s,h,total-s-h]
    scores.append((n,s,h))
    bars = "".join(f'<div class="{c}" style="width:{100*v/total}%"></div>' for c,v in zip("abc",counts))
    html += f'<section><div class="top"><span>{n}</span><span class="num">{s:,} · {h} · {counts[2]}</span></div><div class="bar">{bars}</div></section>'
html += """<div class="small">示例计分：成功加 1 分，未执行为 0 分。拖动滑块改变每次接触的扣分。</div>
<label>每次接触扣 <output id="cost">1.0</output> 分<input type="range" id="penalty" min="0" max="5" value="1" step=".1"></label>
<div id="desc"></div><script>const scores="""+str([list(row) for row in scores])+""";
const p=document.getElementById('penalty');function update(){
const v=Number(p.value);document.getElementById('cost').textContent=v.toFixed(1);
const rank=scores.map(([n,s,h])=>[n,s-h*v]).sort((a,b)=>b[1]-a[1]);
document.getElementById('desc').textContent=rank[0][0]+'得分最高，领先第二名 '+(rank[0][1]-rank[1][1]).toFixed(1)+' 分。'}
p.addEventListener('input',update);update();</script></body></html>"""
Path("dashboard.html").write_text(html,encoding="utf8")
