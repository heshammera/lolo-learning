"""Synthetic-only Plus -> Family upgrade. No payment provider or public settlement."""
import os
import uuid
from datetime import timedelta
from billing import require_staging,parent_for_test,identifier
from family_accounts import FamilyError

def gate():
    require_staging()
    if os.environ.get("LOLO_BILLING_UPGRADE_STAGING")!="true":raise FamilyError(503,"Upgrade staging disabled.")

def micros(delta):
    return (delta.days*86400+delta.seconds)*1000000+delta.microseconds

def credit_for(amount,start,end,now):
    if type(amount) is not int or amount<=0 or not start<=now<end:
        raise FamilyError(409,"Invalid remaining subscription.")
    return amount*micros(end-now)//micros(end-start)

def source(db,parent):
    row=db.execute("""SELECT e.order_id,e.starts_at,e.ends_at,o.period,o.amount_minor,
        e.ends_at=e.starts_at+CASE o.period WHEN 'monthly' THEN INTERVAL '1 month' ELSE INTERVAL '1 year' END
        FROM lolo_billing_test_entitlements e JOIN lolo_billing_orders o ON o.id=e.order_id
        WHERE e.parent_id=%s AND o.parent_id=e.parent_id AND e.plan_id='plus' AND o.plan_id='plus'
        AND o.status='test_paid' AND e.starts_at<=clock_timestamp() AND e.ends_at>clock_timestamp()
        FOR UPDATE OF e,o""",(parent,)).fetchone()
    if not row or not row[5]:raise FamilyError(409,"Only an active single-term Plus test purchase can be upgraded.")
    if db.execute("""SELECT 1 FROM lolo_billing_test_grants WHERE parent_id=%s AND revoked_at IS NULL
        AND starts_at<=clock_timestamp() AND ends_at>clock_timestamp()""",(parent,)).fetchone():raise FamilyError(409,"Overlapping grant.")
    return row

def price(db,period):
    p=db.execute("SELECT monthly_minor,yearly_minor,revision FROM lolo_billing_plans WHERE id='family' AND enabled=true FOR SHARE").fetchone()
    if not p:raise FamilyError(409,"Family unavailable.")
    return p[0] if period=="monthly" else p[1],p[2]

def record(r):
    return {"id":str(r[0]),"period":r[1],"familyPriceMinor":r[2],"creditMinor":r[3],"amountMinor":r[4],
            "expiresAt":r[5].isoformat(),"status":r[6],"currency":"EGP","testOnly":True}
FIELDS="id,period,family_price_minor,credit_minor,amount_minor,expires_at,status"

def quote(store,token,operation_id):
    gate();op=identifier(operation_id)
    with store.connect() as db:
        parent=parent_for_test(store,db,token,lock=True)
        prior=db.execute("SELECT "+FIELDS+" FROM lolo_billing_upgrade_quotes WHERE parent_id=%s AND operation_id=%s",(parent,op)).fetchone()
        if prior:return record(prior)
        old,start,end,period,paid,_=source(db,parent)
        full,revision=price(db,period)
        now=db.execute("SELECT clock_timestamp()").fetchone()[0]
        credit=credit_for(paid,start,end,now)
        if not 0<=credit<full:raise FamilyError(409,"Upgrade requires a positive amount.")
        db.execute("UPDATE lolo_billing_upgrade_quotes SET status='cancelled' WHERE parent_id=%s AND status IN ('quoted','confirmed') AND expires_at<=%s",(parent,now))
        if db.execute("SELECT count(*) FROM lolo_billing_upgrade_quotes WHERE parent_id=%s AND status IN ('quoted','confirmed')",(parent,)).fetchone()[0]>=3:raise FamilyError(409,"Too many upgrade quotes.")
        r=db.execute("""INSERT INTO lolo_billing_upgrade_quotes(id,parent_id,operation_id,source_order_id,source_end,period,
            family_price_minor,credit_minor,amount_minor,plan_revision,expires_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING """+FIELDS,
            (uuid.uuid4(),parent,op,old,end,period,full,credit,full-credit,revision,min(end,now+timedelta(minutes=5)))).fetchone()
        return record(r)

def confirm(store,token,quote_id,expected_amount):
    gate()
    if type(expected_amount) is not int or expected_amount<=0:raise FamilyError(400,"Invalid quote.")
    with store.connect() as db:
        parent=parent_for_test(store,db,token,lock=True)
        ident=identifier(quote_id)
        r=db.execute("SELECT "+FIELDS+",expires_at>clock_timestamp() FROM lolo_billing_upgrade_quotes WHERE id=%s AND parent_id=%s FOR UPDATE",(ident,parent)).fetchone()
        if not r:raise FamilyError(404,"Quote not found.")
        if r[4]!=expected_amount or not r[7] or r[6] not in ("quoted","confirmed"):raise FamilyError(409,"Quote expired or changed.")
        db.execute("UPDATE lolo_billing_upgrade_quotes SET status='confirmed' WHERE id=%s",(ident,))
        return record((*r[:6],"confirmed"))

def test_settle(store,quote_id,amount,currency):
    """Trusted test harness ONLY, not an HTTP route."""
    gate()
    if type(amount) is not int or currency!="EGP":raise FamilyError(400,"Invalid settlement evidence.")
    ident=identifier(quote_id)
    with store.connect() as db:
        p=db.execute("""SELECT p.id FROM lolo_billing_upgrade_quotes q JOIN lolo_parents p ON p.id=q.parent_id
          WHERE q.id=%s AND p.disabled_at IS NULL AND right(p.email,13)='@example.test' FOR UPDATE OF p""",(ident,)).fetchone()
        if not p:raise FamilyError(404,"Quote not found.")
        parent=p[0]
        r=db.execute("""SELECT source_order_id,source_end,period,family_price_minor,amount_minor,plan_revision,status,
            expires_at>clock_timestamp(),settled_order_id FROM lolo_billing_upgrade_quotes WHERE id=%s FOR UPDATE""",(ident,)).fetchone()
        if r[4]!=amount:raise FamilyError(400,"Amount mismatch.")
        if r[6]=="settled":return {"testOnly":True,"status":"settled","orderId":str(r[8])}
        if r[6]!="confirmed" or not r[7]:raise FamilyError(409,"Quote not confirmed or expired.")
        old,_,end,period,_,_=source(db,parent)
        if (old,end,period)!=(r[0],r[1],r[2]) or price(db,period)!=(r[3],r[5]):raise FamilyError(409,"Subscription or plan changed.")
        order=uuid.uuid4()
        # A new Family term starts now; remaining Plus value is credited in the immutable quote.
        db.execute("""INSERT INTO lolo_billing_orders(id,parent_id,operation_id,plan_id,period,amount_minor,currency,status,original_amount_minor,discount_minor)
          VALUES (%s,%s,%s,'family',%s,%s,'EGP','test_paid',%s,0)""",(order,parent,uuid.uuid4(),period,amount,amount))
        interval="1 month" if period=="monthly" else "1 year"
        db.execute("""UPDATE lolo_billing_test_entitlements SET order_id=%s,plan_id='family',
          starts_at=CURRENT_TIMESTAMP,ends_at=CURRENT_TIMESTAMP+%s::interval WHERE parent_id=%s""",(order,interval,parent))
        db.execute("UPDATE lolo_billing_upgrade_quotes SET status='settled',settled_order_id=%s WHERE id=%s",(order,ident))
        db.execute("UPDATE lolo_billing_upgrade_quotes SET status='cancelled' WHERE parent_id=%s AND id<>%s AND status IN ('quoted','confirmed')",(parent,ident))
        return {"testOnly":True,"status":"settled","orderId":str(order)}

def history(store,token):
    gate()
    with store.connect() as db:
        parent=parent_for_test(store,db,token)
        rows=db.execute("SELECT "+FIELDS+" FROM lolo_billing_upgrade_quotes WHERE parent_id=%s ORDER BY created_at DESC,id LIMIT 20",(parent,)).fetchall()
        return {"testOnly":True,"quotes":[record(r) for r in rows]}
