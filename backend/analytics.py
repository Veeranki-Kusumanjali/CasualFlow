"""Aggregate data for interactive flow and heatmap. Every count is a distinct session."""
from collections import Counter
STAGES=[("visit","Visit"),("view_product","Product view"),("add_to_cart","Cart"),("checkout","Checkout"),("purchase","Purchase")]

def milestone(s):
    events=s["events"]
    if "purchase" in events:return "Purchase"
    if "checkout" in events:return "Checkout"
    if "add_to_cart" in events:return "Cart"
    if "view_product" in events:return "Product view"
    return "Visit"

def topology(rows):
    milestones=[label for _,label in STAGES]
    # Count actual adjacent reached stages, not a fabricated funnel path.
    nodes=Counter(); links=Counter(); terminal=Counter(); heat={}
    for s in rows:
        ev=s["events"]; reached=[label for key,label in STAGES if key in ev]
        nodes.update(reached)
        for a,b in zip(reached,reached[1:]):links[a,b]+=1
        last=milestone(s); outcome="Purchased" if s["purchased"] else "Abandoned" if s["stage"]=="Abandoned" else "Active"
        terminal[last,outcome]+=1
        for f in s["friction"]:
            heat.setdefault(f["type"],Counter())[last]+=1
    return {"stages":[{"key":key,"label":label,"count":nodes[label],"terminal":{outcome:terminal[label,outcome] for outcome in ("Purchased","Abandoned","Active")}} for key,label in STAGES],
            "links":[{"from":a,"to":b,"count":n} for (a,b),n in sorted(links.items())],
            "heatmap":[{"friction":k,"counts":[v[m] for m in milestones],"total":sum(v.values())} for k,v in sorted(heat.items(),key=lambda kv:-sum(kv[1].values()))],
            "columns":milestones}
