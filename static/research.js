"use strict";
/* Research and automation workspace. All displayed metrics are API-derived. */
const fxPages=new Set(["recoveryiq","timingiq","profitguard","frictiondna","whatifiq","learnloop","experimentiq","trustguard","automation","connectors"]);
const fxDetailPages=new Set(["recoveryiq","timingiq","whatifiq"]);
const fx={research:null,auto:null,connectors:null,detail:null,sid:"",alternative:"",busy:false,error:""};
function fxPage(p){return fxPages.has(p)}
async function fxLoad(renderNow=true){
 const page=state.page;
 const [a,r,c]=await Promise.all([api("automation"),api("research"),api("connectors")]);
 fx.auto=a;fx.research=r;fx.connectors=c;
 if(fxDetailPages.has(page)){
  if(!fx.sid)fx.sid=r.decisions[0]?.sid||state.sessions[0]?.id||"";
  if(fx.sid){try{fx.detail=await api("research/session/"+encodeURIComponent(fx.sid))}catch(e){if(e.status===400){fx.sid=r.decisions[0]?.sid||"";fx.detail=fx.sid?await api("research/session/"+encodeURIComponent(fx.sid)):null}else throw e}}
 }
 if(renderNow&&fxPage(state.page))render()
}
const fxPct=v=>(Number(v||0)*100).toFixed(1)+"%";
const fxPP=v=>(Number(v||0)*100>=0?"+":"")+(Number(v||0)*100).toFixed(1)+" pp";
const fxMoney=v=>"₹"+Number(v||0).toLocaleString("en-IN",{maximumFractionDigits:2});
const fxOption=(a,b)=>'<option value="'+esc(a)+'" '+(a===b?"selected":"")+'>';
const fxWrite=()=>canWrite()?"":" disabled";
function fxNotice(text="Estimates come from randomized synthetic trials. Not verified real-world causal effects or revenue."){return '<div class="notice fx-notice"><strong>RESEARCH SANDBOX</strong><span>'+esc(text)+'</span></div>'}
function fxHead(title,desc,extra=""){return head(title,desc,extra+'<button class="btn secondary" data-fx="refresh">↻ Refresh</button>')}
function fxWait(title){return fxHead(title,"Loading the research and automation workspace.")+'<div class="card empty"><strong>Loading data…</strong><p>If the server is offline, refresh after starting Python.</p></div>'}
function fxTable(headers,rows){return '<div class="table-wrap"><table><thead><tr>'+headers.map(x=>'<th>'+esc(x)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'}
function fxSelect(){
 const rows=[...state.sessions.filter(s=>!s.purchased&&s.events.includes("add_to_cart")).sort((a,b)=>(b.risk||0)-(a.risk||0)).slice(0,150)];
 const selected=state.sessions.find(s=>s.id===fx.sid);
 if(selected&&!rows.some(s=>s.id===selected.id))rows.unshift(selected);
 if(!selected&&fx.detail&&fx.detail.sid===fx.sid)rows.unshift({id:fx.detail.sid,product:fx.detail.product,friction:fx.detail.friction});
 return '<div class="fx-select"><div class="form-field"><label for="fxSid">Investigate customer journey</label><select id="fxSid">'+rows.map(s=>fxOption(s.id,fx.sid)+esc(s.id+" · "+s.product+" · "+(s.friction[0]?.type||"No detected friction"))+'</option>').join("")+'</select></div></div>'
}
function fxAction(key,label="Queue intervention"){return '<button class="btn small" data-fx="queue" data-fx-write data-key="'+esc(key)+'"'+fxWrite()+'>'+esc(label)+'</button>'}
function fxDecisionHero(d){
 const a=d.arm;
 return '<section class="card fx-hero"><div class="fx-hero-copy"><span class="eyebrow">RECOVERY DECISION · '+esc(d.sid)+'</span><h2>'+esc(a.label)+'</h2><p>'+esc(d.group)+' · '+esc(d.product)+' · '+money(d.value)+' cart value</p><div class="chips">'+badge(a.channel==="none"?"No action recommended":"Synthetic uplift estimate",a.channel==="none"?"neutral":"green")+badge(a.n+" randomized treatment observations")+badge("Control n="+a.control_n)+'</div><div class="toolbar" style="margin-top:18px">'+(d.eligible&&a.channel!=="none"?fxAction(a.key):"")+ '<button class="btn secondary" data-session="'+esc(d.sid)+'">Inspect journey evidence</button></div></div><div class="fx-hero-signal"><small>Estimated uplift</small><strong>'+fxPP(a.uplift)+'</strong><span>95% approximate CI '+fxPP(a.low)+' / '+fxPP(a.high)+'</span><small>Expected incremental profit</small><b>'+fxMoney(a.profit)+'</b></div></section>'
}
function fxUplift(a){const w=Math.min(100,Math.abs(a.uplift)*200);return '<div class="fx-effect"><span>'+fxPP(a.uplift)+'</span><div class="fx-effect-track"><i class="'+(a.uplift<0?"fx-negative":"")+'" style="width:'+w+'%"></i></div></div>'}
function fxAlternatives(d){
 return '<section class="card pad0"><div class="section-spaced">'+cardHead("Intervention alternatives","Ranked by synthetic expected incremental profit; choose an action for approval.")+'</div>'+fxTable(["Intervention","Conversion estimate","Uplift","95% CI","Expected profit","Action"],d.alternatives.map(a=>[esc(a.label),fxPct(a.p),fxUplift(a),fxPP(a.low)+" / "+fxPP(a.high),fxMoney(a.profit),d.eligible&&a.channel!=="none"?fxAction(a.key,"Queue"):"—"]))+'</section>'
}
function recoveryiq(){
 if(!fx.research||!fx.detail)return fxWait("RecoveryIQ");
 const d=fx.detail;
 return fxHead("RecoveryIQ","Treatment-effect estimates for explainable recovery decisions.",linkButton("automation","Automation queue"))+fxNotice()+fxSelect()+fxDecisionHero(d)+fxAlternatives(d)+
 '<section class="card">'+cardHead("Evidence and assumptions","Causal estimates are for synthetic friction strata, not proof of an individual customer’s response.")+
 '<div class="studio-grid"><div><h3>Observed friction</h3>'+d.friction.map(f=>'<div class="issue"><strong>'+esc(f.type)+'</strong><p>'+esc(f.evidence.join(" · "))+'</p></div>').join("")+'</div><div><h3>How treatments are estimated</h3><p>Randomized treatment assignments, within each friction group, estimate the difference in purchase rates from no action. The ranking subtracts communication and expected discount costs.</p><p class="inline-note">Choose no intervention when estimated net value is non-positive. Model estimates and uncertainty are not customer-specific guarantees.</p></div></div></section>'
}
function timingiq(){
 if(!fx.detail)return fxWait("TimingIQ");const d=fx.detail;
 const rows=d.alternatives.filter(a=>a.channel!=="none").sort((a,b)=>a.channel.localeCompare(b.channel)||a.discount-b.discount||a.delay-b.delay);
 return fxHead("TimingIQ","Compare intervention schedules and time-to-purchase survival estimates.")+fxNotice("Kaplan–Meier curves of synthetic randomized cohorts; right-censored at 48 hours.")+fxSelect()+
 '<section class="card">'+cardHead("Remaining unconverted","Intention-to-treat cohorts; lower percentages indicate more observed purchases.")+
 '<div class="fx-legend">'+d.survival.map((x,i)=>'<span><i class="fx-dot series'+i+'"></i>'+esc(x.label)+'</span>').join("")+'</div>'+
 '<div class="fx-survival">'+d.survival[0].points.map((p,i)=>'<div class="fx-surv-col"><div class="fx-surv-bars">'+d.survival.map((x,j)=>'<div title="'+esc(x.label)+': '+fxPct(x.points[i].unconverted)+'; at risk '+x.points[i].at_risk+'" class="series'+j+'" style="height:'+100*x.points[i].unconverted+'%"><span>'+Math.round(x.points[i].unconverted*100)+'%</span></div>').join("")+'</div><small>'+esc(p.minute>=60?p.minute/60+"h":p.minute+"m")+'</small></div>').join("")+'</div><p class="inline-note">At-risk counts and censoring are calculated from synthetic event times. Hover each column to inspect counts.</p></section>'+
 '<section class="card pad0"><div class="section-spaced">'+cardHead("Compare schedule variants","Immediate, 1 hour and 24 hours following the simulated cart event.")+'</div>'+fxTable(["Action","Delay","Conversion","Estimated uplift","Profit","Schedule"],rows.map(a=>[esc(a.label),a.delay+" min",fxPct(a.p),fxUplift(a),fxMoney(a.profit),d.eligible?fxAction(a.key,"Queue"):"—"]))+'</section>'
}
function profitguard(){
 if(!fx.research||!fx.auto)return fxWait("ProfitGuard");const a=fx.research.allocation,p=fx.auto.policy;
 return fxHead("ProfitGuard","Constrained recovery allocation under campaign budget and margin policies.",linkButton("automation","Edit campaign limits"))+fxNotice()+
 '<div class="signal-stat-grid">'+summaryViz("Available budget",money(a.budget),"After existing job reservations","₹","violet")+summaryViz("Reserved cost",money(a.reserved),"Worst-case cost for proposed plan","◈")+summaryViz("Expected net gain",fxMoney(a.expected_profit),"Synthetic incremental margin less cost","↗","mint")+summaryViz("Selected journeys",a.rows.length,"Of "+a.candidate_count+" highest-risk candidates","◎")+'</div>'+
 '<section class="card">'+cardHead("Budget allocation","Multiple-choice knapsack (INR 20 rounded-up budget units); at most one action per candidate.")+
 '<div class="fx-budget"><div class="fx-budget-track"><i style="width:'+Math.min(100,100*a.reserved/Math.max(1,a.budget))+'%"></i></div><div class="toolbar"><span>Reserved '+money(a.reserved)+'</span><span>Unallocated '+money(Math.max(0,a.budget-a.reserved))+'</span></div></div><p class="inline-note">Margin: '+p.margin+'% · Maximum offer: '+p.max_discount+'% · Plan uses up to 40 unqueued eligible sessions, out of '+a.eligible_total+'. Budget is a conservative campaign cap, carried across queued and executed jobs.</p></section>'+
 '<section class="card pad0"><div class="section-spaced">'+cardHead("Suggested allocation","Queue individual proposals; server independently validates budget, consent and eligibility.")+'</div>'+(a.rows.length?fxTable(["Journey","Intervention","Reserve","Expected profit","Action"],a.rows.map(x=>[esc(x.sid)+"<div class='table-sub'>"+esc(x.product)+"</div>",esc(x.arm.label),money(x.arm.max_cost),fxMoney(x.arm.profit),'<button class="btn small" data-fx="queue" data-fx-write data-sid="'+esc(x.sid)+'" data-key="'+esc(x.arm.key)+'"'+fxWrite()+'>Queue</button>'])):empty("No positive-profit intervention is available within the remaining budget."))+'</section>'
}
function frictiondna(){
 if(!fx.research)return fxWait("FrictionDNA");const d=fx.research.dna;
 return fxHead("FrictionDNA","Fuse event and text evidence; examine directly-follows transitions and journey variants.")+fxNotice("Observed workspace events and keyword-matched feedback. Associations are not proven root causes.")+
 '<div class="signal-stat-grid">'+summaryViz("Journeys mined",d.sessions,"Workspace records","◫")+summaryViz("Top paths",d.variants.length,"Most frequent variants","⇄")+summaryViz("Transitions",d.transitions.length,"Top directly-follows edges","↗","mint")+summaryViz("Feedback terms",d.themes.length,"Keyword matches, not learned NLP","▤","violet")+'</div>'+
 '<section class="card">'+cardHead("Evidence fusion by friction group","Click a category to investigate matching sessions.")+'<div class="fx-legend"><span><i class="fx-dot series0"></i>Events only</span><span><i class="fx-dot series1"></i>Text only</span><span><i class="fx-dot series2"></i>Both</span></div>'+
 d.fusion.map(x=>'<button class="theme-row fx-fusion" data-friction="'+esc(x.group)+'"><span>'+esc(x.group)+'</span><strong>'+x.count+'</strong><span class="fx-stacked">'+[x.events,x.text,x.both].map((v,i)=>'<i class="series'+i+'" style="width:'+100*v/Math.max(1,x.count)+'%"></i>').join("")+'</span></button>').join("")+'</section>'+
 '<div class="studio-grid"><section class="card">'+cardHead("Directly-follows graph","Top transition edge frequencies")+fxTable(["From","To","Count"],d.transitions.map(x=>[esc(human(x.from)),esc(human(x.to)),x.count]))+'</section><section class="card">'+cardHead("Journey variants","Most frequent complete event paths")+d.variants.map(x=>'<div class="issue"><strong>'+x.count+' journeys</strong><p>'+esc(x.path.replaceAll("_"," "))+'</p></div>').join("")+'</section></div>'+
 '<section class="card">'+cardHead("Feedback vocabulary","Rule-based text evidence from recorded feedback")+'<div class="chips">'+d.themes.map(x=>badge(x.term+" · "+x.count)).join("")+'</div></section>'
}
function whatifiq(){
 if(!fx.detail)return fxWait("WhatIfIQ");const d=fx.detail,a=d.alternatives.find(x=>x.key===fx.alternative)||d.arm;
 return fxHead("WhatIfIQ","Explore counterfactual treatment scenarios using randomized synthetic strata.")+fxNotice("Counterfactual comparison assumes the synthetic experimental mechanism. No individual outcome is identified.")+fxSelect()+
 '<section class="card"><div class="form-field"><label for="fxAlternative">Compare against no intervention</label><select id="fxAlternative">'+d.alternatives.map(x=>fxOption(x.key,a.key)+esc(x.label)+'</option>').join("")+'</select></div><div class="fx-compare"><div><small>Estimated purchase rate with no action</small><strong>'+fxPct(a.control)+'</strong><div class="fx-budget-track"><i style="width:'+100*a.control+'%"></i></div></div><div><small>Estimated purchase rate with selected action</small><strong>'+fxPct(a.p)+'</strong><div class="fx-budget-track"><i class="series1" style="width:'+100*a.p+'%"></i></div></div></div><div class="signal-stat-grid">'+summaryViz("Incremental uplift",fxPP(a.uplift),"Difference from synthetic control","↗","mint")+summaryViz("95% approximate CI",fxPP(a.low)+" / "+fxPP(a.high),"Unadjusted Wald interval","◈")+summaryViz("Estimated incremental profit",fxMoney(a.profit),"Value × assumed margin × uplift − cost","₹","violet")+summaryViz("Treatment / control",a.n+" / "+a.control_n,"Randomized synthetic observations","▥")+'</div>'+(d.eligible&&a.channel!=="none"?fxAction(a.key):"")+'</section>'
}
function learnloop(){
 if(!fx.auto)return fxWait("LearnLoop");const a=fx.auto;
 return fxHead("LearnLoop","Versioned, controlled batch learning from newly simulated randomized trials.",linkButton("experimentiq","Evaluate model"))+fxNotice("The batch generator uses explicit simulated response distributions. Executed demo messages are not real causal training outcomes.")+
 '<div class="signal-stat-grid">'+summaryViz("Training observations",a.training_n.toLocaleString(),"Randomized synthetic treatment assignments","◉","mint")+summaryViz("Additional batches",a.batches.length,"Up to five independently seeded batches","↻")+summaryViz("Model version",1+a.batches.length,"Baseline plus accepted batches","▥","violet")+summaryViz("Experiments saved",a.experiments.length,"Latest 10 historical trials","◇")+'</div>'+
 '<div class="studio-grid"><section class="card">'+cardHead("Train a new batch","Recalculate treatment estimates from balanced randomized synthetic observations.")+'<form id="fxTrain"><div class="form-field"><label for="fxSeed">Unique training seed</label><input id="fxSeed" class="input" type="number" min="1" max="999999" value="'+(8100+a.batches.length)+'" required></div><div class="form-field"><label for="fxCount">Observations per treatment / friction cell</label><input id="fxCount" class="input" type="number" min="10" max="100" value="40" required></div><button class="btn" data-fx-write type="submit"'+fxWrite()+'>Train synthetic batch</button></form></section><section class="card">'+cardHead("Model lineage","Persistent batches; baseline remains reproducible.")+fxTable(["Version","Seed","Observations"],[["1","4205","10,240"],...a.batches.map((x,i)=>[String(i+2),String(x.seed),String(x.count*128)])])+'<p class="inline-note">Validate new estimates on independently seeded ExperimentIQ trials, not on training observations.</p></section></div>'
}
function experimentiq(){
 if(!fx.auto)return fxWait("ExperimentIQ");const last=fx.auto.experiments[0];
 return fxHead("ExperimentIQ","Randomized three-arm policy simulation and statistical comparison.")+fxNotice("Synthetic simulation only. P-values and intervals reflect simulator assumptions, not commercial evidence.")+
 '<section class="card"><div class="section-title"><div><h2>Run a controlled trial</h2><p class="muted">Control vs fixed email vs adaptive RecoveryIQ. Independent evaluation seed.</p></div></div><form id="fxExperiment" class="fx-form-row"><div class="form-field"><label for="fxExpSeed">Evaluation seed</label><input id="fxExpSeed" class="input" type="number" min="1" max="999999" value="2027" required></div><div class="form-field"><label for="fxExpN">Sample size (90–3000)</label><input id="fxExpN" class="input" type="number" min="90" max="3000" value="900" required></div><button class="btn" data-fx-write type="submit"'+fxWrite()+'>Run randomized simulation</button></form></section>'+
 (last?'<section class="card">'+cardHead("Trial #"+last.id,"Seed "+last.seed+" · "+last.sample+" synthetic randomized assignments")+last.arms.map(x=>'<div class="fx-result-row"><strong>'+esc(x.label)+'</strong><div class="fx-effect-track"><i style="width:'+100*x.rate+'%"></i></div><b>'+fxPct(x.rate)+'</b></div>').join("")+fxTable(["Policy","Sample","Purchases","Uplift vs control","95% CI","p-value","Profit / case"],last.arms.map(x=>[esc(x.label),x.n,x.purchases,fxPP(x.diff),fxPP(x.ci[0])+" / "+fxPP(x.ci[1]),x.p_value===null?"—":x.p_value,fxMoney(x.profit_per_case)]))+'<p class="inline-note">'+esc(last.test)+'. Per-case comparison; not a shared-campaign budget experiment.</p></section>':empty("Run the first synthetic evaluation to compare intervention policies."))+
 '<section class="card">'+cardHead("Experiment history","Results are persistent and reproducible.")+fxTable(["Trial","Seed","Sample","Adaptive conversion","Date"],fx.auto.experiments.map(x=>[x.id,x.seed,x.sample,fxPct(x.arms.find(a=>a.label==="Adaptive IQ")?.rate),esc(time(x.ts))]))+'</section>'
}
function trustguard(){
 if(!fx.auto||!fx.research)return fxWait("TrustGuard");const p=fx.auto.policy;
 return fxHead("TrustGuard","Review policy constraints, group coverage diagnostics and auditable operator actions.",linkButton("automation","Configure policy"))+fxNotice("No demographic attributes are collected. Coverage by friction stratum is an operational diagnostic, not proof of fairness.")+
 '<div class="signal-stat-grid">'+summaryViz("Demo consent",p.consent_demo?"Enabled":"Disabled","Simulated consent gate only","◇")+summaryViz("Contact cap",p.max_contacts,"Per demo journey","✓","mint")+summaryViz("Discount cap",p.max_discount+"%","Also constrained by assumed margin","₹","violet")+summaryViz("Approval",p.auto_approve?"Rule-approved":"Manual","External sending never happens in customer demo","↪")+'</div>'+
 '<section class="card">'+cardHead("Treatment coverage by friction stratum","Share of eligible sessions with a positive-valued synthetic recommendation.")+fxTable(["Friction stratum","Eligible","Recommended","Coverage"],fx.research.coverage.map(x=>[esc(x.group),x.eligible,x.recommended,x.rate+"%"]))+'</section>'+
 '<section class="card">'+cardHead("Audit trail","Recent policy changes, workflow decisions, model updates and simulations.")+fxTable(["Timestamp","Job","Event","Detail"],fx.auto.audit.map(x=>[esc(time(x.ts)),x.job??"—",esc(x.kind),esc(x.detail)]))+'</section>'
}
function fxPolicy(p){
 const field=(id,label,min,max,value)=>'<div class="form-field"><label for="'+id+'">'+label+'</label><input id="'+id+'" class="input" type="number" min="'+min+'" max="'+max+'" value="'+value+'" required></div>';
 return '<form id="fxPolicy" class="fx-policy"><div class="fx-policy-grid">'+field("fxBudget","Lifetime campaign budget (₹)",0,20000,p.budget)+field("fxMargin","Assumed product margin (%)",5,80,p.margin)+field("fxDiscount","Maximum discount (%)",0,25,p.max_discount)+field("fxContact","Max touches per journey",1,2,p.max_contacts)+field("fxFollow","Follow-up delay (min)",1,2880,p.followup_minutes)+'</div><div class="fx-policy-checks">'+[["enabled","Trigger recovery on abandon event"],["auto_approve","Auto-approve simulated events/follow-ups"],["consent_demo","Synthetic consent enabled"],["allow_email","Email reminders"],["allow_whatsapp","WhatsApp notifications"],["allow_support","Support ticket creation"],["allow_discount","Discount recommendations"]].map(([k,l])=>'<label class="check-label"><input type="checkbox" id="fx_'+k+'" '+(p[k]?"checked":"")+'>'+l+'</label>').join("")+'</div><button class="btn" data-fx-write type="submit"'+fxWrite()+'>Save recovery policy</button></form>'
}
function automationPage(){
 if(!fx.auto)return fxWait("Automation center");const a=fx.auto,p=a.policy;
 const jobButtons=j=>(j.status==="pending"?'<button class="btn small" data-fx="move" data-fx-write data-id="'+j.id+'" data-state="approve"'+fxWrite()+'>Approve</button>':"")+(j.status==="scheduled"?'<button class="btn secondary small" data-fx="move" data-fx-write data-id="'+j.id+'" data-state="advance"'+fxWrite()+'>Run now (demo)</button>':"")+(["pending","scheduled"].includes(j.status)?'<button class="btn secondary small" data-fx="move" data-fx-write data-id="'+j.id+'" data-state="cancel"'+fxWrite()+'>Cancel</button>':"");
 return fxHead("Automation center","Event-triggered recovery, approval, scheduling and local business records.",'<button class="btn" data-fx="process" data-fx-write'+fxWrite()+'>Process due jobs</button>')+fxNotice("All customer-facing actions are simulated. The scheduler polls every five seconds while app.py is running; no actual email, WhatsApp or payment is sent.")+
 '<div class="signal-stat-grid">'+summaryViz("Awaiting approval",a.counts.pending||0,"Review before execution","↪")+summaryViz("Scheduled",a.counts.scheduled||0,"Future simulated actions","◷")+summaryViz("Executed",a.counts.executed||0,"Simulation events, not real delivery","✓","mint")+summaryViz("Budget reserved",money(a.reserved),"Worst-case spend against "+money(p.budget),"₹","violet")+'</div>'+
 '<section class="card">'+cardHead("Campaign controls","Budget, consent, channel permissions and follow-ups are enforced on the server.")+fxPolicy(p)+'</section>'+
 '<section class="card pad0"><div class="section-spaced">'+cardHead("Recovery job queue","Approve, cancel or advance a scheduled job in the demo.",linkButton("recoveryiq","Choose intervention"))+'</div>'+(a.jobs.length?fxTable(["Job / journey","Channel","Due","Status","Reserve","Actions"],a.jobs.map(j=>["#"+j.id+" · "+esc(j.sid)+"<div class='table-sub'>"+esc(j.product)+" · step "+j.step+"</div>",esc(human(j.channel))+(j.discount?" "+j.discount+"%":""),esc(time(j.due)),badge(human(j.status),j.status==="executed"?"green":j.status==="blocked"?"red":j.status==="pending"?"amber":"neutral")+"<div class='table-sub'>"+esc(j.detail)+"</div>",money(j.reserved),'<div class="case-actions">'+jobButtons(j)+'</div>'])):empty("No jobs yet. Choose an intervention in RecoveryIQ or enable event triggers and run a demo scenario."))+'</section>'+
 '<div class="studio-grid"><section class="card">'+cardHead("Support tickets","Local support records from simulated execution")+(a.tickets.length?fxTable(["Ticket","Subject / team","Status"],a.tickets.map(t=>["#"+t.id+" · "+esc(t.sid),esc(t.subject)+"<div class='table-sub'>"+esc(t.team)+"</div>",badge(t.status)+(t.status==="open"?'<button class="btn secondary small" data-fx="resolve" data-fx-write data-id="'+t.id+'"'+fxWrite()+'>Resolve</button>':"")])):empty("No support tickets yet."))+'</section><section class="card">'+cardHead("CRM activity","Local interaction ledger, not a connected CRM")+(a.crm.length?fxTable(["Journey","Stage","Touches","Channel"],a.crm.map(x=>[esc(x.sid),esc(x.stage),x.touches,esc(human(x.last_channel))])):empty("No CRM records yet."))+'</section></div>'+
 '<section class="card">'+cardHead("Demo discount offers","Generated local coupon records; not redeemable in a real shop.")+(a.coupons.length?fxTable(["Demo code","Journey","Discount","Expires"],a.coupons.map(x=>[esc(x.code),esc(x.sid),x.discount+"%",esc(time(x.expires))])):empty("No demo offers generated."))+'</section>'
}
function connectorsPage(){
 if(!fx.connectors||!fx.auto)return fxWait("Integrations");
 const x=fx.connectors.connectors;
 const active=x.filter(c=>c.test_enabled);
 return fxHead("Integrations","Configured transport adapters, n8n / Automation Anywhere integration contract, and event export.")+fxNotice("Guest mode never sends externally. Only an authenticated local administrator can perform an explicitly confirmed connectivity test against server-configured endpoints.")+
 '<div class="grid fx-connector-grid">'+x.map(c=>'<section class="card"><div class="radar-card-top"><span class="signal-icon">'+({email:"✉",whatsapp:"◉",support:"▤",crm:"▦",n8n:"⇄",automation_anywhere:"⚡"}[c.channel]||"◇")+'</span>'+badge(c.configured?"Configured":"Not configured",c.configured?"green":"neutral")+'</div><h2>'+esc(human(c.channel))+'</h2><p>'+esc(c.transport)+'</p><button class="btn secondary small" data-fx="test" data-fx-write data-channel="'+esc(c.channel)+'" '+(c.test_enabled&&canWrite()?"":"disabled")+'>Send explicit test</button></section>').join("")+'</div>'+
 '<section class="card">'+cardHead("Connector event stream","Download or inspect simulated events for local workflow mapping.",'<a class="btn secondary" href="/api/automation/events" target="_blank" rel="noopener">View JSON</a>')+
 (fx.auto.events.length?fxTable(["Job","Event","Payload"],fx.auto.events.map(e=>[e.job,esc(e.kind),'<code class="fx-json">'+esc(e.payload)+'</code>'])):empty("Execute a recovery job to generate an event."))+'<p class="inline-note">Set environment variables and use local administrator mode. SMTP test transport and HTTPS webhooks are implemented; WhatsApp, CRM, ticketing and RPA require your own provider workflow mapping. No customer recovery job is sent outside the app.</p></section>'+(active.length&&fx.auto.events.length?'<section class="card">'+cardHead("Replay one simulated payload to a test destination","Explicitly send the selected local demo payload as test=true, never customer information.")+'<form id="fxReplay" class="fx-form-row"><div class="form-field"><label for="fxReplayEvent">Local event</label><select id="fxReplayEvent">'+fx.auto.events.map(e=>'<option value="'+e.id+'">Job #'+e.job+' · '+esc(e.kind)+'</option>').join("")+'</select></div><div class="form-field"><label for="fxReplayChannel">Configured test destination</label><select id="fxReplayChannel">'+active.map(c=>'<option value="'+esc(c.channel)+'">'+esc(human(c.channel))+'</option>').join("")+'</select></div><button class="btn" data-fx-write type="submit"'+fxWrite()+'>Replay explicit test</button></form></section>':"")
}
async function fxActionHandler(b){
 const action=b.dataset.fx;
 if(action==="refresh"){await fxLoad();return}
 if(action==="queue"){
  const r=await api("automation/queue",{session:b.dataset.sid||fx.sid,key:b.dataset.key});toast(r.queued?"Recovery job queued for review":r.reason)
 }else if(action==="move"){
  if(b.dataset.state==="advance"&&!confirm("Advance this scheduled demo job to now? No external message will be sent."))return;
  await api("automation/move",{id:Number(b.dataset.id),action:b.dataset.state});toast("Job updated")
 }else if(action==="process"){const r=await api("automation/process",{});toast(r.executed+" executed · "+r.cancelled+" cancelled · "+r.blocked+" blocked")}
 else if(action==="resolve"){await api("automation/ticket",{id:Number(b.dataset.id)});toast("Local ticket resolved")}
 else if(action==="test"){
  if(!confirm("Send a real test request to the server-configured test destination? No customer data will be included."))return;
  const r=await api("connectors/test",{channel:b.dataset.channel,confirm:"SEND TEST"});toast(r.note)
 }
 await fxLoad()
}
document.addEventListener("click",e=>{
 const b=e.target.closest("button");if(!b)return;
 if(b.dataset.fxSession){fx.sid=b.dataset.fxSession;fx.detail=null;fx.alternative="";modalClose();if(state.page==="recoveryiq")act(()=>fxLoad());else location.hash="recoveryiq";return}
 if(b.dataset.fx){b.disabled=true;act(async()=>{try{await fxActionHandler(b)}finally{b.disabled=false}})}
});
document.addEventListener("change",e=>{
 if(e.target.id==="fxSid"){fx.sid=e.target.value;fx.alternative="";act(()=>fxLoad())}
 if(e.target.id==="fxAlternative"){fx.alternative=e.target.value;render()}
});
document.addEventListener("submit",e=>{
 const f=e.target;if(!["fxPolicy","fxTrain","fxExperiment","fxReplay"].includes(f.id))return;e.preventDefault();if(!canWrite())return;
 const b=f.querySelector("button");b.disabled=true;act(async()=>{
  try{
   if(f.id==="fxPolicy"){
    const p={budget:Number($("fxBudget").value),margin:Number($("fxMargin").value),max_discount:Number($("fxDiscount").value),max_contacts:Number($("fxContact").value),followup_minutes:Number($("fxFollow").value)};
    for(const k of ["enabled","auto_approve","consent_demo","allow_email","allow_whatsapp","allow_support","allow_discount"])p[k]=$("fx_"+k).checked;
    await api("automation/policy",p);toast("Recovery policy saved")
   }else if(f.id==="fxTrain"){await api("research/train",{seed:Number($("fxSeed").value),count:Number($("fxCount").value)});toast("Synthetic randomized batch accepted")}
   else if(f.id==="fxReplay"){if(!confirm("Send this simulated payload to the configured external TEST destination?"))return;const r=await api("connectors/replay",{event_id:Number($("fxReplayEvent").value),channel:$("fxReplayChannel").value,confirm:"SEND TEST"});toast(r.note)}
   else{await api("research/experiment",{seed:Number($("fxExpSeed").value),n:Number($("fxExpN").value)});toast("Independent simulation saved")}
   await fxLoad()
  }finally{b.disabled=false}
 })
});
