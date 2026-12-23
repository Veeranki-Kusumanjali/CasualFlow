/* Node 18+: executes the public auth submit and switching handlers without a browser.
 * Run against a disposable public-account server; creates one synthetic account. */
const vm=require("vm"),fs=require("fs"),path=require("path"),assert=require("assert");
const base=process.argv[2]||"http://localhost:8001";
const root=path.join(__dirname,"..","static");
const elements={};const listeners={};const requests=[];
const button={disabled:false,textContent:""};
const noop=()=>{};
function elem(id){return elements[id]??=( {id,innerHTML:"",textContent:"",value:"",hidden:false,
  style:{},classList:{toggle:noop,add:noop,remove:noop},setAttribute:noop,removeAttribute:noop,
  focus:noop,querySelector:()=>button,querySelectorAll:()=>[button],dataset:{},closest:()=>null} )}
let cookies=new Map();
async function fetchWithCookie(url,init={}){
 const headers={...init.headers}; if(cookies.size)headers.Cookie=[...cookies].map(([k,v])=>k+"="+v).join("; ");
 const response=await fetch(base+url,{...init,headers});
 const set=response.headers.getSetCookie?response.headers.getSetCookie():(response.headers.get("set-cookie")||"").split(/,\s*(?=jiq_)/);
 for(const val of set){const [keyValue]=val.split(";");const [k,v]=keyValue.split("=");if(v)cookies.set(k,v);else cookies.delete(k)}
 if(init.body)requests.push([url,JSON.parse(init.body)]);
 return response;
}
const context=vm.createContext({console,openSearch:noop,fetch:fetchWithCookie,document:{getElementById:elem,querySelector:()=>elem("selector"),querySelectorAll:()=>[],body:elem("body"),addEventListener:(k,fn)=>{(listeners[k]??=[]).push(fn)}},window:{addEventListener:noop},location:{hash:"",pathname:"/"},history:{replaceState:noop},setInterval:noop,setTimeout,clearTimeout,Date});
for(const filename of ["core.js","app.js"]){
 let source=fs.readFileSync(path.join(root,filename),"utf8");
 // The real submit handler is executed; page load/routing are exercised separately by frontend_smoke and optional Playwright.
 if(filename==="app.js")source=source.replace("loadPreferences();route();boot();","");
 vm.runInContext(source,context,{filename});
}
// Replace reload boundary after evaluating the script; all request and form handling stays real.
vm.runInContext("enterWorkspace=()=>{globalThis.transitions=(globalThis.transitions||0)+1};state.auth={public:true,enabled:true}",context);
const form=elem("authForm");form.dataset={public:"true",register:"true"};form.querySelector=()=>button;
const submit=()=>listeners.submit[0]({target:form,preventDefault:noop});
const wait=async(predicate)=>{for(let i=0;i<120;i++){if(predicate())return;await new Promise(r=>setTimeout(r,25))}throw new Error("Timed out")};
(async()=>{
 const signup=vm.runInContext("publicAuthForm(true)",context), login=vm.runInContext("publicAuthForm(false)",context);
 assert(signup.includes('type="email"')&&signup.includes('autocomplete="name"')&&signup.includes('autocomplete="organization"')&&signup.includes("authConfirmPassword"));
 assert(login.includes("authEmail")&&!login.includes("authName")&&!login.includes("authConfirmPassword"));
 elem("authName").value="Frontend Tester";elem("authEmail").value="frontend-"+Date.now()+"@example.test";elem("authOrganization").value="Demo";
 elem("authPassword").value="frontend-demo-passphrase";elem("authConfirmPassword").value="not-a-match";
 submit();assert.equal(elem("authError").textContent,"Passwords must match.");assert.equal(requests.length,0);
 elem("authConfirmPassword").value=elem("authPassword").value;
 submit();assert(button.disabled);
 await wait(()=>context.transitions===1);
 assert.equal(requests[0][0],"/api/auth/register");assert.equal(requests[0][1].email,elem("authEmail").value);assert.equal(requests[0][1].name,"Frontend Tester");
 const status=await fetchWithCookie("/api/auth/status").then(r=>r.json());assert.equal(status.user.full_name,"Frontend Tester");
 await fetchWithCookie("/api/auth/logout",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});
 form.dataset.register="false";button.disabled=false;elem("authPassword").value="incorrect";
 submit();await wait(()=>!button.disabled);assert.equal(elem("authError").textContent,"Invalid email or password");
 elem("authPassword").value="frontend-demo-passphrase";submit();await wait(()=>context.transitions===2);
 assert.equal((await fetchWithCookie("/api/auth/status").then(r=>r.json())).user.email,elem("authEmail").value);
 console.log("PASS auth form markup, password mismatch, real registration request, error recovery, email sign-in and current profile");
})().catch(e=>{console.error(e);process.exitCode=1});
