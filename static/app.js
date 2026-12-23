document.addEventListener("click",ev=>{const b=ev.target.closest("button");if(!b)return;act(async()=>{
 if(b.dataset.feedbackTheme){state.feedbackQuery=b.dataset.feedbackTheme;render();return}
 if(b.dataset.reached){return drill({reached:b.dataset.reached})}
 if(b.dataset.heatFriction){return drill({friction:b.dataset.heatFriction,stage:b.dataset.heatStage})}
 if(b.dataset.band){resetFilters();state.riskBand=b.dataset.band;return openJourneys()}
 if(b.dataset.day){return drill({day:b.dataset.day})}
 if(b.dataset.session)return openSession(b.dataset.session);
 if(b.dataset.case)return openCase(Number(b.dataset.case));
 if(b.dataset.goto){modalClose();location.hash=b.dataset.goto;return}
 if(b.dataset.productFilter){resetFilters();state.q=b.dataset.productFilter;return openJourneys()}
 if(b.dataset.runGuide){b.disabled=true;try{const s=await api("scenarios",{scenario:"payment"});await reload();await openSession(s.id);toast("Demo journey created. Review the recommended recovery.")}finally{b.disabled=false}return}
 if(b.dataset.friction){return drill({friction:b.dataset.friction})}
 if(b.dataset.product){state.live=await api("start",{product:b.dataset.product});await reload();$("livePanel")?.scrollIntoView({behavior:"smooth"});toast("Customer session created");return}
 if(b.dataset.event){if(!state.live)throw new Error("Start a session");state.live=await api("events",{session:state.live.id,type:b.dataset.event});await reload();toast("Event recorded");return}
 if(b.dataset.scenario){b.disabled=true;try{const s=await api("scenarios",{scenario:b.dataset.scenario});await reload();await openSession(s.id);toast("Scenario created and analyzed")}finally{b.disabled=false}return}
 if(b.dataset.queue!==undefined){const i=Number(b.dataset.queue),s=state.selected;await api("trigger",{session:s.id,type:s.friction[i].type,message:$("msg"+i).value});b.textContent="Queued for approval";b.disabled=true;toast("Recommendation queued. Open Recovery center.");await reload(false);return}
 if(b.dataset.move){b.disabled=true;try{await api("actions",{id:Number(b.dataset.move),status:b.dataset.status});await reload();toast("Workflow updated")}catch(e){b.disabled=false;throw e}return}
 if(b.dataset.question)return ask(b.dataset.question);
 switch(b.dataset.action){case"boot":await boot();break;case"exportCohort":exportCohort();break;case"clearFeedback":state.feedbackQuery="";render();break;case"clearFilters":resetFilters();render();break;case"clearCohort":state.cohort=null;state.offset=0;render();break;case"signOut":await api("auth/logout",{});enterWorkspace();break;case"loginTab":switchAuth(false);break;case"registerTab":switchAuth(true);break;case"togglePassword":{const field=$(b.getAttribute("aria-controls")||"authPassword");const visible=field.type==="password";field.type=visible?"text":"password";b.textContent=visible?"Hide":"Show";b.setAttribute("aria-label",(visible?"Hide ":"Show ")+(field.id==="authConfirmPassword"?"confirmation password":"password"));b.setAttribute("aria-pressed",String(visible));break}case"guestEntry":{b.disabled=true;try{await api("auth/guest",{});enterWorkspace()}catch(e){$("authError").textContent=e.message;b.disabled=false}break}case"openAuth":showAuth();break;case"loadUsers":await loadUsers();break;case"print":window.print();break;case"case-filter":state.caseMode=b.dataset.value;render();break;case"opportunity-filter":state.oppMode=b.dataset.value;render();break;case"impact":await calculateImpact();break;case"validateImport":await doImport(false);break;case"commitImport":await doImport(true);break;case"note":await addNote();break;case"replay":playReplay();break;case"close":modalClose();break;case"reload":await reload();break;case"prev":state.offset=Math.max(0,state.offset-15);$("journeyTable").innerHTML=journeyTable();break;case"next":state.offset+=15;$("journeyTable").innerHTML=journeyTable();break;case"ask":await ask($("question").value);break;case"feedback":if(!$("liveFeedback").value.trim())throw new Error("Enter feedback");state.live=await api("events",{session:state.live.id,type:"feedback",feedback:$("liveFeedback").value});await reload();toast("Feedback recorded");break;case"reset":if(confirm("Delete only live and scenario sessions and their recovery actions? Synthetic baseline and imported journeys remain.")){await api("reset",{confirm:"RESET LIVE"});state.live=null;await reload();toast("Live demo reset")}break}
})});
let authDraft={};
function switchAuth(register){
 for(const id of ["authName","authEmail","authOrganization"]){if($(id))authDraft[id]=$(id).value}
 showAuth(register);
 for(const [id,value] of Object.entries(authDraft)){if($(id))$(id).value=value}
}
document.addEventListener("input",e=>{
 if(e.target.closest?.("#authForm")){
  if($("authError"))$("authError").textContent="";
  if(e.target.id==="authPassword"&&$("passwordProgress")){
   const len=e.target.value.length, progress=Math.min(100,Math.round(len/15*100));
   $("passwordProgress").style.width=progress+"%";
   $("passwordProgress").classList.toggle("ready",len>=15);
   $("passwordHint").textContent=len>=15?"Minimum length met. Use a password unique to this demo.":"Use at least 15 characters ("+len+"/15).";
  }
 }
 if(e.target.id==="feedbackSearch"){state.feedbackQuery=e.target.value;const cursor=e.target.selectionStart;render();$("feedbackSearch").focus();$("feedbackSearch").setSelectionRange(cursor,cursor);return}if(e.target.id==="commandInput")commandResults(e.target.value);if(e.target.id==="importCSV"){state.importText=e.target.value;state.importPreview=null;const preview=$("importPreview");if(preview)preview.innerHTML="";const commit=$("commitImport");if(commit)commit.disabled=true}if(e.target.id==="search"){state.q=e.target.value;state.offset=0;refreshJourneyTable()}});
document.addEventListener("change",e=>{
 const settings={themeSetting:"theme",densitySetting:"density",motionSetting:"motion",refreshSetting:"refresh"};
 if(settings[e.target.id]){state.preferences[settings[e.target.id]]=e.target.id==="refreshSetting"?e.target.checked:e.target.value;applyPreferences();return}
 if(["sourceFilter","riskFilter","sortFilter"].includes(e.target.id)){state[{sourceFilter:"source",riskFilter:"riskBand",sortFilter:"sort"}[e.target.id]]=e.target.value;state.offset=0;refreshJourneyTable();return}
 if(e.target.id==="importFile"){const f=e.target.files?.[0];if(f){if(f.size>50000){toast("CSV is too large.");return}f.text().then(t=>{state.importText=t;state.importPreview=null;render()}).catch(()=>toast("Could not read CSV"))}}else if(e.target.id==="filter"){state.filter=e.target.value;state.offset=0;refreshJourneyTable()}else if(e.target.id==="days"){state.days=Number(e.target.value);state.offset=0;state.impact=null;reload()}});
document.addEventListener("keydown",e=>{if(!$("shell").hidden&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();openSearch()}if(e.key==="Tab"&&!$("modal").hidden){const focusable=[...$("modal").querySelectorAll("button:not([disabled]), input, textarea, select, a[href]")];if(focusable.length){let first=focusable[0],last=focusable.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}}if(e.key==="Escape")modalClose();if(e.key==="Enter"&&e.target.id==="question")act(()=>ask(e.target.value))});
$("modal").onclick=e=>{if(e.target===$("modal"))modalClose()};
$("refresh").onclick=()=>reload().then(ok=>{if(ok)toast("Snapshot refreshed")});
$("theme").onclick=()=>{state.preferences.theme=state.preferences.theme==="dark"?"light":"dark";applyPreferences();if(state.page==="settings")render()};
$("profile").onclick=()=>{location.hash="settings"};
$("accountEntry").onclick=()=>act(async()=>{if(state.workspace?.user){await api("auth/logout",{});enterWorkspace()}else showAuth()});
$("openStore").onclick=()=>window.open(location.pathname+"#store","_blank","noopener");
function mobileClose(){$("sidebar").classList.remove("open");$("mobileNav").setAttribute("aria-expanded","false");$("mobileBackdrop").hidden=true}
$("mobileNav").onclick=()=>{const opened=$("sidebar").classList.toggle("open");$("mobileNav").setAttribute("aria-expanded",String(opened));$("mobileBackdrop").hidden=!opened};
$("mobileBackdrop").onclick=mobileClose;
$("globalSearch").onclick=openSearch;
document.querySelector(".skip-link").onclick=e=>{e.preventDefault();if($("shell").hidden)$("authGate").querySelector("h2")?.focus();else content.focus()};
function refreshJourneyTable(){
 const rows=journeyRows();if($("journeyTable"))$("journeyTable").innerHTML=journeyTable();
 if($("cohortCount"))$("cohortCount").textContent=rows.length;
 if($("cohortValue"))$("cohortValue").textContent=money(rows.filter(s=>!s.purchased&&s.events.includes("add_to_cart")).reduce((a,b)=>a+b.value,0));
 if($("cohortRisk"))$("cohortRisk").textContent=rows.filter(s=>s.risk!==null&&s.risk>=60).length
}
function exportCohort(){
 const cell=v=>{let x=String(v??"");if(/^[=+@\-\t\r]/.test(x))x="'"+x;return '"'+x.replaceAll('"','""')+'"'};
 const rows=[["Session ID","Product","Stage","Risk score","Value INR","Source","Friction"]].concat(journeyRows().map(s=>[s.id,s.product,s.stage,s.risk,s.value,s.source,s.friction.map(f=>f.type).join("; ")]));
 const blob=new Blob(["\uFEFF"+rows.map(r=>r.map(cell).join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"});
 const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="casualflow-filtered-journeys.csv";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),500);toast("Exported "+(rows.length-1)+" matching journeys")
}
function resetFilters(){state.q="";state.filter="";state.source="";state.riskBand="";state.cohort=null;state.offset=0;state.sort="risk"}
function openJourneys(){if(state.page==="journeys")render();else location.hash="journeys"}
function drill(c){resetFilters();state.cohort=c;openJourneys()}
async function loadUsers(){const users=await api("auth/users");$("accountUsers").innerHTML='<div class="table-wrap"><table><thead><tr><th>Username</th><th>Role</th><th>Created</th></tr></thead><tbody>'+users.map(u=>'<tr><td>'+esc(u.username)+'</td><td>'+badge(human(u.role))+'</td><td>'+esc(time(u.created))+'</td></tr>').join("")+'</tbody></table></div>'}
document.addEventListener("submit",e=>{
 if(e.target.id==="authForm"){
  e.preventDefault();const form=e.target,btn=form.querySelector('button[type="submit"]'),password=$("authPassword").value;
  const register=form.dataset.register==="true";$("authError").textContent="";
  if(register&&password!==$("authConfirmPassword").value){$("authError").textContent="Passwords must match.";$("authConfirmPassword").focus();return}
  const endpoint=register?"auth/register":form.dataset.setup==="true"?"auth/setup":"auth/login";
  if(btn.disabled)return;btn.disabled=true;btn.textContent=register?"Creating account…":"Signing in…";
  const controls=[...$("authGate").querySelectorAll("button")];controls.forEach(b=>b.disabled=true);
  const payload=form.dataset.public==="true"?(register?{email:$("authEmail").value,name:$("authName").value,organization:$("authOrganization").value,password}:{identifier:$("authEmail").value,password}):{username:$("authUsername").value,password};
  form.setAttribute("aria-busy","true");
  api(endpoint,payload).then(()=>{authDraft={};enterWorkspace()}).catch(err=>{form.removeAttribute("aria-busy");$("authError").textContent=err.message;controls.forEach(b=>b.disabled=false);btn.textContent=register?"Create account →":form.dataset.setup==="true"?"Create workspace →":"Sign in →"})
 }
 if(e.target.id==="addAccountForm"){e.preventDefault();const form=e.target,btn=form.querySelector("button");btn.disabled=true;act(async()=>{try{await api("auth/users",{username:$("newUsername").value,password:$("newPassword").value,role:$("newRole").value});form.reset();await loadUsers();toast("Local account created")}finally{btn.disabled=false}})}
});
function route(){const p=location.hash.slice(1);state.page=names[p]?p:"overview";if(state.page==="recovery"&&!state.caseMode)state.caseMode="all";mobileClose();window.scrollTo(0,0);render();if(state.overview&&fxPage(state.page))act(()=>fxLoad())}
window.addEventListener("hashchange",route);
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&state.preferences.refresh&&state.overview&&$("modal").hidden&&!["INPUT","SELECT","TEXTAREA"].includes(document.activeElement.tagName))reload()});
loadPreferences();route();boot();
setInterval(()=>{if(state.preferences.refresh&&state.overview&&["overview","friction","reports","opportunity"].includes(state.page)&&$("modal").hidden&&!["INPUT","SELECT","TEXTAREA","BUTTON"].includes(document.activeElement.tagName)&&!document.hidden)reload()},15000);
