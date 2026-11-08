// ---------- style_ids calculator (mirrors word_features / font_group) ----------
(function(){
  const EDGES=[0.7,0.85,0.95,1.05,1.2,1.5,2.0];
  const MATH=/CMMI|CMSY|CMEX|CMBSY|CMMIB|MSBM|MSAM|EUFM|EUSM|RSFS|Math|Symbol|STIX|wasy|esint/i,
        MONO=/CMTT|SFTT|Courier|Mono|Inconsolata|Consolas|txtt/i,
        SANS=/Arial|Helvetica|DejaVuSans|Calibri|CMSS|SFSS|Verdana|Roboto|Sans/i,
        UNK=/^(F\d+|T\d+|Type3)$/,
        BOLD=/bold|black|heavy|semibold|demi|CMBX|SFBX|CMB\d|CMSSBX|\.B$|-B$|Medi/i,
        ITAL=/italic|oblique|CMTI|SFTI|CMSL|SFSL|CMMI/i;
  const GN=['','regular','math','mono','sans','unknown'];
  const digitize=(x,e)=>{let i=0;while(i<e.length&&x>=e[i])i++;return i;};
  const grp=f=>MATH.test(f)?2:MONO.test(f)?3:SANS.test(f)?4:UNK.test(f)?5:1;
  function upd(){
    const body=+stBody.value||10, size=+stSize.value||10, f=stFont.value;
    const r=size/body, sid=digitize(r,EDGES)+1, b=BOLD.test(f)?2:1, it=ITAL.test(f)?2:1, g=grp(f);
    stOut.innerHTML=`tỉ lệ = ${size} / ${body} = ${r.toFixed(2)} → <b>size_id = ${sid}</b> <span class="muted">(ngăn ${sid===1?'< 0.7':sid===8?'≥ 2.0':'['+EDGES[sid-2]+', '+EDGES[sid-1]+')'})</span><br>`+
      `bold = <b>${b}</b> ${b===2?'(tên font khớp regex đậm)':''} &nbsp; italic = <b>${it}</b> ${it===2?'(khớp regex nghiêng)':''} &nbsp; font group = <b>${g}</b> (${GN[g]})<br>`+
      `→ vector cộng thêm = size_emb[${sid}] + bold_emb[${b}] + italic_emb[${it}] + font_emb[${g}]`;
  }
  const stBody=document.getElementById('stBody'),stSize=document.getElementById('stSize'),stFont=document.getElementById('stFont'),stOut=document.getElementById('stOut');
  [stBody,stSize,stFont].forEach(e=>e.addEventListener('input',upd)); upd();
})();

// ---------- region id ----------
(function(){
  const E=[0.01,0.05,0.15,0.4], fr=document.getElementById('rgFrac'), none=document.getElementById('rgNone'), out=document.getElementById('rgOut'), v=document.getElementById('rgFracV');
  function upd(){
    const f=(+fr.value)/100; v.textContent=(f*100).toFixed(0)+'%';
    if(none.checked){out.innerHTML='→ <b>region = 1</b> (không nằm trên đồ họa)';return;}
    let i=0;while(i<E.length&&f>=E[i])i++;
    out.innerHTML=`diện tích vùng / trang = ${f.toFixed(2)} → np.digitize(…, [0.01, 0.05, 0.15, 0.4]) = ${i} → <b>region = ${i+2}</b> → cộng region_emb[${i+2}]`;
  }
  fr.addEventListener('input',upd); none.addEventListener('change',upd); upd();
})();

// ---------- docpos ----------
(function(){
  const n=document.getElementById('dpN'), out=document.getElementById('dpOut'), v=document.getElementById('dpNV');
  const NAMES=['','first','early','middle','late','last'], COL=['','var(--wpa)','var(--text)','var(--ok)','var(--img)','var(--bad)'];
  function id(p,N){if(p===1)return 1;if(p===N)return 5;const f=(p-1)/Math.max(N-1,1);return f<=1/3?2:(f<=2/3?3:4);}
  function upd(){const N=+n.value;v.textContent=N;let h='';for(let p=1;p<=N;p++){const d=id(p,N);h+=`<div style="border:1px solid ${COL[d]};border-radius:6px;padding:2px 6px;text-align:center;min-width:52px;font-size:12px"><div class="mono">tr.${p}</div><div style="color:${COL[d]}">${d} ${NAMES[d]}</div></div>`;}out.innerHTML=h;}
  n.addEventListener('input',upd); upd();
})();

// ---------- block head token strip ----------
(function(){
  const g=document.getElementById('bhTokens'), ns='http://www.w3.org/2000/svg';
  const cols=['var(--wpa)','var(--wpa)','var(--text)','var(--text)','var(--text)','var(--ok)','var(--ok)','var(--ok)','var(--ok)','var(--ok)','var(--muted)','var(--muted)'];
  cols.forEach((c,i)=>{const r=document.createElementNS(ns,'rect');r.setAttribute('x',30+(i%4)*32);r.setAttribute('y',40+Math.floor(i/4)*60);r.setAttribute('width',26);r.setAttribute('height',44);r.setAttribute('rx',4);r.setAttribute('fill','var(--panel)');r.setAttribute('stroke',c);r.setAttribute('stroke-width','2');g.appendChild(r);});
  const t=document.createElementNS(ns,'text');t.setAttribute('x',90);t.setAttribute('y',240);t.setAttribute('font-size','11');t.setAttribute('fill','var(--muted)');t.setAttribute('text-anchor','middle');t.textContent='màu viền = block chứa token';g.appendChild(t);
})();

// ---------- distance bias demo ----------
(function(){
  const blocks=[['title',0.5,0.08],['author',0.5,0.16],['abstract',0.5,0.32],['1 Introduction',0.2,0.55],['footnote',0.3,0.95]];
  const k=document.getElementById('bkK'), kv=document.getElementById('bkKV'), tb=document.getElementById('bkTable');
  const sp=x=>Math.log1p(Math.exp(x));
  function upd(){
    const kk=(+k.value)/10, s=sp(kk); kv.textContent=`${kk.toFixed(1)} → softplus = ${s.toFixed(3)}`;
    const q=blocks[1];
    const d=blocks.map(b=>Math.hypot(b[1]-q[1],b[2]-q[2])*10);
    const bias=d.map(x=>-s*x); const m=Math.max(...bias); const e=bias.map(x=>Math.exp(x-m)); const z=e.reduce((a,b)=>a+b,0);
    let h='<tr><th>Key block</th><th>khoảng cách (×10)</th><th>bias</th><th>trọng số attention</th></tr>';
    blocks.forEach((b,i)=>{const w=e[i]/z;h+=`<tr><td>${b[0]}</td><td class="mono">${d[i].toFixed(2)}</td><td class="mono">${bias[i].toFixed(2)}</td><td><div style="display:flex;align-items:center;gap:6px"><div class="bar" style="width:${Math.max(2,w*200)}px;background:var(--new)"></div><span class="mono">${(w*100).toFixed(0)}%</span></div></td></tr>`;});
    tb.innerHTML=h;
  }
  k.addEventListener('input',upd); upd();
})();

// ---------- focal loss ----------
(function(){
  const p=document.getElementById('flP'), pv=document.getElementById('flPV'), out=document.getElementById('flOut');
  function upd(){
    const x=(+p.value)/100; pv.textContent=x.toFixed(2);
    const ce=-Math.log(x), fl=Math.pow(1-x,2)*ce;
    const mx=Math.max(ce,0.0001);
    out.innerHTML=`<div style="display:grid;grid-template-columns:150px minmax(0,1fr);gap:6px;align-items:center">
      <span>Cross-entropy</span><div style="display:flex;gap:6px;align-items:center"><div class="bar" style="width:${Math.min(260,ce*60)}px;background:var(--muted)"></div><span class="mono">${ce.toFixed(3)}</span></div>
      <span>Focal (γ=2)</span><div style="display:flex;gap:6px;align-items:center"><div class="bar" style="width:${Math.max(2,Math.min(260,fl*60))}px;background:var(--new)"></div><span class="mono">${fl.toFixed(3)}</span></div></div>
      <div class="cap">Hệ số (1−p)² = ${Math.pow(1-x,2).toFixed(3)} → focal chỉ bằng <b>${(fl/mx*100).toFixed(1)}%</b> CE. ${x>=0.8?'Mẫu <b>dễ</b>: gần như bị bỏ qua.':x<=0.4?'Mẫu <b>khó</b>: vẫn giữ phần lớn loss.':''}</div>`;
  }
  p.addEventListener('input',upd); upd();
})();

// ---------- params ----------
(function(){
  const d=768;
  const emb=(9+3+3+6+7+6)*d;
  const enc=2*(4*(d*d+d)+(d*1024+1024)+(1024*d+d)+2*2*d);
  const rows=[
    ['6 bảng embedding','(9 + 3 + 3 + 6 + 7 + 6) × 768',emb],
    ['box_proj','Linear(4 → 768)',4*d+d],
    ['Transformer block head','2 lớp × [attention 4·(768²+768) + FFN 768↔1024 + 2 LayerNorm]',enc],
    ['dist_scale','1 số / head × 8',8],
    ['LayerNorm + out','2·768 + Linear(768 → 12)',2*d+d*12+12]];
  const tot=rows.reduce((a,r)=>a+r[2],0);
  const f=n=>n.toLocaleString('vi-VN');
  let h='';rows.forEach(r=>h+=`<tr><td>${r[0]}</td><td class="mono" style="font-size:12.5px">${r[1]}</td><td class="mono">${f(r[2])}</td></tr>`);
  h+=`<tr><th colspan="2">Tổng phần mới</th><th class="mono">${f(tot)} ≈ ${(tot/1e6).toFixed(2).replace('.',',')}M</th></tr>`;
  document.getElementById('p1Params').insertAdjacentHTML('beforeend',h);
})();


// ---------- architecture highlighter ----------
function pgHighlighter(btnId, wrapId, descId, DESC){
  const btns=document.getElementById(btnId), wrap=document.getElementById(wrapId), desc=document.getElementById(descId);
  function set(k){
    [...btns.children].forEach(b=>b.classList.toggle('on',b.dataset.k===k));
    wrap.querySelectorAll('.hl').forEach(g=>{
      const ks=(g.dataset.k||'').split(' ');
      let op=1;
      if(k==='base') op=.07; else if(k!=='all') op=ks.includes(k)?1:.12;
      g.style.opacity=op;
    });
    desc.innerHTML=DESC[k]||'';
  }
  btns.addEventListener('click',e=>{if(e.target.dataset.k) set(e.target.dataset.k);});
  set('all');
}
pgHighlighter('p1Btns','p1Arch','p1Desc',{
  all:'<b>Tất cả 5 thay đổi + khởi tạo 0.</b> P1 chạm vào tầng 1 (thêm 2 nhóm đầu vào), tầng 2 (thêm 6 bảng embedding), tầng 4 (thêm Block Head) và tầng 5 (đổi loss). <b>Tầng 3 (encoder) không đổi.</b>',
  base:'<b>LayoutLMv3 gốc (= B2).</b> Đầu vào chữ + bbox + ảnh → embedding chữ (word + 1D + 2D) và embedding ảnh → 12 lớp encoder → token head → cross-entropy. Đây là khung P1 giữ lại.',
  1:'<b>① Style embedding</b> · tầng 2. 4 bảng tra (cỡ chữ 9 mức, đậm 2, nghiêng 2, nhóm font 5) cộng vào word embedding. Nguồn: cột 0–3 của style_ids, đọc từ font trong PDF. 16.128 tham số.',
  2:'<b>② Graphic embedding</b> · tầng 2. 1 bảng tra 7 mức: chữ có nằm trên vùng hình vẽ không, vùng đó chiếm bao nhiêu % trang. Nguồn: cột 4 của style_ids. 5.376 tham số.',
  3:'<b>③ DocPos embedding</b> · tầng 2. 1 bảng 6 mức: trang đầu / sớm / giữa / muộn / cuối bài. Cùng một giá trị cho mọi token của trang (cột 5 của style_ids). 4.608 tham số. P2 sẽ chuyển nó xuống tầng 4.',
  4:'<b>④ Block Context Head</b> · tầng 4, song song với token head. Nhận 512 vector từ encoder và block_index/block_boxes đi thẳng từ tầng 1, gộp thành ≤ 128 vector block, cho chúng nhìn nhau qua Transformer 2 lớp, rồi cộng logits block vào logits token. 7.894.804 tham số (99,7% phần mới).',
  5:'<b>⑤ Focal loss</b> · tầng 5, thay cross-entropy. Áp cho cả logits token và logits block (trọng số 1,0). Không thêm tham số.',
  0:'<b>⓪ Khởi tạo bằng 0.</b> Không phải một lớp mới mà là một bước khi tạo model: 6 bảng embedding và lớp out của Block Head đặt về 0, nên bước 0 của P1 = B2.'
});

// ---------- CE vs focal plot ----------
(function(){
  const svg=document.getElementById('flPlot'); if(!svg) return;
  const W=760,H=320,L=60,R=20,T=20,B=48, pw=W-L-R, ph=H-T-B, ymax=3;
  const X=p=>L+p*pw, Y=v=>T+ph-Math.min(v,ymax)/ymax*ph;
  const curves=[[0,'var(--muted)','CE (γ = 0)'],[0.5,'var(--text)','γ = 0,5'],[1,'var(--img)','γ = 1'],[2,'var(--new)','focal γ = 2 (P1)']];
  let h=`<rect x="${L}" y="${T}" width="${pw}" height="${ph}" fill="none" stroke="var(--line)"/>`;
  for(let i=0;i<=5;i++){const p=i/5;h+=`<line x1="${X(p)}" y1="${T}" x2="${X(p)}" y2="${T+ph}" stroke="var(--line)"/><text x="${X(p)}" y="${T+ph+18}" font-size="12" text-anchor="middle" fill="var(--muted)">${p.toFixed(1).replace('.',',')}</text>`;}
  for(let v=0;v<=3;v++){h+=`<text x="${L-8}" y="${Y(v)+4}" font-size="12" text-anchor="end" fill="var(--muted)">${v}</text>`;}
  h+=`<text x="${L+pw/2}" y="${H-8}" font-size="12" text-anchor="middle" fill="var(--muted)">p = xác suất cho nhãn đúng</text><text x="16" y="${T+ph/2}" font-size="12" fill="var(--muted)" transform="rotate(-90 16 ${T+ph/2})" text-anchor="middle">loss</text>`;
  curves.forEach(([g,c,lab],i)=>{
    let d='';for(let k=1;k<=200;k++){const p=0.02+k/200*0.979;const v=Math.pow(1-p,g)*-Math.log(p);d+=(k===1?'M':'L')+X(p).toFixed(1)+','+Y(v).toFixed(1);}
    h+=`<path d="${d}" fill="none" stroke="${c}" stroke-width="${g===2?3.5:2}"/>`;
    h+=`<rect x="${W-200}" y="${T+10+i*22}" width="14" height="4" fill="${c}"/><text x="${W-180}" y="${T+16+i*22}" font-size="12" fill="var(--ink)">${lab}</text>`;
  });
  h+=`<rect x="${X(0.9)}" y="${T}" width="${X(1)-X(0.9)}" height="${ph}" fill="var(--ok)" opacity=".08"/><text x="${X(0.95)}" y="${T+ph-10}" font-size="11" text-anchor="middle" fill="var(--ok)">mẫu dễ</text>`;
  svg.innerHTML=h;
  const ps=[0.1,0.3,0.6,0.9,0.99];
  let t='<tr><th>p</th>'+ps.map(p=>`<th>${String(p).replace('.',',')}</th>`).join('')+'</tr>';
  t+='<tr><td>CE</td>'+ps.map(p=>`<td class="mono">${(-Math.log(p)).toFixed(3).replace('.',',')}</td>`).join('')+'</tr>';
  t+='<tr><td>Focal γ=2</td>'+ps.map(p=>`<td class="mono">${(Math.pow(1-p,2)*-Math.log(p)).toFixed(3).replace('.',',')}</td>`).join('')+'</tr>';
  t+='<tr><td>Focal / CE</td>'+ps.map(p=>`<td class="mono"><b>${(Math.pow(1-p,2)*100).toFixed(1).replace('.',',')}%</b></td>`).join('')+'</tr>';
  document.getElementById('flTable').innerHTML=t;
})();

// ---------- parameter stacks ----------
function pgStack(id,parts,total,legendId){
  const el=document.getElementById(id); if(!el) return;
  el.innerHTML=parts.map(p=>`<div title="${p[0]}: ${(p[1]/1e6).toFixed(3)}M" style="width:${Math.max(.3,p[1]/total*100)}%;background:${p[2]}"></div>`).join('');
  if(legendId){document.getElementById(legendId).innerHTML=parts.map(p=>`<span><i style="background:${p[2]}"></i>${p[0]} · <b class="mono">${p[1]>=1e5?(p[1]/1e6).toFixed(2).replace('.',',')+'M':p[1].toLocaleString('vi-VN')}</b></span>`).join('');}
}
(function(){
  const base=[['Word embedding',38603520,'var(--text)'],['Embedding khác (1D, 2D, ảnh)',1667456,'var(--img)'],['Encoder 12 lớp',85054464,'var(--muted)'],['Token head',599820,'var(--wpa)']];
  const P1=133846176, B2=125925260;
  pgStack('stackB2',base,P1);
  pgStack('stackP1',[...base,['Phần mới của P1',7920916,'var(--new)']],P1,'stackLegend');
  pgStack('stackNew',[['Transformer 2 lớp (Block Head)',7880192,'var(--new)'],['LayerNorm + Linear(12)',10764,'var(--chg)'],['box_proj',3840,'var(--wpa)'],['6 bảng embedding',26112,'var(--text)'],['dist_scale',8,'var(--bad)']],7920916,'stackNewLegend');
})();

// <<FOCALDEMO>>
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
// <</FOCALDEMO>>
