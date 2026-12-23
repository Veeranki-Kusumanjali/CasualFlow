/* Run with node tests/frontend_smoke.js http://127.0.0.1:8765 against a local instance. */
const fs=require("fs"),path=require("path"),vm=require("vm"),assert=require("assert");
const base=process.argv[2]||"http://127.0.0.1:8001";
const root=path.join(__dirname,"..","static");
(async()=>{
 const get=async p=>{const r=await fetch(base+"/api/"+p);assert(r.ok,p);return r.json()};
 const data=await get("bootstrap");data.workspace=await get("workspace");data.auth=await get("auth/status");
 const post=async(p,body)=>{const r=await fetch(base+"/api/"+p,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});assert(r.ok,p);return r.json()};
 const scenario=await post("scenarios",{scenario:"payment"});const detail=await get("sessions/"+scenario.id);
 const rec=await post("trigger",{session:detail.id,type:detail.friction[0].type});
 data.actions=await get("actions");data.live=detail;data.impact=await post("impact",{coverage:50,success:20,cost:50});
 await post("automation/policy",{enabled:true,auto_approve:true,max_contacts:2,followup_minutes:1});
 const scenario2=await post("scenarios",{scenario:"shipping"});
 const job=(await get("automation")).jobs.find(j=>j.sid===scenario2.id);
 assert(job,"Event trigger did not create job");await post("automation/move",{id:job.id,action:"advance"});
 const jobCheck=await get("automation");assert(jobCheck.counts.executed>=1);assert(jobCheck.events.length>=1);assert(jobCheck.crm.length>=1);
 await post("research/train",{seed:551,count:10});
 await post("research/experiment",{seed:552,n:120});
 let fxData={auto:await get("automation"),research:await get("research"),connectors:await get("connectors"),detail:await get("research/session/"+scenario2.id),sid:scenario2.id};
 const el={innerHTML:"",textContent:"",classList:{add(){},remove(){},toggle(){}}};
 const ctx=vm.createContext({document:{addEventListener:()=>{},getElementById:()=>el,querySelectorAll:()=>[],querySelector:()=>el,body:{classList:el.classList}},console,fetch,Date,location:{hash:""},setTimeout,clearTimeout,setInterval,clearInterval});
 for(const f of ["core.js","visuals.js","views.js","research.js"])vm.runInContext(fs.readFileSync(path.join(root,f),"utf8"),ctx,{filename:f});
 ctx.data=data;ctx.fxData=fxData;vm.runInContext("Object.assign(state,data);Object.assign(fx,fxData)",ctx);
 const pages={overview:"overview",journeys:"journeys",friction:"friction",products:"products",opportunity:"opportunity",recovery:"recovery",impact:"impact",assistant:"assistant",feedback:"feedback",model:"model",reports:"reports",data:"dataWorkspace",store:"store",lab:"lab",guide:"guide",settings:"settings",recoveryiq:"recoveryiq",timingiq:"timingiq",profitguard:"profitguard",frictiondna:"frictiondna",whatifiq:"whatifiq",learnloop:"learnloop",experimentiq:"experimentiq",trustguard:"trustguard",automation:"automationPage",connectors:"connectorsPage"};
 let count=0;
 for(const [name,fn] of Object.entries(pages)){
  const html=vm.runInContext("state.page="+JSON.stringify(name)+";"+fn+"()",ctx);
  assert(html.includes("<h1>"),name+" missing heading");assert(html.length>500,name+" empty");assert(!html.includes("undefined"),name+" undefined");assert(!html.includes("NaN"),name+" NaN");
  if(process.env.JIQ_SMOKE_HTML){fs.mkdirSync(process.env.JIQ_SMOKE_HTML,{recursive:true});fs.writeFileSync(path.join(process.env.JIQ_SMOKE_HTML,name+".html"),html)}
  console.log("PASS",name,html.length+" chars");count++;
 }
 ctx.sid=detail.id;ctx.friction=detail.friction[0].type;
 assert(vm.runInContext('state.cohort={friction:"Payment failure",stage:"Checkout"};journeyRows().every(s=>milestone(s)==="Checkout"&&s.friction.some(f=>f.type==="Payment failure"))',ctx));
 assert(vm.runInContext('state.cohort=null;state.riskBand="Critical";journeyRows().every(s=>s.risk>=80)',ctx));
 assert(vm.runInContext('state.riskBand="";state.q="P104 nonmatch";journeyRows().length===0',ctx));
 console.log("PASS combined cohort filters and empty search");
 assert(vm.runInContext('authForm(true).includes("Create administrator")&&authForm(false).includes("Sign in")',ctx));
 console.log("PASS sign-in and setup render");
 const login=vm.runInContext('publicAuthForm(false)',ctx), signup=vm.runInContext('publicAuthForm(true)',ctx);
 assert(login.includes("Welcome back")&&login.includes("authEmail")&&login.includes("Explore as guest")&&login.includes('data-register="false"'));
 assert(signup.includes("Create your account")&&signup.includes("authName")&&signup.includes("authEmail")&&signup.includes("authOrganization")&&signup.includes("authConfirmPassword")&&signup.includes('data-register="true"')&&signup.includes('minlength="15"'));
 assert(!login.includes("authConfirmPassword")&&login.includes('autocomplete="current-password"'));
 assert(!login.includes("undefined")&&!signup.includes("undefined"));
 assert(vm.runInContext('state.auth={enabled:true,public:true};state.workspace={role:"guest",mode:"isolated demo"};settings().includes("Sign in or create account")',ctx));
 assert(vm.runInContext('state.workspace={role:"member",mode:"accounts",user:{username:"testmember",role:"member"}};canWrite()&&settings().includes("Sign out")&&!settings().includes("Account administration")',ctx));
 console.log("PASS public login, registration, guest and signed-in settings render");
 const after=await post("actions",{id:rec.id,status:"approved"});assert(after.ok);
 await post("actions",{id:rec.id,status:"sent"});await post("actions",{id:rec.id,status:"recovered"});
 assert((await get("sessions/"+detail.id)).purchased);
 console.log("PASS live recovery workflow");
 assert(vm.runInContext('fx.research.training_n===11520&&fx.auto.experiments[0].sample===120&&fx.auto.jobs.some(j=>j.status==="executed")',ctx));
 console.log("PASS event trigger, scheduling, CRM, learning and experiment with live HTTP data");
 console.log(count+" page renders verified against live backend");
})().catch(e=>{console.error(e);process.exit(1)});
