"use strict";
const $=id=>document.getElementById(id);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const money=n=>"₹"+Number(n||0).toLocaleString("en-IN");
const human=s=>String(s).replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const time=t=>new Date(t*1000).toLocaleString(undefined,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
const state={page:"overview",days:0,overview:null,sessions:[],actions:[],products:[],scenarios:[],q:"",filter:"",offset:0,live:null,chat:[],selected:null,opportunities:[],productIntel:[],workspace:null,impact:null,impactInputs:{coverage:50,success:20,cost:50},importText:"",importPreview:null,caseId:null,topology:null,auth:null,cohort:null,sort:"risk",source:"",riskBand:"",feedbackQuery:"",preferences:{theme:"dark",density:"comfortable",motion:"system",refresh:true}};
const navs=[["WORKSPACE",[["overview","◫","Overview"],["journeys","⇄","Journey explorer"],["friction","⚠","Friction radar"],["products","▦","Product intelligence"]]],["RECOVERY",[["opportunity","◎","Opportunity radar"],["recovery","↪","Case desk"],["impact","◇","Impact simulator"],["assistant","✦","AI assistant"]]],["DATA & INSIGHTS",[["feedback","▤","Feedback insights"],["model","◉","Model transparency"],["reports","▥","Reports"],["data","⇧","Data workspace"]]],["TRY IT",[["store","▣","Customer storefront"],["lab","⚡","Demo lab"],["guide","?","Quick start"],["settings","⚙","Settings"]]]];
navs.splice(2,0,["RESEARCH STUDIO",[["recoveryiq","⌁","RecoveryIQ"],["timingiq","◷","TimingIQ"],["profitguard","₹","ProfitGuard"],["frictiondna","◈","FrictionDNA"],["whatifiq","⇄","WhatIfIQ"],["learnloop","↻","LearnLoop"],["experimentiq","▥","ExperimentIQ"],["trustguard","◇","TrustGuard"]]],["AUTOMATION",[["automation","⚡","Automation center"],["connectors","⇄","Integrations"]]]);
const names=Object.fromEntries(navs.flatMap(g=>g[1]).map(x=>[x[0],x[2]]));
const content=$("content");
let toastTimer;
function toast(msg){$("toast").className="toast";$("toast").textContent=msg;clearTimeout(toastTimer);toastTimer=setTimeout(()=>{$("toast").className="";$("toast").textContent=""},4500)}
async function api(path,body){
 const r=await fetch("/api/"+path,{cache:"no-store",...(body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})});
 let d;try{d=await r.json()}catch{throw new Error("API did not return JSON. Run python app.py and open http://localhost:8001 — not Live Server.")}
 if(!r.ok){const e=new Error(d.error||"Request failed");e.status=r.status;throw e}return d
}
async function act(fn){try{await fn()}catch(e){if(e.status===401){await boot();return}toast(e.message)}}
function connection(ok){$("connection").textContent=ok?"Signal connected":"Backend unavailable";document.querySelector(".dot").classList.toggle("off",!ok)}
let requestVersion=0;
async function reload(renderNow=true){
 const version=++requestVersion;
 try{
  if(!state.workspace){state.workspace=await api("workspace");$("workspaceMode").textContent=state.workspace.mode==="isolated demo"?"Isolated guest sandbox":state.workspace.mode==="accounts"?human(state.workspace.role)+" workspace":"Local demo";$("profile").textContent=(state.workspace.user?.full_name||state.workspace.user?.username||"G")[0].toUpperCase();$("profile").title=state.workspace.user?.full_name||state.workspace.user?.username||"Guest workspace";$("accountEntry").hidden=!state.auth?.public;$("accountEntry").textContent=state.workspace.user?"Sign out":"Sign in"}
  const bundle=await api("bootstrap?days="+state.days);
  if(version!==requestVersion)return false;
  Object.assign(state,bundle);if(typeof fxPage==="function"&&fxPage(state.page))await fxLoad(false);connection(true);$("lastSync").textContent="Synced "+new Date().toLocaleTimeString(undefined,{hour:"2-digit",minute:"2-digit",second:"2-digit"});
  if(renderNow)render();return true
 }catch(e){
  if(version!==requestVersion)return false;
  if(e.status===401){await boot();return false}
  connection(false);content.innerHTML='<section class="card empty error-state"><strong>Unable to connect to the Casual Flow backend</strong><p>'+esc(e.message)+'</p><p>Start Python with <b>python app.py</b> and open the URL printed in the terminal, not Live Server.</p><button class="btn" data-action="reload">Retry connection ↻</button></section>';return false
 }
}
function canWrite(){return state.workspace?.role!=="analyst"}
function roleLock(){if(canWrite())return;document.querySelectorAll("[data-run-guide],[data-scenario],[data-product],[data-event],[data-queue],[data-move],[data-action=reset],[data-action=note],[data-action=feedback],[data-action=commitImport],[data-fx-write]").forEach(b=>{b.disabled=true;b.title="Administrator permission required"})}
function loadPreferences(){try{const saved=JSON.parse(localStorage.getItem("journeyiq-observatory-prefs")||"null");if(saved)Object.assign(state.preferences,saved)}catch{}applyPreferences()}
function applyPreferences(){document.body.classList.toggle("dark",state.preferences.theme!=="light");document.body.classList.toggle("compact",state.preferences.density==="compact");document.body.classList.toggle("motion-off",state.preferences.motion==="off");try{localStorage.setItem("journeyiq-observatory-prefs",JSON.stringify(state.preferences))}catch{}}
function skeleton(){return '<div class="skeleton-grid"><div class="skeleton hero-skeleton"></div>'+Array(4).fill('<div class="skeleton"></div>').join("")+'<div class="skeleton large-skeleton"></div><div class="skeleton large-skeleton"></div></div>'}
function authForm(setup){
 return '<div class="auth-panel"><div class="auth-art"><span class="brand auth-brand">Casual<span class="accent"> Flow</span> <small>RESEARCH STUDIO</small></span><div class="auth-orbit"><i></i><i></i><i></i><b>◉</b></div><h1>Make every journey visible.</h1><p>Observe friction, investigate the cause and act on transparent recommendations.</p></div><section class="auth-card"><div class="eyebrow">LOCAL ACCOUNT WORKSPACE</div><h2>'+(setup?"Create administrator":"Welcome back")+'</h2><p class="muted">'+(setup?"Register the first administrator on this device. Additional analyst accounts can be added from settings.":"Sign in to your existing account.")+'</p><form id="authForm" data-setup="'+String(setup)+'"><div class="form-field"><label for="authUsername">Username</label><input id="authUsername" class="input" autocomplete="username" minlength="3" maxlength="32" required></div><div class="form-field"><label for="authPassword">Password</label><input id="authPassword" class="input" type="password" autocomplete="'+(setup?"new-password":"current-password")+'" '+(setup?'minlength="12"':"")+' maxlength="128" required></div><button class="btn auth-submit" type="submit">'+(setup?"Create workspace":"Sign in")+' →</button><p id="authError" class="red" role="alert"></p></form><p class="inline-note">Account mode is a local demonstration, distinct from the hosted synthetic guest sandbox.</p></section></div>'
}
function publicAuthForm(register=false){
 const title=register?"Create your account":"Welcome back";
 const formFields=register?`
   <div class="auth-field"><label for="authName">Full name</label><input id="authName" name="name" class="input" autocomplete="name" minlength="2" maxlength="80" required placeholder="Your full name"></div>
   <div class="auth-field"><label for="authEmail">Email address</label><input id="authEmail" name="email" class="input" type="email" autocomplete="email" maxlength="254" required placeholder="name@example.com"></div>
   <div class="auth-field"><label for="authOrganization">Organization <span class="auth-optional">Optional</span></label><input id="authOrganization" name="organization" class="input" autocomplete="organization" maxlength="100" placeholder="Company or university"></div>`:`
   <div class="auth-field"><label for="authEmail">Email address</label><input id="authEmail" name="identifier" class="input" autocomplete="username" inputmode="email" maxlength="254" required placeholder="name@example.com"><small>Existing username accounts can also sign in here.</small></div>`;
 return `<div class="auth-panel public-auth-panel">
   <div class="auth-art public-auth-art">
    <div class="cf-art-brand"><span class="logo cf-mark"><i></i><i></i><i></i></span><span>Casual<span class="cf-teal"> Flow</span></span></div>
    <div class="cf-art-copy"><h1>See the journey.<br>Change the outcome.</h1><p>Detect customer friction, understand why it happens, and choose the next best recovery action.</p></div>
    <div class="cf-flow-preview" aria-label="Customer journey analysis workflow">
      <div class="cf-flow-line"></div>
      <div class="cf-flow-step"><span class="cf-step-icon">◎</span><div><strong>Detect</strong><small>Identify friction and risk</small></div></div>
      <div class="cf-flow-step"><span class="cf-step-icon">◇</span><div><strong>Understand</strong><small>Compare evidence and interventions</small></div></div>
      <div class="cf-flow-step"><span class="cf-step-icon cf-step-last">↗</span><div><strong>Recover</strong><small>Automate and evaluate outcomes</small></div></div>
    </div>
    <div class="cf-art-bottom"><span class="cf-status-dot"></span> Synthetic research &amp; automation sandbox</div>
   </div>
   <section class="auth-card public-auth-card" aria-label="Account access">
    <div class="auth-mobile-brand"><span class="logo cf-mark"><i></i><i></i><i></i></span> Casual<span class="cf-mobile-accent"> Flow</span></div>
    <div class="auth-tabs" role="group" aria-label="Choose account page">
      <button type="button" class="auth-tab ${!register?"active":""}" aria-pressed="${!register}" data-action="loginTab">Sign in</button>
      <button type="button" class="auth-tab ${register?"active":""}" aria-pressed="${register}" data-action="registerTab">Create account</button>
    </div>
    <div class="cf-form-intro"><h2>${title}</h2><p class="muted">${register?"Create your personal workspace to explore customer journey intelligence.":"Sign in to continue to your personal workspace."}</p></div>
    <form id="authForm" data-public="true" data-register="${register}">
      ${formFields}
      <div class="auth-field"><label for="authPassword">Password</label>
       <div class="auth-password-wrap"><input id="authPassword" name="password" class="input" type="password" autocomplete="${register?"new-password":"current-password"}" ${register?'minlength="15" aria-describedby="passwordHint"':""} maxlength="128" placeholder="${register?"At least 15 characters":"Enter your password"}" required><button type="button" class="auth-password-toggle" data-action="togglePassword" aria-controls="authPassword" aria-label="Show password" aria-pressed="false">Show</button></div>
       ${register?'<div class="cf-password-meter"><span id="passwordProgress"></span></div><small id="passwordHint" aria-live="polite">Use a unique passphrase of at least 15 characters.</small>':""}
      </div>
      ${register?'<div class="auth-field"><label for="authConfirmPassword">Confirm password</label><div class="auth-password-wrap"><input id="authConfirmPassword" name="confirmPassword" class="input" type="password" autocomplete="new-password" minlength="15" maxlength="128" placeholder="Re-enter password" required><button type="button" class="auth-password-toggle" data-action="togglePassword" aria-controls="authConfirmPassword" aria-label="Show confirmation password" aria-pressed="false">Show</button></div></div>':""}
      <p id="authError" class="auth-error" role="alert"></p>
      <button class="btn auth-submit" type="submit">${register?"Create account":"Sign in"} <span aria-hidden="true">→</span></button>
    </form>
    <div class="auth-divider"><span>or</span></div>
    <button class="btn secondary auth-guest" type="button" data-action="guestEntry">Explore as guest <span aria-hidden="true">↗</span></button>
    <p class="auth-help">Portfolio demo. Use a unique demo password and a non-sensitive email. Email ownership is not verified. Accounts and progress may reset on free hosting.</p>
   </section>
 </div>`
}
function showAuth(register=false){
 requestVersion++;state.workspace=null;state.overview=null;state.sessions=[];state.chat=[];state.live=null;state.selected=null;state.actions=[];
 if(typeof modalClose==="function")modalClose();
 $("shell").hidden=true;$("authGate").hidden=false;
 $("authGate").innerHTML=state.auth.public?publicAuthForm(register):authForm(state.auth.setup);
 $("authGate").querySelector("h2")?.setAttribute("tabindex","-1");$("authGate").querySelector("h2")?.focus({preventScroll:true});
}
function enterWorkspace(){
 history.replaceState(null,"",location.pathname);location.reload();
}
async function boot(){
 try{
  state.auth=await api("auth/status");
  if(state.auth.enabled&&!state.auth.user&&!(state.auth.public&&state.auth.guest)){showAuth();return}
  $("authGate").hidden=true;$("authGate").innerHTML="";$("shell").hidden=false;state.workspace=null;
  if(!state.overview)content.innerHTML=skeleton();await reload()
 }catch(e){$("authGate").hidden=true;$("shell").hidden=false;content.innerHTML='<section class="card empty"><strong>Connection unavailable</strong><p>'+esc(e.message)+'</p><button class="btn" data-action="boot">Retry connection</button></section>'}
}
function head(title,desc,extra=""){return '<div class="pagehead"><div><span class="eyebrow">'+esc(state.page==="store"?"CUSTOMER EXPERIENCE":state.page==="lab"?"INTERACTIVE LAB":"SIGNAL WORKSPACE")+'</span><h1>'+esc(title)+'</h1><p>'+esc(desc)+'</p></div><div class="toolbar">'+extra+'</div></div>'}
function dateSelect(){return '<select id="days" aria-label="Date range"><option value="0" '+(state.days===0?"selected":"")+'>All time</option><option value="7" '+(state.days===7?"selected":"")+'>Last 7 days</option><option value="30" '+(state.days===30?"selected":"")+'>Last 30 days</option></select>'}
function metric(label,value,foot,icon,cls=""){return '<div class="card metric '+(cls==="accent"?"accentcard":"")+'"><div class="metric-head"><span class="metric-label">'+esc(label)+'</span><span class="metric-icon">'+icon+'</span></div><div class="metric-value '+(cls==="green"?"green":cls==="red"?"red":"")+'">'+esc(value)+'</div><div class="metric-foot">'+esc(foot)+'</div></div>'}
function badge(t,c="neutral"){return '<span class="badge '+c+'">'+esc(t)+'</span>'}
function riskBadge(s){return s.risk===null?badge("Purchased","green"):badge(s.risk+"/100",s.risk>=80?"red":s.risk>=60?"amber":s.risk>=30?"":"green")}
function cardHead(title,sub="",right=""){return '<div class="card-head"><div><h2>'+esc(title)+'</h2>'+(sub?'<p>'+esc(sub)+'</p>':"")+'</div>'+right+'</div>'}
function empty(text){return '<div class="empty"><strong>'+esc(text)+'</strong></div>'}
function linkButton(page,label){return '<a class="btn secondary small" href="#'+page+'">'+esc(label)+' →</a>'}
function exportLink(){return '<a class="btn secondary" href="/api/export?days='+state.days+'">↓ Export CSV</a>'}
