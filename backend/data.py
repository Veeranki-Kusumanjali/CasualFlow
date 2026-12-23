"""Synthetic data and reproducible scenarios; no personal data."""
import random, time
PRODUCTS = [
 {"id":"P101","name":"Pulse Wireless Earbuds","category":"Electronics","price":1999,"icon":"♫","color":"#dce7ff","description":"Wireless audio, charging case and noise isolation."},
 {"id":"P102","name":"Stride Running Shoes","category":"Fashion","price":2499,"icon":"↗","color":"#ffe5d9","description":"Breathable everyday running shoes with cushioned soles."},
 {"id":"P103","name":"BlendPro Mixer","category":"Home","price":3299,"icon":"◉","color":"#def5e8","description":"Three-jar mixer with multiple speed settings."},
 {"id":"P104","name":"Orbit Smart Watch","category":"Electronics","price":4999,"icon":"◷","color":"#ebe2ff","description":"Fitness tracking, notifications and a bright display."},
 {"id":"P105","name":"Transit Backpack","category":"Fashion","price":1299,"icon":"▣","color":"#ffefc8","description":"Water-resistant travel backpack with laptop compartment."},
 {"id":"P106","name":"Studio Desk Lamp","category":"Home","price":1599,"icon":"☀","color":"#dbf1f7","description":"Adjustable desk lighting for work or study."},
]
SCENARIOS = {
 "payment": {"name":"Payment failure","product":"P104","events":["visit","view_product","add_to_cart","checkout","payment_failed","payment_failed","abandon"],"feedback":"UPI payment failed twice."},
 "delivery": {"name":"Delivery uncertainty","product":"P103","events":["visit","view_product","add_to_cart","check_delivery","check_delivery","delivery_unavailable","abandon"],"feedback":"Delivery date is not clear."},
 "information":{"name":"Product information","product":"P102","events":["visit","view_product","view_specs","view_specs","compare","compare","add_to_cart","abandon"],"feedback":"Size and warranty details are not clear."},
 "shipping":{"name":"Unexpected shipping fees","product":"P105","events":["visit","view_product","add_to_cart","checkout","shipping_fee","abandon"],"feedback":"Unexpected shipping fee."},
 "recommendation":{"name":"Poor recommendations","product":"P101","events":["visit","search","search_empty","reco_ignored","reco_ignored","abandon"],"feedback":"Suggestions are irrelevant."},
 "post":{"name":"Delayed order","product":"P106","events":["visit","view_product","add_to_cart","checkout","purchase","order_status","delivery_delayed","support_chat"],"feedback":"My order is delayed."},
 "checkout":{"name":"Checkout complexity","product":"P105","events":["visit","view_product","add_to_cart","checkout","checkout_error","checkout_retry","abandon"],"feedback":"Checkout stuck with a form error."},
}
def generate(n=600, seed=7):
    rng=random.Random(seed); out=[]; now=time.time()
    for i in range(n):
        kind=rng.choice(["smooth","smooth",*SCENARIOS]); product=rng.choice(PRODUCTS)
        if kind=="smooth":
            events=["visit","view_product","add_to_cart","checkout"]
            events += ["purchase"] if rng.random()<.9 else ["abandon"]; feedback=""
        else:
            sample=SCENARIOS[kind]; events=list(sample["events"]); feedback=sample["feedback"]
            if "abandon" in events and rng.random()<.28:
                events.remove("abandon")
                if "add_to_cart" not in events: events.append("add_to_cart")
                if "checkout" not in events: events.append("checkout")
                events.append("purchase")
            if rng.random()<.25: feedback=""
        out.append({"id":f"S{i+1:04d}","product":product["name"],"value":product["price"],"events":events,
                    "feedback":feedback,"created":now-rng.randint(0,29)*86400-rng.randint(30,80000)})
    return out
