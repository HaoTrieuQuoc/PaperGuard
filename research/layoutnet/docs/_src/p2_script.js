// ---------- Graphic v2 classifier ----------
(function(){
  const P={t:[0,4,4,120,300,90],c:[0,46,6,14,300,200],p:[3,0,0,0,280,180],g:[0,24,22,90,300,120]};
  const ids=['gvImg','gvPath','gvThin','gvWords','gvW','gvH'], el=Object.fromEntries(ids.map(i=>[i,document.getElementById(i)]));
  const sel=document.getElementById('gvPreset'), out=document.getElementById('gvOut');
  const KN={2:'rules (giống BẢNG)',3:'vector (giống HÌNH vẽ)',4:'raster (ẢNH chèn)'};
  function load(){P[sel.value].forEach((v,i)=>el[ids[i]].value=v);upd();}
  function upd(){
    const [img,path,thin,words,w,h]=ids.map(i=>+el[i].value||0);
    let kind, why;
    if(img>0){kind=4;why=`n_img = ${img} > 0`;}
    else if(path>0 && thin/path>=0.8){kind=2;why=`n_thin / n_path = ${thin}/${path} = ${(thin/path).toFixed(2)} ≥ 0.8`;}
    else {kind=3;why=path>0?`n_thin / n_path = ${(thin/path).toFixed(2)} < 0.8`:'không có nét nào';}
    const dens=words/Math.max(w*h,1)*1000; let d=0;[0.5,1.5,3.0].forEach(e=>{if(dens>=e)d++;});
    out.innerHTML=`${why} → <b>region_kind = ${kind}</b> · ${KN[kind]}<br>`+
      `mật độ = ${words} từ / ${(w*h).toLocaleString('vi-VN')} pt² × 1000 = ${dens.toFixed(2)} → <b>density = ${d+2}</b> <span class="muted">(ngăn [0.5, 1.5, 3.0])</span><br>`+
      `→ cộng region_kind_emb[${kind}] + region_dens_emb[${d+2}] vào mọi token nằm trong vùng`;
  }
  sel.addEventListener('change',load); ids.forEach(i=>el[i].addEventListener('input',upd)); load();
})();

// ---------- pairwise geometry ----------
(function(){
  const S={
    fig:{q:[0.20,0.56,0.80,0.60,'caption'],k:[0.15,0.22,0.85,0.53,'hình'],note:'dy < 0 và gap_above > 0: hình nằm TRÊN caption, kiểu "Fig. 1" của LNCS.'},
    tab:{q:[0.20,0.26,0.80,0.30,'caption'],k:[0.10,0.33,0.90,0.64,'bảng'],note:'dy > 0 và gap_below > 0: bảng nằm DƯỚI caption, kiểu "Table 1" của LNCS. Khoảng cách gần như trường hợp hình, nên P1 không phân biệt được hai trường hợp này; P2 phân biệt được nhờ dấu của dy và gap.'},
    eq:{q:[0.35,0.45,0.65,0.50,'công thức'],k:[0.08,0.28,0.92,0.42,'đoạn văn'],note:'lw = log(rộng key / rộng query) lớn: đoạn văn rộng gấp ~2,8 lần công thức; hov = 1 (công thức nằm gọn trong bề ngang đoạn văn). Đây là "chữ ký" của công thức xuống dòng.'},
    col:{q:[0.06,0.40,0.47,0.55,'cột trái'],k:[0.53,0.40,0.94,0.55,'cột phải'],note:'dy = 0, hov = 0, dx > 0: hai block cùng hàng, khác cột. Hai cột là hai luồng đọc riêng.'}};
  const sel=document.getElementById('geoSel'), svg=document.getElementById('geoSvg'), tb=document.getElementById('geoTable'), note=document.getElementById('geoNote');
  const f=x=>(x>=0?'+':'')+x.toFixed(3);
  function feats(a,b){
    const w=v=>Math.max(v[2]-v[0],1e-3), h=v=>Math.max(v[3]-v[1],1e-3), cx=v=>(v[0]+v[2])/2, cy=v=>(v[1]+v[3])/2;
    const dx=cx(b)-cx(a), dy=cy(b)-cy(a);
    const ov=Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]));
    return [['dx',dx,'lệch tâm ngang (có dấu)'],['dy',dy,'lệch tâm dọc (+ = key ở dưới)'],['gap_below',b[1]-a[3],'> 0: key bắt đầu dưới query'],['gap_above',a[1]-b[3],'> 0: key kết thúc trên query'],
      ['hov',ov/Math.min(w(a),w(b)),'độ chồng ngang'],['lh',Math.log(h(b)/h(a)),'log tỉ lệ cao'],['lw',Math.log(w(b)/w(a)),'log tỉ lệ rộng'],['dist',Math.hypot(dx,dy),'khoảng cách (P1 chỉ có cái này)']];
  }
  function upd(){
    const s=S[sel.value], W=200, H=260;
    const box=(v,c)=>`<rect x="${v[0]*W}" y="${v[1]*H}" width="${(v[2]-v[0])*W}" height="${(v[3]-v[1])*H}" fill="${c}" fill-opacity=".25" stroke="${c}" stroke-width="1.5"/><text x="${(v[0]+v[2])/2*W}" y="${(v[1]+v[3])/2*H+4}" font-size="11" text-anchor="middle" fill="var(--ink)">${v[4]}</text>`;
    svg.innerHTML=box(s.k,'var(--img)')+box(s.q,'var(--text)')+`<text x="6" y="${H-8}" font-size="10" fill="var(--muted)">xanh = query, cam = key</text>`;
    let h='<tr><th>Đặc trưng</th><th>Giá trị</th><th>Ý nghĩa</th></tr>';
    feats(s.q,s.k).forEach(r=>{h+=`<tr${r[0]==='dist'?' style="opacity:.75"':''}><td class="mono">${r[0]}</td><td class="mono">${f(r[1])}</td><td style="font-size:13px">${r[2]}</td></tr>`;});
    tb.innerHTML=h; note.innerHTML=s.note;
  }
  sel.addEventListener('change',upd); upd();
})();

// ---------- chunking demo ----------
(function(){
  const BL=[8,22,6,14,30,5,9,18,7,26,4,12];   // tokens per block (1 word = 1 token here)
  const MAX=60, CARRY=15;
  const blocks=[]; BL.forEach((n,b)=>{for(let i=0;i<n;i++)blocks.push(b);});
  const N=blocks.length;
  function chunk(smart){
    const out=[];let start=0;
    while(start<N){
      let end=Math.min(N,start+MAX);
      if(smart&&end<N){let b=end;while(b>start&&blocks[b-1]===blocks[end])b--; if(b>start&&end-b<=CARRY)end=b;}
      out.push([start,end]);start=end;
    }
    return out;
  }
  const COLS=['#2f6fd6','#e07b39','#8a5cd1','#2e8b57','#c0392b','#0f766e','#b45309','#6b7280','#db2777','#4f46e5','#65a30d','#0891b2'];
  function render(ch,title){
    let torn=0;
    let h=`<div style="margin:10px 0 4px;font-weight:600">${title}: ${ch.length} đoạn</div>`;
    ch.forEach(([s,e],ci)=>{
      h+=`<div style="display:flex;align-items:center;gap:6px;margin:3px 0"><span class="mono muted" style="width:62px;font-size:12px">đoạn ${ci+1}</span><div style="display:flex;flex:1;min-width:0;border:1px solid var(--line);border-radius:4px;overflow:hidden;height:22px">`;
      let i=s;
      while(i<e){let j=i;while(j<e&&blocks[j]===blocks[i])j++;
        const b=blocks[i], full=BL[b], isTorn=(j-i)<full; if(isTorn)torn++;
        h+=`<div title="block ${b+1}: ${j-i}/${full} token" style="width:${(j-i)/MAX*100}%;background:${COLS[b%COLS.length]};opacity:.75;${isTorn?'outline:2px solid var(--bad);outline-offset:-2px;':''}color:#fff;font-size:10px;display:flex;align-items:center;justify-content:center">${j-i>=4?'B'+(b+1):''}</div>`;
        i=j;}
      h+=`</div><span class="mono muted" style="font-size:12px;width:52px">${e-s} tk</span></div>`;
    });
    return [h,torn];
  }
  const [h1,t1]=render(chunk(false),'B2 / P1 (cắt theo số token)');
  const [h2,t2]=render(chunk(true),'P2 (cắt theo ranh giới block, ngưỡng 15)');
  document.getElementById('chunkDemo').innerHTML=h1+`<div class="cap">${t1} mảnh block bị xé.</div>`+h2+
    `<div class="cap">${t2} mảnh block bị xé. Block dài hơn ngưỡng (ví dụ B5 với 30 token) vẫn có thể bị cắt; các block ngắn như caption, tiêu đề, ô bảng thì được giữ nguyên.</div>`;
})();

// ---------- params ----------
(function(){
  const d=768;
  const emb=(9+3+3+6+7+5+6)*d;
  const enc=2*(4*(d*d+d)+(d*1024+1024)+(1024*d+d)+2*2*d);
  const rows=[
    ['7 bảng embedding đầu vào','(9 + 3 + 3 + 6 + 7 + 5 + 6) × 768',emb,'P1 có 6 bảng; +region_kind (5), +density (6), −docpos'],
    ['docpos_emb (trong block head)','6 × 768',6*d,'chuyển chỗ'],
    ['box_proj','Linear(4 → 768)',4*d+d,''],
    ['rel_mlp','Linear(8→64) + GELU + Linear(64→8)',8*64+64+64*8+8,'thay dist_scale (8)'],
    ['Transformer block head','2 lớp, 8 head, FFN 1024',enc,''],
    ['LayerNorm + out','2·768 + Linear(768 → 12)',2*d+d*12+12,'']];
  const tot=rows.reduce((a,r)=>a+r[2],0);
  const f=n=>n.toLocaleString('vi-VN');
  let h='';rows.forEach(r=>h+=`<tr><td>${r[0]}${r[3]?`<div class="cap" style="margin:0">${r[3]}</div>`:''}</td><td class="mono" style="font-size:12.5px">${r[1]}</td><td class="mono">${f(r[2])}</td></tr>`);
  h+=`<tr><th colspan="2">Tổng phần mới</th><th class="mono">${f(tot)} ≈ ${(tot/1e3).toFixed(1).replace('.',',')}K</th></tr>`;
  document.getElementById('p2Params').insertAdjacentHTML('beforeend',h);
})();


// ---------- shared: architecture highlighter + stacked bar ----------
function pgHighlighter(btnId, wrapId, descId, DESC){
  const btns=document.getElementById(btnId), wrap=document.getElementById(wrapId), desc=document.getElementById(descId);
  if(!btns||!wrap) return;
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
function pgStack(id,parts,total,legendId){
  const el=document.getElementById(id); if(!el) return;
  el.innerHTML=parts.map(p=>`<div title="${p[0]}: ${(p[1]/1e6).toFixed(3)}M" style="width:${Math.max(.3,p[1]/total*100)}%;background:${p[2]}"></div>`).join('');
  if(legendId){document.getElementById(legendId).innerHTML=parts.map(p=>`<span><i style="background:${p[2]}"></i>${p[0]} · <b class="mono">${p[1]>=1e5?(p[1]/1e6).toFixed(2).replace('.',',')+'M':p[1].toLocaleString('vi-VN')}</b></span>`).join('');}
}

pgHighlighter('p2Btns','p2Arch','p2Desc',{
  all:'<b>Toàn bộ P2.</b> So với LayoutLMv3: thêm đầu vào ở tầng 1, 7 bảng embedding ở tầng 2, Block Context Head ở tầng 4, focal loss + 2 nhóm LR ở tầng 5. Tầng 3 (encoder) không đổi.',
  base:'<b>LayoutLMv3 gốc (= B2).</b> Khung xám được giữ nguyên cả ở P1 lẫn P2.',
  p1:'<b>Phần P2 kế thừa từ P1</b> (xanh nét đứt): 5 bảng embedding font/region, khung Block Context Head (pool, box_proj, Transformer 2 lớp, LN + Linear, cộng residual), focal loss, khởi tạo 0.',
  1:'<b>① Graphic v2</b> · tầng 1 và 2. Parser đếm 4 loại lệnh vẽ trong mỗi vùng → luật phân loại raster / rules / vector và mật độ chữ → 2 cột mới trong style_ids → 2 bảng embedding mới (5×768 và 6×768) cộng vào word embedding. +8.448 tham số.',
  2:'<b>② Bias quan hệ có hướng</b> · tầng 4, bên trong Transformer của Block Head. Bỏ bias −softplus(k)·khoảng cách (8 tham số), thay bằng MLP 8 → 64 → 8 head trên 8 đặc trưng hình học của từng cặp block. +1.088 tham số ròng.',
  3:'<b>③ DocPos chuyển chỗ</b> · bỏ khỏi tầng 2 (không cộng vào token nữa), đưa xuống tầng 4 (cộng vào vector block). Đầu vào đổi từ cột 6 của style_ids thành 1 số docpos cho cả đoạn. Số tham số không đổi (6×768).',
  4:'<b>④ Cắt đoạn theo block</b> · tầng 1 (dataset). Block ngắn (≤ 128 token con) không bị cắt đôi giữa 2 đoạn; Block Head nhận tối đa 256 block thay vì 128. Không thêm tham số.',
  5:'<b>⑤ Learning rate riêng</b> · tầng 5. Encoder và token head: 3e-5 như mọi model. Mọi phần mới (7 bảng embedding + Block Head): 1e-4. Không thêm tham số.',
  6:'<b>⑥ Chấm val đúng</b> · tầng 5. Thêm label_names=["labels"] để Trainer không coi block_labels là nhãn khi tính macro-F1 val. Ảnh hưởng tới việc chọn checkpoint, không đổi kiến trúc.'
});

// ---------- bias heatmaps ----------
(function(){
  const B=[['Hình',[0.10,0.08,0.90,0.34],'var(--wpa)'],['Cap.H',[0.18,0.37,0.82,0.42],'var(--ok)'],['Cap.B',[0.18,0.50,0.82,0.55],'var(--ok)'],['Bảng',[0.10,0.58,0.90,0.80],'var(--text)'],['Thân',[0.06,0.85,0.94,0.96],'var(--muted)']];
  const pg=document.getElementById('biasPage');
  if(pg){pg.innerHTML=`<rect x="0" y="0" width="300" height="300" rx="8" fill="var(--bg)" stroke="var(--line)"/>`+B.map(b=>{const [x0,y0,x1,y1]=b[1];return `<rect x="${x0*300}" y="${y0*300}" width="${(x1-x0)*300}" height="${(y1-y0)*300}" rx="4" fill="${b[2]}" opacity=".75"/><text x="${(x0+x1)*150}" y="${(y0+y1)*150+5}" font-size="13" text-anchor="middle" fill="#fff" font-weight="700">${b[0]}</text>`;}).join('');}
  const c=b=>[(b[0]+b[2])/2,(b[1]+b[3])/2];
  function geo(i,j){const a=B[i][1],b=B[j][1];const [ax,ay]=c(a),[bx,by]=c(b);
    const ov=Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))/Math.min(a[2]-a[0],b[2]-b[0]);
    return {d:Math.hypot(bx-ax,by-ay),gapAbove:a[1]-b[3],gapBelow:b[1]-a[3],ov};}
  const p1=(i,j)=>-0.69*geo(i,j).d;
  const p2=(i,j)=>{const g=geo(i,j);let v=-0.69*g.d;
    if(i===1&&g.gapAbove>=-0.01) v+=1.4*g.ov*Math.exp(-Math.max(0,g.gapAbove)/0.06);
    if(i===2&&g.gapBelow>=-0.01) v+=1.4*g.ov*Math.exp(-Math.max(0,g.gapBelow)/0.06);
    if(i===0&&j===1) v+=0.6; if(i===3&&j===2) v+=0.6;
    if(i===1&&j===3) v-=0.4; if(i===2&&j===0) v-=0.4;
    return v;};
  function render(id,f){
    const el=document.getElementById(id); if(!el) return;
    const M=B.map((_,i)=>B.map((_,j)=>f(i,j)));
    const all=M.flat(), lo=Math.min(...all), hi=Math.max(...all);
    let h='<table class="heat"><tr><th>i \\ j</th>'+B.map(b=>`<th>${b[0]}</th>`).join('')+'</tr>';
    M.forEach((row,i)=>{h+=`<tr><th>${B[i][0]}</th>`+row.map(v=>{const a=(v-lo)/(hi-lo||1);return `<td style="background:rgba(226,81,43,${(0.08+0.85*a).toFixed(2)});color:${a>0.55?'#fff':'var(--ink)'}">${v.toFixed(2).replace('.',',')}</td>`;}).join('')+'</tr>';});
    el.innerHTML=h+'</table>';
  }
  render('biasP1',p1); render('biasP2',p2);
})();

// ---------- LR schedule ----------
(function(){
  const svg=document.getElementById('lrPlot'); if(!svg) return;
  const W=760,H=300,L=70,R=20,T=20,Bm=46,pw=W-L-R,ph=H-T-Bm,ymax=1.1e-4;
  const X=t=>L+t*pw, Y=v=>T+ph-v/ymax*ph;
  const lr=(t,peak)=>t<0.06?peak*t/0.06:peak*0.5*(1+Math.cos(Math.PI*(t-0.06)/0.94));
  let h=`<rect x="${L}" y="${T}" width="${pw}" height="${ph}" fill="none" stroke="var(--line)"/>`;
  [0,2.5e-5,5e-5,7.5e-5,1e-4].forEach(v=>{h+=`<line x1="${L}" y1="${Y(v)}" x2="${L+pw}" y2="${Y(v)}" stroke="var(--line)"/><text x="${L-8}" y="${Y(v)+4}" font-size="11" text-anchor="end" fill="var(--muted)">${v===0?'0':v.toExponential(1).replace('.',',')}</text>`;});
  [0,0.25,0.5,0.75,1].forEach(t=>{h+=`<text x="${X(t)}" y="${T+ph+18}" font-size="11" text-anchor="middle" fill="var(--muted)">${Math.round(t*100)}%</text>`;});
  h+=`<text x="${L+pw/2}" y="${H-6}" font-size="12" text-anchor="middle" fill="var(--muted)">tiến độ huấn luyện (bước)</text>`;
  h+=`<rect x="${X(0)}" y="${T}" width="${X(0.06)-X(0)}" height="${ph}" fill="var(--img)" opacity=".1"/><text x="${X(0.03)}" y="${T+14}" font-size="10" text-anchor="middle" fill="var(--muted)">warm-up</text>`;
  [[1e-4,'var(--chg)','module mới · 1e-4 (chỉ P2)'],[3e-5,'var(--text)','backbone · 3e-5 (mọi model)']].forEach(([pk,c,lab],i)=>{
    let d='';for(let k=0;k<=200;k++){const t=k/200;d+=(k?'L':'M')+X(t).toFixed(1)+','+Y(lr(t,pk)).toFixed(1);}
    h+=`<path d="${d}" fill="none" stroke="${c}" stroke-width="3"/><rect x="${W-260}" y="${T+14+i*22}" width="14" height="4" fill="${c}"/><text x="${W-240}" y="${T+20+i*22}" font-size="12" fill="var(--ink)">${lab}</text>`;
  });
  svg.innerHTML=h;
})();

// ---------- parameter delta ----------
(function(){
  const el=document.getElementById('deltaChart'); if(!el) return;
  const rows=[['P1 (phần mới so với LayoutLMv3)',7920916,'base'],['① + region_kind_emb (5×768)',3840,'+'],['① + region_dens_emb (6×768)',4608,'+'],['② + rel_mlp (8→64→8)',1096,'+'],['② − dist_scale',-8,'-'],['③ docpos_emb chuyển chỗ',0,'0'],['P2 (phần mới so với LayoutLMv3)',7930452,'base']];
  const sc=380/4608;
  el.innerHTML='<p style="margin:0 0 10px"><b>Từ P1 sang P2: +9.536 tham số</b> (cộng dồn từng thay đổi)</p>'+rows.map(r=>{
    let bar;
    if(r[2]==='base') bar=`<span class="mono" style="font-weight:700">${r[1].toLocaleString('vi-VN')}</span>`;
    else if(r[2]==='0') bar=`<span class="muted">±0 (vẫn 4.608, chỉ đổi vị trí)</span>`;
    else bar=`<div style="display:flex;align-items:center;gap:8px"><div style="width:${Math.max(3,Math.abs(r[1])*sc)}px;height:16px;border-radius:4px;background:${r[1]<0?'var(--bad)':'var(--chg)'}"></div><span class="mono">${r[1]>0?'+':''}${r[1].toLocaleString('vi-VN')}</span></div>`;
    return `<div style="display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:12px;align-items:center;padding:6px 0;border-bottom:1px solid var(--line)"><span>${r[0]}</span>${bar}</div>`;
  }).join('');
  pgStack('stackP2new',[['Transformer 2 lớp',7880192,'var(--new)'],['LN + Linear(12)',10764,'var(--wpa)'],['5 bảng embedding từ P1',21504,'var(--text)'],['2 bảng Graphic v2',8448,'var(--chg)'],['docpos_emb',4608,'var(--img)'],['box_proj',3840,'var(--muted)'],['rel_mlp',1096,'var(--bad)']],7930452,'stackP2newLegend');
})();
