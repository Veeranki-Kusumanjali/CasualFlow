"""Synthetic randomized intervention research. No real-world causal claims.
Stratum-level intention-to-treat estimates; independent policy simulation.
All amounts INR. Existing journey risk scores are NOT treatment effects.
"""
import math, random
from collections import Counter, defaultdict
from functools import lru_cache
from .engine import FRICTION

GROUPS=tuple(FRICTION)+("No detected friction",)
DELAYS=(0,60,1440)
ARMS=(("none",0,0),)+tuple((a,d,k) for a,k in (("email",0),("whatsapp",0),("support",0),("discount",5),("discount",10)) for d in DELAYS)
LABELS={"none":"No intervention","email":"Email reminder","whatsapp":"WhatsApp reminder","support":"Support ticket","discount":"Discount offer"}
COST={"none":0,"email":2,"whatsapp":6,"support":45,"discount":2}
HORIZON=2880
DEFAULTS={"budget":5000,"margin":30,"max_discount":10,"max_contacts":1,"enabled":False,"auto_approve":False,"followup_minutes":1440,"allow_email":True,"allow_whatsapp":True,"allow_support":True,"allow_discount":True,"consent_demo":True}
def group(s):
    f=s.get("friction",[])
    return f[0]["type"] if f and f[0]["type"] in GROUPS else GROUPS[-1]
def arm_key(a):return "%s:%s:%s"%a
def arm_label(a):return LABELS[a[0]]+(" "+str(a[2])+"%" if a[2] else "")+(" · "+str(a[1])+" min" if a[0]!="none" else "")
def bounded(v,lo,hi,name,integer=False):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f"{name} must be between {lo} and {hi}")
    if integer and int(v)!=v:raise ValueError(f"{name} must be an integer")
    return int(v) if integer else float(v)
def policy(raw):
    if not isinstance(raw,dict):raise ValueError("Expected a policy object")
    p={**DEFAULTS,**{k:v for k,v in raw.items() if k in DEFAULTS}}
    for k,lo,hi,i in (("budget",0,20000,True),("margin",5,80,False),("max_discount",0,25,True),("max_contacts",1,2,True),("followup_minutes",1,2880,True)):
        p[k]=bounded(p[k],lo,hi,k,i)
    for k in ("enabled","auto_approve","allow_email","allow_whatsapp","allow_support","allow_discount","consent_demo"):
        if not isinstance(p[k],bool):raise ValueError(k+" must be true or false")
    return p
def allowed(a,p):
    if a[0]=="none":return True
    return p["consent_demo"] and p["allow_"+a[0]] and a[2]<=min(p["max_discount"],p["margin"])
def simulate_one(g,a,rng):
    channel,delay,discount=a
    base=.22 if g==GROUPS[-1] else .09 if g=="Payment failure" else .13
    natural=rng.expovariate(-math.log1p(-base)/HORIZON)
    added={"email":.065,"whatsapp":.085,"support":.07,"discount":.07,"none":0}[channel]
    if channel=="support" and g in ("Payment failure","Checkout complexity","Delivery uncertainty"):added+=.19
    if channel=="discount" and g=="Unexpected shipping charges":added+=.11+discount*.006
    if channel=="discount" and g=="Payment failure":added*=.3
    if channel=="email" and g=="Unclear product information":added+=.075
    if delay==0:added*=.7
    elif delay==1440:added*=.85
    if channel=="discount":added+=discount*.004
    intervention=delay+rng.expovariate(-math.log1p(-added)/max(1,HORIZON-delay)) if added and delay<HORIZON else float("inf")
    t=min(natural,intervention,HORIZON)
    return int(t<HORIZON),round(t,3)

def generate_trials(seed,per_cell=60):
    """Balanced randomized assignments per friction stratum with 48h right censoring.
    Data-generating assumptions are explicit and do not represent actual customers."""
    rng=random.Random(seed); result=[]
    for g in GROUPS:
        assignments=list(ARMS)*per_cell; rng.shuffle(assignments)
        for a in assignments:
            y,t=simulate_one(g,a,rng);result.append((g,a,y,t))
    return result

class Model:
    def __init__(self,rows):
        self.cells=defaultdict(lambda:[0,0]);self.times=defaultdict(list);self.n=len(rows)
        for g,a,y,t in rows:
            cell=self.cells[(g,a)];cell[0]+=1;cell[1]+=y;self.times[(g,a)].append((t,y))
    def estimate(self,g,a):
        n,y=self.cells.get((g,a),(0,0)); n0,y0=self.cells.get((g,ARMS[0]),(0,0))
        prob=y/n if n else 0; base=y0/n0 if n0 else 0
        delta=prob-base
        se=math.sqrt(prob*(1-prob)/max(1,n)+base*(1-base)/max(1,n0))
        return {"n":n,"control_n":n0,"p":round(prob,5),"control":round(base,5),"uplift":round(delta,5) if a[0]!="none" else 0,"low":round(max(-1,delta-1.96*se),5) if a[0]!="none" else 0,"high":round(min(1,delta+1.96*se),5) if a[0]!="none" else 0}
    def curve(self,g,a):
        rows=self.times[(g,a)]; at=len(rows);surv=1.; points=[{"minute":0,"unconverted":1.0,"at_risk":at}]
        by=defaultdict(lambda:[0,0])
        for t,y in rows:by[t][0]+=y;by[t][1]+=1
        ordered=sorted(by.items());j=0
        for t in (30,60,180,360,720,1440,2160,2880):
            while j<len(ordered) and ordered[j][0]<=t:
                _,(events,total)=ordered[j]
                if at:surv*=1-events/at
                at-=total;j+=1
            points.append({"minute":t,"unconverted":round(surv,4),"at_risk":at})
        return points

@lru_cache(maxsize=1)
def baseline():return Model(generate_trials(4205,80))
@lru_cache(maxsize=12)
def active_model(batches=()):
    if not batches:return baseline()
    rows=generate_trials(4205,80)
    for seed,count in batches:rows.extend(generate_trials(seed,count))
    return Model(rows)
def options(s,p,m):
    g=group(s);value=s["value"];margin=value*p["margin"]/100;out=[]
    for a in ARMS:
        if not allowed(a,p):continue
        e=m.estimate(g,a);discount=value*a[2]/100
        # ITT conversion includes organic sales; conservative discount cost on all purchases.
        cost=round(COST[a[0]]+discount*e["p"],2)
        maxcost=math.ceil(COST[a[0]]+discount)
        profit=round(margin*e["uplift"]-cost,2)
        out.append({"key":arm_key(a),"channel":a[0],"delay":a[1],"discount":a[2],"label":arm_label(a),**e,"cost":cost,"max_cost":maxcost,"profit":profit,"eligible":a[0]=="none" or (e["n"]>=30 and e["control_n"]>=30)})
    return sorted(out,key=lambda x:(-x["profit"],x["max_cost"],x["key"]))
def decision(s,p,m):
    choices=options(s,p,m); eligible=not s["purchased"] and "add_to_cart" in s["events"]
    best=next((a for a in choices if a["eligible"] and a["profit"]>0 and a["max_cost"]<=p["budget"]),next(a for a in choices if a["channel"]=="none"))
    if not eligible:best=next(a for a in choices if a["channel"]=="none")
    return {"sid":s["id"],"product":s["product"],"value":s["value"],"group":group(s),"eligible":eligible,"arm":best,"alternatives":choices,"source":"Synthetic randomized estimates; not individualized causal proof"}
def allocation(rows,p,m,limit=40):
    eligible=[s for s in rows if not s["purchased"] and "add_to_cart" in s["events"]]
    candidates=sorted(eligible,key=lambda s:(s["risk"] or 0,s["value"]),reverse=True)[:limit]
    # Multiple-choice 0/1 knapsack. Rounded-up INR 20 units never exceed budget.
    units=p["budget"]//20; dp={0:(0.0,[])}
    for s in candidates:
        choices=[a for a in options(s,p,m) if a["eligible"] and a["profit"]>0 and a["channel"]!="none"]
        # remove dominated choices to reduce DP
        best={}
        for a in choices:
            w=(a["max_cost"]+19)//20
            if w<=units and (w not in best or a["profit"]>best[w]["profit"]):best[w]=a
        nextdp=dict(dp)
        for used,(v,plan) in dp.items():
            for w,a in best.items():
                dest=used+w;score=v+a["profit"]
                if dest<=units and (dest not in nextdp or score>nextdp[dest][0]):
                    nextdp[dest]=(score,plan+[{"sid":s["id"],"product":s["product"],"group":group(s),"value":s["value"],"arm":a}])
        dp=nextdp
    _,plan=max(dp.values(),key=lambda x:x[0])
    return {"candidate_count":len(candidates),"eligible_total":len(eligible),"budget":p["budget"],"reserved":sum(x["arm"]["max_cost"] for x in plan),"expected_cost":round(sum(x["arm"]["cost"] for x in plan),2),"expected_profit":round(sum(x["arm"]["profit"] for x in plan),2),"rows":plan}
def dna(rows):
    transitions=Counter();variants=Counter();signals=Counter();cross=Counter();themes=Counter()
    for s in rows:
        ev=s["events"];variants[" → ".join(ev)]+=1
        transitions.update(zip(ev,ev[1:]))
        for f in s["friction"]:
            behavioral=any("×" in e for e in f["evidence"]); text=any(e.startswith("Feedback") for e in f["evidence"])
            signals[f["type"]]+=1;cross[(f["type"],"Both" if behavioral and text else "Events only" if behavioral else "Text only")]+=1
            for e in f["evidence"]:
                if e.startswith("Feedback"):themes.update(e.split(": ",1)[-1].split(", "))
    return {"sessions":len(rows),"variants":[{"path":k,"count":v} for k,v in variants.most_common(12)],"transitions":[{"from":a,"to":b,"count":n} for (a,b),n in transitions.most_common(20)],"fusion":[{"group":g,"count":signals[g],"both":cross[(g,"Both")],"events":cross[(g,"Events only")],"text":cross[(g,"Text only")]} for g in FRICTION],"themes":[{"term":k,"count":v} for k,v in themes.most_common(15)]}
def experiment(seed,n,p,m):
    """Independent 3-arm randomized policy experiment with synthetic environment.
    Individual assignment is randomized, outcome generated per selected policy arm.
    Model training data never reused as evaluation records."""
    n=bounded(n,90,3000,"Sample size",True);seed=bounded(seed,1,999999,"Seed",True)
    if seed==4205:raise ValueError("Evaluation seed must differ from training seed")
    rng=random.Random(seed+1000000)
    arms=["Control","Fixed email","Adaptive IQ"];assign=(arms*((n+2)//3))[:n];rng.shuffle(assign)
    results=defaultdict(lambda:{"n":0,"purchases":0,"profit":0.0,"cost":0.0})
    for label in assign:
        g=rng.choice(GROUPS);value=rng.choice((1299,1599,1999,2499,3299,4999));s={"value":value,"friction":[{"type":g}],"purchased":False,"events":["add_to_cart"],"id":"trial","product":"Simulated"}
        a=ARMS[0] if label=="Control" else ("email",60,0) if label=="Fixed email" and allowed(("email",60,0),p) else ARMS[0]
        if label=="Adaptive IQ":
            b=decision(s,p,m)["arm"];a=(b["channel"],b["delay"],b["discount"])
        y,t=simulate_one(g,a,rng);cost=COST[a[0]]+y*value*a[2]/100
        r=results[label];r["n"]+=1;r["purchases"]+=y;r["cost"]+=cost;r["profit"]+=y*value*p["margin"]/100-cost
    c=results["Control"];base=c["purchases"]/c["n"]
    out=[]
    for label in arms:
        r=results[label];rate=r["purchases"]/r["n"];d=rate-base
        se=math.sqrt(rate*(1-rate)/r["n"]+base*(1-base)/c["n"]) if label!="Control" else 0
        pooled=(r["purchases"]+c["purchases"])/(r["n"]+c["n"])
        se0=math.sqrt(pooled*(1-pooled)*(1/r["n"]+1/c["n"]))
        out.append({"label":label,**r,"profit":round(r["profit"],2),"cost":round(r["cost"],2),"rate":round(rate,5),"diff":round(d,5),"ci":[round(max(-1,d-1.96*se),5),round(min(1,d+1.96*se),5)],"p_value":round(math.erfc(abs(d/se0)/math.sqrt(2)),5) if label!="Control" and se0 else None,"profit_per_case":round(r["profit"]/r["n"],2)})
    return {"seed":seed,"sample":n,"arms":out,"mode":"Synthetic policy simulation; p-values are illustrative, not evidence of real-world effects","test":"Two-sided pooled two-proportion z-test vs control; unadjusted, exploratory"}
