"""Transparent business triage and scenario planning. No external services."""
from collections import Counter
from . import data

def opportunity(rows, actions):
    """Explainable priority: 60% model score + 25% relative cart value + 15% evidence."""
    occupied={a["sid"] for a in actions if a["status"] in ("pending","approved","sent","recovered")}
    candidates=[s for s in rows if not s["purchased"] and s["risk"] is not None and s["friction"] and "add_to_cart" in s["events"]]
    ceiling=max([s["value"] for s in candidates]+[1])
    out=[]
    for s in candidates:
        f=s["friction"][0]
        risk=round(.60*s["risk"],1); value=round(.25*100*s["value"]/ceiling,1); evidence=round(.15*min(100,20*f["score"]),1)
        out.append({"id":s["id"],"source":s["source"],"product":s["product"],"stage":s["stage"],"risk":s["risk"],"value":s["value"],
            "friction":f["type"],"team":f["team"],"evidence":f["evidence"],"recommendation":f["action"],"message":f["message"],
            "priority":round(risk+value+evidence,1),"breakdown":{"risk":risk,"value":value,"evidence":evidence},"in_workflow":s["id"] in occupied})
    return sorted(out,key=lambda v:(v["in_workflow"],-v["priority"],-v["value"],v["id"]))

def product_intel(rows):
    result=[]
    for p in data.PRODUCTS:
        ss=[s for s in rows if s["product"]==p["name"]]; n=len(ss)
        carts=[s for s in ss if "add_to_cart" in s["events"]]
        frictions=Counter(f["type"] for s in ss for f in s["friction"])
        result.append({"id":p["id"],"product":p["name"],"category":p["category"],"price":p["price"],"sessions":n,
          "purchased":sum(s["purchased"] for s in ss),"conversion":round(100*sum(s["purchased"] for s in ss)/max(1,n),1),
          "friction_rate":round(100*sum(bool(s["friction"]) for s in ss)/max(1,n),1),
          "abandonment":round(100*sum(s["stage"]=="Abandoned" for s in carts)/max(1,len(carts)),1),
          "value":sum(s["value"] for s in carts if not s["purchased"]),
          "top_friction":frictions.most_common(1)[0][0] if frictions else "None detected",
          "count":frictions.most_common(1)[0][1] if frictions else 0})
    return sorted(result,key=lambda r:-r["value"])

def impact(rows, actions, coverage, success, cost):
    """A sensitivity model (not a causal prediction): unique eligible carts."""
    for label,val,lo,hi in [("coverage",coverage,0,100),("success",success,0,100),("cost",cost,0,100000)]:
        if not isinstance(val,(int,float)) or not lo<=val<=hi: raise ValueError(f"{label} must be between {lo} and {hi}")
    pool=[s for s in opportunity(rows,actions) if not s["in_workflow"]]
    n=round(len(pool)*coverage/100); selected=pool[:n]
    gross=sum(s["value"] for s in selected)*success/100
    total_cost=n*cost
    return {"eligible":len(pool),"selected":n,"selected_value":sum(s["value"] for s in selected),"expected_conversions":round(n*success/100,1),
        "gross":round(gross),"cost":round(total_cost),"gross_less_intervention_cost":round(gross-total_cost),
        "lower":round(sum(s["value"] for s in selected)*max(0,success-10)/100),
        "upper":round(sum(s["value"] for s in selected)*min(100,success+10)/100),
        "coverage":coverage,"success":success,"cost_per":cost}
