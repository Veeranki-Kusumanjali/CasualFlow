"""Validated CSV ingestion for non-personal, synthetic journey sequences."""
import csv,io,hashlib
from . import data
from .store import EVENTS
def validate(text):
    if not isinstance(text,str) or len(text)>50000: raise ValueError("CSV must be at most 50,000 characters")
    reader=csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames or set(reader.fieldnames)!={"product_id","events","feedback"}: raise ValueError("Required CSV columns: product_id,events,feedback")
    products={p["id"]:p for p in data.PRODUCTS}; rows=[]; errors=[]; seen=set()
    for i,r in enumerate(reader,2):
        if i>101: raise ValueError("Maximum 100 records per import")
        if None in r or any(v is None for v in r.values()):
            errors.append({"line":i,"error":"Malformed CSV record"}); continue
        pid=r["product_id"].strip(); events=[x.strip() for x in r["events"].split("|") if x.strip()]; feedback=r["feedback"].strip()
        error=None
        if pid not in products: error="Unknown product_id"
        elif not events or events[0]!="visit" or len(events)>100 or any(e not in EVENTS for e in events): error="Events must start with visit and use known event names (max 100)"
        elif len(feedback)>1000: error="Feedback is too long"
        elif events.count("purchase")>1 or events.count("abandon")>1: error="Duplicate purchase or abandonment"
        elif "checkout" in events and ("add_to_cart" not in events or events.index("add_to_cart")>events.index("checkout")): error="Checkout requires earlier add_to_cart"
        elif "purchase" in events and ("checkout" not in events or events.index("checkout")>events.index("purchase")): error="Purchase requires earlier checkout"
        elif any(e in events and ("checkout" not in events or events.index(e)<events.index("checkout")) for e in ("payment_failed","shipping_fee","checkout_error","checkout_retry")): error="Payment or checkout friction requires earlier checkout"
        if error: errors.append({"line":i,"error":error}); continue
        fingerprint=hashlib.sha256((pid+"\0"+"|".join(events)+"\0"+feedback).encode()).hexdigest()
        if fingerprint in seen: errors.append({"line":i,"error":"Duplicate record in file"}); continue
        seen.add(fingerprint)
        rows.append({"line":i,"product":products[pid],"events":events,"feedback":feedback,"fingerprint":fingerprint})
    if not rows and not errors: raise ValueError("CSV has no records")
    return rows,errors
