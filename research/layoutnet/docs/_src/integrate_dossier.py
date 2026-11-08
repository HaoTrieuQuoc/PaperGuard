import re
def put(s, start, end, content, anchor, before=True):
    block = f"{start}\n{content}\n{end}\n"
    if start in s:
        return re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", lambda m: block, s, flags=re.S)
    i = s.index(anchor)
    return s[:i] + block + s[i:]
for n, after_link, link in [("p1", '<a href="#sE">E. Một từ đi qua P1</a>', '<a href="#sF">F. Diff &amp; lý do từng thay đổi</a>'),
                            ("p2", '<a href="#sD">D. Tham số thay đổi</a>', '<a href="#sE">E. Diff &amp; lý do từng thay đổi</a>')]:
    s = open(f"{n}_body.html", encoding="utf-8").read()
    s = put(s, "<!--DOSSIER-->", "<!--/DOSSIER-->", open(f"{n}_dossier.html", encoding="utf-8").read(), '<section id="s1">')
    s = put(s, "<!--REFS-->", "<!--/REFS-->", open(f"{n}_refs.html", encoding="utf-8").read(), "</main>")
    if link not in s:
        s = s.replace(after_link, after_link + "\n  " + link)
    if 'href="#sR"' not in s:
        s = s.replace("</nav>", '  <a href="#sR">R. Tài liệu tham khảo</a>\n</nav>', 1)
    open(f"{n}_body.html", "w", encoding="utf-8").write(s)
    print(n, len(s))
js = open("p1_script.js", encoding="utf-8").read()
demo = r"""
// ---------- focal: who owns the loss in a batch ----------
(function(){
  const sl=document.getElementById('fwP'), out=document.getElementById('fwOut'); if(!sl) return;
  const W={body:1, cap:28515/6972, eq:28515/7202};
  function draw(){
    const pe=sl.value/1000; document.getElementById('fwPV').textContent=pe.toFixed(3).replace('.',',');
    const G=[['900 token dễ (body, p='+pe.toFixed(3).replace('.',',')+')',900,pe,W.body,'var(--muted)'],['80 caption (p=0,7)',80,0.7,W.cap,'var(--text)'],['20 công thức khó (p=0,3)',20,0.3,W.eq,'var(--bad)']];
    const M=[['Cross-entropy (B2)',(p,w)=>-Math.log(p)],['CE có trọng số lớp',(p,w)=>-w*Math.log(p)],['Focal γ=2 (P1)',(p,w)=>-Math.pow(1-p,2)*Math.log(p)]];
    let h='';
    M.forEach(([name,f])=>{
      const v=G.map(g=>g[1]*f(g[2],g[3])), t=v.reduce((a,b)=>a+b,0);
      h+=`<div style="margin:8px 0 2px;font-weight:600">${name}</div><div class="stack" style="height:24px">`+v.map((x,i)=>`<div title="${G[i][0]}: ${(x/t*100).toFixed(1)}%" style="width:${Math.max(.4,x/t*100)}%;background:${G[i][4]}"></div>`).join('')+`</div><div class="cap" style="margin-top:2px">token dễ chiếm <b>${(v[0]/t*100).toFixed(v[0]/t<0.01?3:1).replace('.',',')}%</b> tổng loss · công thức khó chiếm <b>${(v[2]/t*100).toFixed(1).replace('.',',')}%</b></div>`;
    });
    h+='<div class="legend">'+G.map(g=>`<span><i style="background:${g[4]}"></i>${g[0]}</span>`).join('')+'</div>';
    h+='<p class="cap">Trọng số lớp lấy tỉ lệ nghịch số box: body 1; caption ≈ 4,09; equation ≈ 3,96. Trọng số lớp nhân cả những caption đã đoán đúng; focal chỉ giữ lại phần loss của mẫu còn khó.</p>';
    out.innerHTML=h;
  }
  sl.addEventListener('input',draw); draw();
})();
"""
s, e = "// <<FOCALDEMO>>", "// <</FOCALDEMO>>"
if s in js: js = re.sub(re.escape(s)+r".*?"+re.escape(e), lambda m: s+demo+e, js, flags=re.S)
else: js += "\n"+s+demo+e+"\n"
open("p1_script.js","w",encoding="utf-8").write(js)
