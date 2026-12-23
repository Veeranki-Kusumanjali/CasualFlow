/* Meaningful, accessible visual components; all displayed values use real workspace data. */
const signalColors=["#3ccbb1","#bca8ff","#f6bd62","#ff758b"];
function milestone(s){const e=s.events||[];return e.includes("purchase")?"Purchase":e.includes("checkout")?"Checkout":e.includes("add_to_cart")?"Cart":e.includes("view_product")?"Product view":"Visit"}
function band(s){return s.risk===null?"Purchased":s.risk<30?"Low":s.risk<60?"Medium":s.risk<80?"High":"Critical"}
function flowViz(t){
 if(!t?.stages?.length)return empty("No journey stages available.");
 const max=Math.max(1,...t.stages.map(x=>x.count));
 return '<div class="signal-flow">'+t.stages.map((n,i)=>{
  const next=t.stages[i+1], link=next?t.links.find(l=>l.from===n.label&&l.to===next.label):null;
  return '<div class="flow-unit"><button class="flow-node" data-reached="'+esc(n.key)+'" aria-label="'+esc(n.label)+', '+n.count+' sessions; inspect"><div class="flow-node-top"><span class="flow-index">0'+(i+1)+'</span><span class="flow-symbol">'+["◉","◈","▣","↗","✓"][i]+'</span></div><strong>'+n.count+'</strong><span>'+esc(n.label)+'</span><div class="flow-meter"><i style="width:'+100*n.count/max+'%"></i></div><small>'+Math.round(100*n.count/max)+'% of peak stage</small></button>'+(next?'<div class="flow-connector" title="'+(link?.count||0)+' recorded consecutive stage paths"><span>'+String(link?.count||0)+'</span><i>→</i></div>':"")+'</div>'
 }).join("")+'</div><div class="flow-outcomes">'+t.stages.map(n=>'<div class="outcome-column"><span>'+esc(n.label)+'</span><div class="outcome-bar">'+["Purchased","Abandoned","Active"].map((k,i)=>'<i style="width:'+100*n.terminal[k]/Math.max(1,Object.values(n.terminal).reduce((a,b)=>a+b,0))+'%;background:'+["#3ccbb1","#ff758b","#bca8ff"][i]+'" title="'+k+': '+n.terminal[k]+'"></i>').join("")+'</div><small>'+Object.values(n.terminal).reduce((a,b)=>a+b,0)+' last-stage journeys</small></div>').join("")+'</div><div class="legend"><span><i style="background:#3ccbb1"></i>Purchased</span><span><i style="background:#ff758b"></i>Abandoned</span><span><i style="background:#bca8ff"></i>Active</span></div><p class="microcopy">Flow counts show consecutive reached milestones; last-stage strips group each session exactly once. Select a node to inspect associated journeys.</p>'
}
function heatmapViz(t,limit=99){
 if(!t?.heatmap?.length)return empty("No friction signals for this period.");
 const rows=t.heatmap.slice(0,limit),max=Math.max(1,...rows.flatMap(x=>x.counts));
 return '<div class="heat-scroll"><div class="heatmap" style="--heat-columns:'+t.columns.length+'"><span></span>'+t.columns.map(c=>'<span class="heat-col">'+esc(c)+'</span>').join("")+rows.map(r=>'<span class="heat-label">'+esc(r.friction)+'</span>'+r.counts.map((n,i)=>'<button class="heat-cell" style="--intensity:'+n/max+'" data-heat-friction="'+esc(r.friction)+'" data-heat-stage="'+esc(t.columns[i])+'" aria-label="'+esc(r.friction+', '+t.columns[i]+': '+n+' sessions')+'" title="'+esc(r.friction+' · '+t.columns[i]+': '+n)+'">'+n+'</button>').join("")).join("")+'</div></div><div class="section-title heat-footer"><span class="muted">Counts by last reached milestone; a session may have multiple issues.</span><div class="heat-key"><span>Low</span><i></i><span>High</span></div></div>'
}
function riskViz(o){
 const total=o.risk.reduce((a,b)=>a+b.count,0);let p=0;const stops=o.risk.map((r,i)=>{const prev=p;p+=100*r.count/Math.max(1,total);return signalColors[i]+" "+prev+"% "+p+"%"});
 return '<div class="risk-orbit-layout"><div class="risk-orbit" style="--ring:conic-gradient('+(total?stops.join(","):"var(--line) 0% 100%")+')" role="img" aria-label="'+o.risk.map(r=>esc(r.label+" "+r.count)).join(", ")+'"><div><strong>'+o.high_risk+'</strong><small>high / critical</small></div></div><div class="risk-click-list">'+o.risk.map((r,i)=>'<button class="risk-click" data-band="'+esc(r.label)+'"><i style="background:'+signalColors[i]+'"></i><span>'+r.label+'</span><strong>'+r.count+'</strong><span class="chev">→</span></button>').join("")+'</div></div><p class="microcopy">Risk scores are uncalibrated model signals. Select a band to inspect the cohort.</p>'
}
function activityViz(o){
 const m=Math.max(1,...o.trend.map(x=>x.sessions)); return '<div class="pulse-chart">'+[100,75,50,25,0].map(x=>'<div class="pulse-gridline" style="bottom:'+x+'%"></div>').join("")+
 '<div class="pulse-columns">'+o.trend.map(t=>'<button class="pulse-day" data-day="'+esc(t.date)+'" aria-label="'+esc(t.date)+': '+t.sessions+' sessions, '+t.purchases+' purchases, '+t.friction+' with friction"><div class="pulse-bars"><i style="height:'+100*t.sessions/m+'%" title="'+t.sessions+' sessions"></i><i style="height:'+100*t.purchases/m+'%" title="'+t.purchases+' purchases"></i><i style="height:'+100*t.friction/m+'%" title="'+t.friction+' with friction"></i></div><small>'+esc(t.date)+'</small></button>').join("")+'</div></div><div class="legend"><span><i style="background:#81a7ff"></i>Sessions</span><span><i style="background:#3ccbb1"></i>Purchases</span><span><i style="background:#f6bd62"></i>Friction</span></div>'
}
function constellationViz(rows){
 const points=rows.filter(r=>!r.in_workflow).slice(0,45);
 const max=Math.max(1,...points.map(x=>x.value));
 return '<div class="plot-area" role="group" aria-label="Opportunity map: risk horizontal axis, cart value vertical axis. Select a dot to inspect that journey."><div class="plot-y"><span>'+money(max)+'</span><span>'+money(max/2)+'</span><span>₹0</span></div><div class="plot-grid"><span class="plot-quadrant">Higher value · higher risk</span>'+points.map((r,i)=>'<button class="plot-point" data-session="'+esc(r.id)+'" style="--x:'+Math.min(97,Math.max(3,r.risk))+'%;--y:'+Math.min(95,Math.max(5,100*r.value/max))+'%;--size:'+(13+r.priority/8)+'px;--point:'+signalColors[Math.min(3,Math.floor(r.risk/25))]+';--n:'+i+'" title="'+esc(r.id+" · "+r.product+" · risk "+r.risk+" · "+money(r.value))+'" aria-label="'+esc(r.id+", risk "+r.risk+", "+money(r.value))+'"></button>').join("")+'</div><div class="plot-x"><span>0</span><span>50 · model risk score</span><span>100</span></div></div><p class="microcopy">Showing '+points.length+' highest-priority available carts. Point size reflects triage score; inspect a point or use the table below.</p>'
}
function contributionViz(s){
 if(s.purchased)return '<p class="muted">Abandonment scoring is not applicable after purchase. Post-purchase support remains available.</p>';
 if(!s.factors?.length)return '<p class="muted">No counted signals; the model intercept determines the score.</p>';
 const max=Math.max(.001,...s.factors.map(f=>Math.abs(f.contribution)));
 return '<div class="contributions">'+s.factors.map(f=>'<div class="contribution"><span>'+esc(f.signal)+'</span><div class="contribution-track"><i class="'+(f.contribution>=0?"positive":"negative")+'" style="--magnitude:'+Math.abs(f.contribution)/max*50+'%"></i></div><strong>'+f.contribution.toFixed(3)+'</strong></div>').join("")+'</div><p class="microcopy">Feature contributions in log-odds units. Positive values increase risk; negative values decrease it.</p>'
}
function scenarioGauge(value,label,sub){return '<div class="gauge"><div class="gauge-ring" style="--gauge:'+Math.max(0,Math.min(100,value))+'%" role="img" aria-label="'+esc(label+' '+value+' percent')+'"><strong>'+esc(value)+'%</strong></div><h3>'+esc(label)+'</h3><small>'+esc(sub)+'</small></div>'}
function summaryViz(label,value,description,icon,tone=""){
 return '<article class="signal-stat '+tone+'"><div class="signal-stat-top"><span>'+esc(label)+'</span><span class="signal-icon">'+icon+'</span></div><strong>'+esc(value)+'</strong><p>'+esc(description)+'</p></article>'
}
function snapshotStatus(){return '<span class="status-pill"><span class="status-dot"></span> Snapshot connected</span>'}
