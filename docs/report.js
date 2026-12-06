const byId = (id) => document.getElementById(id);
const fmt = (n) => Number(n).toLocaleString('zh-TW');
const pct = (a,b) => b ? (100*a/b).toFixed(1)+'%' : '—';
const escapeHtml = (s) => String(s).replace(/[&<>"']/g, c =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const accent = '#8c4a2b';
const ink = '#30241e';
const paper = '#f6eee2';
const muted = '#65564b';
const lineColor = '#ccbbaa';
const pidLink = (pid) => 'https://dblp.org/pid/'+pid.split('/').map(encodeURIComponent).join('/');
const safeURL = (str) => {
  const url = new URL(str);
  return url.protocol === 'https:' ? escapeHtml(url.href) : '#';
};

function drawLine(ctx, a, b, color, width) {
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.beginPath();
  ctx.moveTo(a[0],a[1]);
  ctx.lineTo(b[0],b[1]);
  ctx.stroke();
}

function label(ctx, str, x, y, size, color, weight = 600) {
  ctx.fillStyle = color;
  ctx.font = weight+' '+size+'px sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(str,x,y);
}

function drawVenueMap(canvas, pairs) {
  const ctx = canvas.getContext('2d');
  const pos = {ACL:[101,84],CHI:[448,84],EDM:[101,309],LAK:[448,309]};
  const offsets = {'ACL–CHI':[0,-20],'ACL–EDM':[-20,0],'CHI–LAK':[20,0],
    'EDM–LAK':[0,19],'ACL–LAK':[87,56],'CHI–EDM':[-87,56]};
  const max = Math.max(...Object.values(pairs),1);
  for (const [k,n] of Object.entries(pairs)) {
    if (!n) continue;
    const [a,b] = k.split('–').map(v=>pos[v]);
    drawLine(ctx,a,b,accent,1.4+8*n/max);
  }
  for (const [k,n] of Object.entries(pairs)) {
    if (!n) continue;
    const [a,b] = k.split('–').map(v=>pos[v]);
    const d = offsets[k];
    const x = (a[0]+b[0])/2+d[0];
    const y = (a[1]+b[1])/2+d[1];
    ctx.fillStyle=paper;
    ctx.fillRect(x-18,y-12,36,24);
    label(ctx,String(n),x,y,19,accent);
  }
  for (const [v,p] of Object.entries(pos)) {
    ctx.fillStyle=ink;
    ctx.beginPath();
    ctx.arc(p[0],p[1],32,0,Math.PI*2);
    ctx.fill();
    label(ctx,v,p[0],p[1],18,paper);
  }
}

function drawEgo(canvas, ego) {
  const ctx = canvas.getContext('2d');
  const center = [425,207];
  const places = [[185,98],[185,320],[665,98],[665,320]];
  const ordered = [...ego.alters].sort((a,b)=>
    a.venues.join().localeCompare(b.venues.join()) || a.name.localeCompare(b.name));
  const position = new Map([[ego.pid,center]]);
  ordered.forEach((a,i)=>position.set(a.pid,places[i]));
  for (const [a,b,w] of ego.edges) {
    const egoTie = a===ego.pid || b===ego.pid;
    drawLine(ctx,position.get(a),position.get(b),egoTie?accent:lineColor,
      Math.min(7,1.5+1.2*w));
  }
  for (const [pid,p] of position) {
    const isEgo=pid===ego.pid;
    const person=isEgo?ego:ordered.find(a=>a.pid===pid);
    ctx.beginPath();
    ctx.fillStyle=isEgo?accent:ink;
    ctx.arc(p[0],p[1],isEgo?15:9,0,Math.PI*2);
    ctx.fill();
    for (const [value,dy,font] of [[person.name,35,20],[person.venues.join('／'),61,16]]) {
      ctx.font=font+'px sans-serif';
      const width=ctx.measureText(value).width+18;
      ctx.fillStyle=paper;
      ctx.fillRect(p[0]-width/2,p[1]+dy-13,width,26);
      label(ctx,value,p[0],p[1]+dy,font,ink);
    }
  }
}

function paperList(keys,papers) {
  return keys.slice().sort((a,b)=>papers[b].year-papers[a].year || a.localeCompare(b))
    .map(key=>{
      const p = papers[key];
      return '<li><strong>'+p.venue+' '+p.year+'</strong>　<a href="'+safeURL(p.url)+'">'+
        escapeHtml(p.title)+'</a></li>';
    }).join('');
}

function renderDetails(person, papers) {
  const detail=byId('author-detail');
  detail.hidden=false;
  detail.innerHTML='<h3 tabindex="-1" id="detail-title">'+escapeHtml(person.name)+'</h3>'+
    '<p><a href="'+pidLink(person.pid)+'">查閱 DBLP 作者頁</a>　'+person.venues.join('／')+'</p>'+
    '<p>跨會議開放楔形 <strong>'+fmt(person.wedge)+'</strong> · 全網加權中介中心性 <strong>'+
    person.bc.toFixed(5)+'</strong></p><ul>'+paperList(person.papers,papers)+'</ul>';
  byId('detail-title').focus();
}

function bindExplorer(data) {
  let shown=15;
  const tbody=byId('authors');
  const search=byId('search');
  const venue=byId('venue');
  const order=byId('order');
  const more=byId('more');
  const selectedName=()=>search.value.normalize('NFKC').trim().toLowerCase();
  function render() {
    let list=data.authors.filter(a=>
      (!venue.value||a.venues.includes(venue.value)) &&
      a.name.normalize('NFKC').toLowerCase().includes(selectedName()));
    if (order.value==='wedge') list.sort((a,b)=>b.wedge-a.wedge||b.pair-a.pair);
    if (order.value==='bc') list.sort((a,b)=>b.bc-a.bc||b.pair-a.pair);
    tbody.innerHTML=list.slice(0,shown).map(a=>
      '<tr><td><button type="button" class="name-button" data-person="'+escapeHtml(a.pid)+'">'+
      escapeHtml(a.name)+'</button></td><td>'+a.venues.join('／')+'</td><td>'+a.pair+
      '</td><td>'+fmt(a.wedge)+'</td><td>'+a.bc.toFixed(5)+'</td><td>'+a.count+'</td></tr>').join('');
    byId('results').textContent=list.length ?
      '顯示 '+Math.min(shown,list.length)+'／'+list.length+' 位跨會議作者' :
      '沒有符合條件的跨會議作者。';
    more.hidden=shown>=list.length;
  }
  for (const control of [search,venue,order]) {
    control.addEventListener(control===search?'input':'change',()=>{
      shown=15;
      byId('author-detail').hidden=true;
      render();
    });
  }
  tbody.addEventListener('click',(event)=>{
    const button=event.target.closest('[data-person]');
    if (button) renderDetails(data.authors.find(a=>a.pid===button.dataset.person),data.papers);
  });
  more.addEventListener('click',()=>{shown+=15;render();});
  render();
}

function method(summary) {
  const d=summary.decisions;
  const all=Object.values(d).reduce((a,b)=>a+b);
  const main=all-d.other_track;
  const candidate=main-d.no_title_match;
  const table='<div class="table-scroll"><table><thead><tr><th scope="col">會議</th><th scope="col">年份</th>'+
    '<th scope="col">場域紀錄</th><th scope="col">主會議</th><th scope="col">納入</th></tr></thead><tbody>'+
    summary.coverage.map(r=>'<tr><th scope="row">'+r.venue+'</th><td>'+r.year+'</td><td>'+fmt(r.all)+
      '</td><td>'+(r.all?fmt(r.main):'未檢得')+'</td><td>'+(r.all?fmt(r.keep):'—')+'</td></tr>').join('')+
    '</tbody></table></div>';
  return `<details open><summary>擷取與範圍</summary>
    <p>於 ${summary.retrieved} 查詢 <a href="https://sparql.dblp.org/">DBLP RDF／SPARQL</a>。
    逐會議、逐年擷取 Inproceedings，用獨立的 COUNT 查詢核對不重複書目筆數。
    以目錄頁（listedOnTocPage）及論文集隸屬關係（publishedAsPartOf）識別主會議。ACL 保留長、短論文卷，排除 Findings、展示、學生研討與產業軌。CHI 排除 Extended Abstracts。LAK 以 DBLP 主卷為界；EDM 主卷另與官方論文集的 Full Papers／Short Papers 對照，排除教程、海報、展示、產業軌與博士論壇。</p>
    <p><strong>${fmt(all)} 筆場域紀錄 → ${fmt(main)} 筆主會議 → ${fmt(candidate)} 筆標題候選 → ${fmt(summary.papers)} 篇納入。</strong>
    EDM 2026 在本次 DBLP 查詢無紀錄，<a href="https://educationaldatamining.org/EDM2026/proceedings/">會議官網另有論文集</a>。
    回查 <a href="https://aclanthology.org/volumes/2024.acl-short/">ACL Anthology 的 ACL 2024 短論文卷</a> 後，再透過 DBLP 論文集隸屬關係核對該卷的 68 筆資料。</p>
    ${table}</details>
    <details><summary>篩題、複核與去重</summary>
    <p>標題做 Unicode NFKC 正規化、統一大小寫與連字號。用單詞邊界辨識大型語言模型（LLM、MLLM）、生成式 AI 與具名模型（ChatGPT、GPT-4、Stable Diffusion 等），並用方法與應用詞找出擴充候選。2026 年 12 月 6 日補查獨立的 GPT、GPTs 及 generative pre-training／pretrained 等拼法，依標題納入 23 篇，並用 DBLP 補查 122 筆作者與論文的關係。</p>
    <p>最後納入 ${fmt(d.narrow)} 篇明確命中核心詞、${fmt(d.extended)} 篇命中明確生成任務或技術、${d.manual_include} 篇經人工判定納入的邊界案例。因標題線索不足而排除 ${fmt(d.ambiguous)} 篇，另人工排除 ${d.manual_exclude} 篇。複核以選定的邊界及橋接案例為主，判定表保留所有書目與規則命中。</p>
    <p>以 DBLP publication key 合併重複查詢結果，並用規格化 DOI 搜尋跨 key 重複。主會議樣本中無新增的 DOI 去重排除。EDM 2024 的〈Leveraging Large Language Models for Next-Generation Educational Technologies〉雖在 DBLP 卷中，但官方列為教程，因此排除。每篇判定與 EDM 官方軌別皆保留在資料包供抽查。</p></details>
    <details><summary>作者識別與兩種網絡</summary>
    <p>從 DBLP 的 authoredBy 關係取得個人識別碼（PID）。同 PID 合併，不同 PID 即使顯示名稱相同也保留。每篇論文與 DBLP 宣告作者數核對，${summary.discrepancies} 篇不符，${summary.missing} 篇無 PID。仍可能存在 DBLP 尚未修正的同名與改名問題。</p>
    <p>作者—會議網絡以同一 PID 的主會議發表為邊，同一作者的多篇論文合併成一條作者—會議邊；作者出現在 k 個會議即貢獻 k(k−1)/2 個會議配對。合著網絡為無向圖，一篇 n 人論文為每一對不同作者加 1，同一對合著多篇累加權重。</p>
    <p>全網中介中心性用 1／共同論文數當距離，再除以其餘作者兩兩配對的組合數。此網絡有 ${fmt(summary.edge_count)} 條不重複合著邊與 ${fmt(summary.components)} 個連通分量。局部跨會議開放楔形要求同一位作者 A 在會議甲和 B 合著，在會議乙和 C 合著，兩條邊的會議集合沒有交集，且 B、C 在樣本中沒有直接合著。每一組 B、C 只計一次。</p></details>
    <details><summary>敏感度與推論限制</summary>
    <p>全樣本前十位作者占會議配對 ${pct(summary.top10,summary.links)}。只留核心詞時為 ${pct(summary.narrow.top10,summary.narrow.links)}，只看 2022–2025 時為 ${pct(summary.pre_2026.top10,summary.pre_2026.links)}。樣本只涵蓋四個主會議與可辨識的標題。作者可能在其他場域合作，且書目收錄深度可能因會議與年份而異。</p>
    <p>主會議檢索沒有納入機構層級的任職時間資料，結果只在作者層級作解讀。開放楔形受作者發表量與團隊大小影響，也可能在更完整的網絡中出現第三條邊。</p></details>`;
}

function resultsTable(headers, rows) {
  const head = headers.map(cell => '<th scope="col">' + cell + '</th>').join('');
  const body = rows.map(([label, ...cells]) =>
    '<tr><th scope="row">' + label + '</th>' +
    cells.map(cell => '<td>' + cell + '</td>').join('') + '</tr>'
  ).join('');
  return '<table><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>';
}

function render(data) {
  const s = data.summary;
  const widest = data.authors[0];
  const bridge = s.ego;
  const three = data.authors.filter(a => a.venues.length === 3).map(a => escapeHtml(a.name)).join('、');
  const pairs = Object.entries(s.pairs).sort((a,b) => b[1] - a[1]);
  const percent = n => (100*n).toFixed(2) + '%';
  const leader = escapeHtml(bridge.name);
  const pairShare = pct(s.top10, s.links);
  const bridgeShare = pct(s.wedge_top10, s.wedge_total);
  byId('headline').textContent = widest.name + ' 在四個會議都有論文。' + bridge.name +
    ' 在 ACL 和 CHI 的合著網絡中形成最多橋接組合，共 ' + fmt(bridge.wedge) + ' 組。';
  byId('stats').innerHTML = [
    [fmt(s.papers), '納入論文'],
    [fmt(s.authors), '不重複作者'],
    [fmt(s.cross), '跨會議作者（' + pct(s.cross,s.authors) + '）'],
    [bridgeShare, '橋接組合前十人占比']
  ].map(([v,l]) => '<div class="stat"><strong>'+v+'</strong><span>'+l+'</span></div>').join('');
  byId('conclusions').innerHTML = `
    <article class="finding">
      <h3><span>RQ1</span> 誰在最多會議發表？</h3>
      <p><strong>${escapeHtml(widest.name)}</strong> 是唯一橫跨 ACL、CHI、EDM、LAK 的作者。她的 ${widest.count} 篇論文涵蓋設計構思與 AI 家教等主題。${three} 各在三個會議發表，其餘 ${s.venue_degree[1]} 位跨界作者各涵蓋兩個會議。</p>
    </article>
    <article class="finding">
      <h3><span>RQ2</span> 誰在不同會議的合作者之間形成最多橋接組合？</h3>
      <p><strong>${leader}</strong> 在不同會議分別與兩人合著，這兩人彼此又沒有共同論文。符合此條件的合作者配對共有 ${fmt(bridge.wedge)} 組，居樣本首位。<a href="#network">看合著案例</a></p>
      <p>按全網加權中介中心性排名，前十人中有 ${s.cross_in_top10_bc} 位跨會議作者。這個指標衡量一位作者位於多少合著最短路徑上，路徑也可能只在同一個會議內。</p>
    </article>
    <article class="finding">
      <h3><span>RQ3</span> 跨會議合作是否集中在少數作者身上？</h3>
      <p>按會議配對數排名，前十人占全部配對的 <strong>${pairShare}</strong>（${s.top10}／${s.links}）。按橋接組合數排名，前十人占全部橋接組合的 <strong>${bridgeShare}</strong>（${fmt(s.wedge_top10)}／${fmt(s.wedge_total)}）。以此衡量，合著橋接較集中。</p>
      <p class="quiet">一人發表於三個會議會產生三筆會議配對。只在兩個會議發表者各得一筆，這些人在配對數上並列。橋接組合數也受團隊大小及發表篇數影響。</p>
    </article>`;
  byId('overlap-note').textContent = 'ACL 與 CHI 共有 ' + s.pairs['ACL–CHI'] +
    ' 位作者，人數最多。考慮作者群規模後，EDM 與 LAK 的重疊率最高，達 ' +
    percent(s.overlap['EDM–LAK'].jaccard) + '。';
  byId('pairs').innerHTML = resultsTable(['會議配對','共有作者','合併去重後','重疊率'],
    pairs.map(([k,n]) => [k,fmt(n),fmt(s.overlap[k].union),percent(s.overlap[k].jaccard)]));
  const samples = [['完整樣本',s],['只留核心詞',s.narrow],['2022–2025',s.pre_2026]];
  const retained = (n,all) => fmt(n) + '（' + pct(n,all) + '）';
  byId('robustness').innerHTML = `
    <p>只保留核心詞時，${leader} 仍居首位。他的三篇 ACL 論文都在 2026 年發表，排除該年後只剩 CHI，跨會議橋接組合降為零。此時 <strong>${escapeHtml(s.pre_2026.leader_name)}</strong> 以 ${s.pre_2026.max_wedge} 組居首。</p>
    <h3>各樣本的橋接者與集中程度</h3>
    <div class="table-scroll">${resultsTable(['樣本','橋接組合最多的作者','組數','配對前十占比','橋接前十占比'],
      samples.map(([label,t]) => [label,escapeHtml(t.leader_name),t.max_wedge,pct(t.top10,t.links),pct(t.wedge_top10,t.wedge_total)]))}</div>
    <h3>相對於完整樣本的保留情形</h3>
    <div class="table-scroll">${resultsTable(['樣本','論文','作者（保留率）','合著邊（保留率）','跨界作者'],
      samples.map(([label,t]) => [label,fmt(t.papers),retained(t.authors,s.authors),retained(t.edge_count,s.edge_count),t.cross]))}</div>
    <p class="quiet">截至 2025 年，${s.pre_2026.cross} 位跨界作者都只有一組會議配對。此時配對前十占比由人數決定。所有比較均限於四個會議的 DBLP 樣本，無法由合著紀錄判定實際知識傳遞或研究品質。</p>`;
  byId('ego-title').textContent=s.ego.name+' 的 '+fmt(s.ego.wedge)+' 組橋接怎麼算？';
  byId('ego-note').textContent='圖中只選四名合作者。線越粗，共同發表的論文越多。兩側的會議標籤表示各自與中心作者合著的場域。';
  byId('ego-evidence').innerHTML='<details><summary>查看與中心作者合著的論文</summary>'+
    s.ego.alters.map(a=>'<h3>'+escapeHtml(a.name)+'</h3><ul>'+paperList(a.papers,data.papers)+'</ul>').join('')+
    '</details>';
  byId('method-body').innerHTML=method(s);
  drawVenueMap(byId('venue-map'),s.pairs);
  drawEgo(byId('ego'),s.ego);
  bindExplorer(data);
}

function getReport() {
  if (window.embeddedReportData) return Promise.resolve(window.embeddedReportData);
  return fetch('report_data.json').then(r=>{
    if (!r.ok) throw new Error('HTTP '+r.status);
    return r.json();
  });
}

getReport().then(render).catch(error=>{
  byId('status').textContent='分析資料載入失敗。請重新整理網頁，或從資料與簡報區段下載分析檔案。';
  console.error(error);
});
