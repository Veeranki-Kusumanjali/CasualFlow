"""Explainable rules plus a reproducible logistic regression baseline."""
import math, random
from collections import Counter

FRICTION = {
    "Payment failure": ({"payment_failed": 2}, ["payment failed", "upi", "debited"], "Engineering", "Payment gateway or method may have failed", "Offer a retry or alternative payment method", "We noticed a payment issue with your {p}. Would you like help trying again?"),
    "Delivery uncertainty": ({"check_delivery": 1, "delivery_unavailable": 3}, ["delivery date", "delivery uncertain", "shipping time"], "Operations", "The delivery estimate or serviceability may be unclear", "Confirm delivery date and alternatives", "We can help confirm delivery availability for your {p}."),
    "Unclear product information": ({"view_specs": 1, "compare": 1}, ["warranty", "size", "not clear", "confus"], "Product", "Specifications or comparison information may be insufficient", "Clarify specifications, size, warranty and comparison", "Need help comparing your {p}? We can explain its features and warranty."),
    "Poor recommendations": ({"reco_ignored": 1.5, "search": .5, "search_empty": 2}, ["irrelevant", "suggestion", "no results"], "Marketing", "Recommendations may not match the customer's intent", "Offer relevant alternatives", "We can share more suitable alternatives to your {p}."),
    "Unexpected shipping charges": ({"shipping_fee": 3, "cart_removed": 1}, ["shipping charge", "shipping fee", "extra cost"], "Operations", "Unexpected charges may be discouraging purchase", "Explain the total cost and available shipping options", "We can clarify your shipping cost and available options for the {p}."),
    "Checkout complexity": ({"checkout_error": 3, "checkout_retry": 2}, ["checkout stuck", "form error"], "Engineering", "Checkout may be difficult to complete", "Assist with checkout and review errors", "Can we help you finish checking out your {p}?"),
    "Post-purchase concern": ({"order_status": .7, "support_chat": 1.5, "delivery_delayed": 3}, ["refund", "delayed", "return"], "Customer service", "Order delay, refund or support concerns may be unresolved", "Provide order update and route to an agent", "We are checking your {p} order and can assist with next steps."),
}
SIGNALS = sorted({e for f in FRICTION.values() for e in f[0]} - {"order_status","support_chat","delivery_delayed"})
_w = [0.0] * (len(SIGNALS) + 1)

def features(events):
    # Never use purchase or later events in pre-purchase prediction.
    if "purchase" in events: events = events[:events.index("purchase")]
    return [1.0] + [min(events.count(e), 3) for e in SIGNALS]

def predict(x):
    z = max(-40, min(40, sum(a*b for a,b in zip(_w,x))))
    return 1/(1+math.exp(-z))

def train(sessions, epochs=50, lr=.035):
    rows = [(features(s["events"]), int("purchase" not in s["events"])) for s in sessions]
    rng = random.Random(31)
    _w[:] = [0.0]*len(_w)
    for _ in range(epochs):
        rng.shuffle(rows)
        for x,y in rows:
            err = y-predict(x)
            _w[:] = [w+lr*err*v for w,v in zip(_w,x)]

def evaluate(sessions):
    pairs = [(predict(features(s["events"])), int("purchase" not in s["events"])) for s in sessions]
    tp = sum(p >= .5 and y for p,y in pairs); fp = sum(p >= .5 and not y for p,y in pairs)
    fn = sum(p < .5 and y for p,y in pairs); tn = sum(p < .5 and not y for p,y in pairs)
    precision = tp/max(1,tp+fp); recall = tp/max(1,tp+fn)
    pos = [p for p,y in pairs if y]; neg = [p for p,y in pairs if not y]
    auc = sum(1 if p>n else .5 if p==n else 0 for p in pos for n in neg)/max(1,len(pos)*len(neg))
    return {"accuracy":round((tp+tn)/len(pairs)*100,1),"precision":round(precision*100,1),"recall":round(recall*100,1),
            "f1":round(2*precision*recall/max(1e-9,precision+recall)*100,1),"auc":round(auc,3),"tp":tp,"fp":fp,"fn":fn,"tn":tn,"test_size":len(pairs)}

def analyze(s):
    events=s["events"]; text=s.get("feedback","").lower(); found=[]
    for name,(weights,words,team,cause,action,msg) in FRICTION.items():
        score=sum(events.count(e)*w for e,w in weights.items())
        evidence=[f"{e.replace('_',' ').title()} ×{events.count(e)}" for e in weights if e in events]
        matches=[k for k in words if k in text]
        if matches: score+=2; evidence.append("Feedback mentions: "+", ".join(matches))
        if score>=2:
            found.append({"type":name,"score":round(score,1),"evidence":evidence,"team":team,"cause":cause,"action":action,"message":msg.format(p=s.get("product","item"))})
    found.sort(key=lambda f:-f["score"])
    bought="purchase" in events; x=features(events)
    factors=[{"signal":e.replace("_"," ").title(),"contribution":round(w*v,3)} for e,w,v in zip(SIGNALS,_w[1:],x[1:]) if v]
    factors.sort(key=lambda f:-abs(f["contribution"]))
    return {**s, "purchased":bought, "risk":None if bought else round(predict(x)*100), "friction":found,"factors":factors,
            "stage": "Purchased" if bought else "Abandoned" if "abandon" in events else "Checkout" if "checkout" in events else "Cart" if "add_to_cart" in events else "Browsing"}
