"""Owner-only aggregate reporting over synthetic billing records. No real revenue or provider costs."""
from billing_owner import owner
from billing import require_staging
from family_accounts import FamilyError

def snapshot(store,admin,token):
    owner(admin,token)
    require_staging()
    with store.connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        now,month=db.execute("SELECT CURRENT_TIMESTAMP,date_trunc('month',CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date").fetchone()
        # Always filter to synthetic accounts, even if a staging database was mispopulated.
        accounts=db.execute("""SELECT COALESCE(e.plan_id,'free'),count(*)
          FROM lolo_parents p LEFT JOIN lolo_billing_test_effective e ON e.parent_id=p.id
          WHERE p.disabled_at IS NULL AND right(p.email,13)='@example.test' GROUP BY 1""").fetchall()
        plans={k:0 for k in ("free","plus","family")}
        for k,v in accounts:
            if k not in plans:raise FamilyError(503,"Unknown reporting plan.")
            plans[k]=v
        students=db.execute("""SELECT count(*) FROM lolo_children c JOIN lolo_parents p ON p.id=c.parent_id
          WHERE p.disabled_at IS NULL AND right(p.email,13)='@example.test'""").fetchone()[0]
        sources=db.execute("""SELECT
          count(*) FILTER(WHERE e.order_id IS NOT NULL),
          count(*) FILTER(WHERE e.order_id IS NULL AND g.source='manual'),
          count(*) FILTER(WHERE e.order_id IS NULL AND g.source='trial')
          FROM lolo_billing_test_effective a JOIN lolo_parents p ON p.id=a.parent_id
          LEFT JOIN lolo_billing_test_entitlements e ON e.parent_id=a.parent_id AND e.starts_at<=CURRENT_TIMESTAMP AND e.ends_at>CURRENT_TIMESTAMP
          LEFT JOIN lolo_billing_test_grants g ON g.parent_id=a.parent_id AND g.revoked_at IS NULL AND g.starts_at<=CURRENT_TIMESTAMP AND g.ends_at>CURRENT_TIMESTAMP
          WHERE p.disabled_at IS NULL AND right(p.email,13)='@example.test'""").fetchone()
        orders=db.execute("""SELECT count(*) FILTER(WHERE o.status='pending' AND o.expires_at>CURRENT_TIMESTAMP),
          count(*) FILTER(WHERE o.status='cancelled' OR (o.status='pending' AND o.expires_at<=CURRENT_TIMESTAMP)),
          count(*) FILTER(WHERE o.status='test_paid'),
          COALESCE(sum(o.amount_minor) FILTER(WHERE o.status='test_paid'),0),
          COALESCE(sum(o.discount_minor) FILTER(WHERE o.status='test_paid'),0)
          FROM lolo_billing_orders o JOIN lolo_parents p ON p.id=o.parent_id WHERE right(p.email,13)='@example.test'""").fetchone()
        usage=db.execute("""SELECT u.feature,COALESCE(sum(u.units),0),count(*) FROM lolo_billing_test_usage u
          JOIN lolo_parents p ON p.id=u.parent_id WHERE right(p.email,13)='@example.test' AND u.month=%s GROUP BY u.feature""",(month,)).fetchall()
        uses={"voice":{"reservedUnits":0,"reservations":0},"pronunciation":{"reservedUnits":0,"reservations":0}}
        for name,units,n in usage:
            if name in uses:uses[name]={"reservedUnits":units,"reservations":n}
        trial=db.execute("""SELECT count(*) FROM lolo_billing_test_redemptions r JOIN lolo_parents p ON p.id=r.parent_id WHERE right(p.email,13)='@example.test'""").fetchone()[0]
        discounts=db.execute("""SELECT count(*) FILTER(WHERE o.status='test_paid'), count(*) FILTER(WHERE o.status='pending' AND o.expires_at>CURRENT_TIMESTAMP)
          FROM lolo_billing_orders o JOIN lolo_parents p ON p.id=o.parent_id WHERE o.discount_id IS NOT NULL AND right(p.email,13)='@example.test'""").fetchone()
        devices=db.execute("""SELECT count(*) FILTER(WHERE d.revoked_at IS NULL), count(*) FILTER(WHERE d.revoked_at IS NOT NULL)
          FROM lolo_offline_test_devices d JOIN lolo_parents p ON p.id=d.parent_id WHERE right(p.email,13)='@example.test'""").fetchone()
        return {"testOnly":True,"asOf":now.isoformat(),"usageMonth":month.isoformat(),"currency":"EGP",
          "activeAccounts":sum(plans.values()),"studentProfiles":students,"plans":plans,
          "activeSources":{"testSettlement":sources[0],"manual":sources[1],"trial":sources[2]},
          "orders":{"pending":orders[0],"cancelledOrExpired":orders[1],"testSettled":orders[2],"testAmountMinor":str(orders[3]),"testDiscountMinor":str(orders[4])},
          "usage":uses,"campaigns":{"trialRedemptions":trial,"discountSettled":discounts[0],"discountPending":discounts[1]},
          "devices":{"registeredNotRevoked":devices[0],"revoked":devices[1]},
          "realRevenueMinor":None,"actualProviderCostMinor":None}


def subscribers(store,admin,token,plan,status,query,offset):
    """Bounded read-only synthetic directory, not a production customer export."""
    import os,re
    owner(admin,token)
    if os.environ.get("LOLO_BILLING_DIRECTORY_STAGING")!="true":raise FamilyError(503,"Subscriber directory disabled.")
    if plan not in ("all","free","plus","family") or status not in ("all","active","expiring","expired","free"):
        raise FamilyError(400,"Invalid filter.")
    if type(query) is not str or len(query)>100 or not re.fullmatch(r"[A-Za-z0-9._+@-]*",query):
        raise FamilyError(400,"Invalid search.")
    if type(offset) is not int or not 0<=offset<=1000:raise FamilyError(400,"Invalid page.")
    with store.connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        now,month=db.execute("SELECT CURRENT_TIMESTAMP,date_trunc('month',CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date").fetchone()
        rows=db.execute("""WITH directory AS (
          SELECT p.id,p.email,COALESCE(e.plan_id,'free') AS plan,e.ends_at,
          CASE WHEN e.parent_id IS NOT NULL THEN
            CASE WHEN e.ends_at<=CURRENT_TIMESTAMP+INTERVAL '7 days' THEN 'expiring' ELSE 'active' END
          WHEN EXISTS(SELECT 1 FROM lolo_billing_test_entitlements t WHERE t.parent_id=p.id AND t.ends_at<=CURRENT_TIMESTAMP)
            OR EXISTS(SELECT 1 FROM lolo_billing_test_grants g WHERE g.parent_id=p.id AND (g.ends_at<=CURRENT_TIMESTAMP OR g.revoked_at IS NOT NULL))
            THEN 'expired' ELSE 'free' END AS state
          FROM lolo_parents p LEFT JOIN lolo_billing_test_effective e ON e.parent_id=p.id
          WHERE p.disabled_at IS NULL AND right(p.email,13)='@example.test' AND strpos(lower(p.email),lower(%s))>0
        ), page AS (
          SELECT * FROM directory WHERE (%s='all' OR plan=%s)
            AND (%s='all' OR state=%s OR (%s='active' AND state='expiring'))
          ORDER BY email,id LIMIT 26 OFFSET %s
        )
        SELECT p.email,p.plan,p.ends_at,p.state,b.child_limit,b.voice_seconds,b.pronunciation_attempts,
          (SELECT count(*) FROM lolo_children c WHERE c.parent_id=p.id),
          (SELECT COALESCE(sum(u.units),0) FROM lolo_billing_test_usage u WHERE u.parent_id=p.id AND u.month=%s AND u.feature='voice'),
          (SELECT COALESCE(sum(u.units),0) FROM lolo_billing_test_usage u WHERE u.parent_id=p.id AND u.month=%s AND u.feature='pronunciation'),
          (SELECT count(*) FROM lolo_offline_test_devices d WHERE d.parent_id=p.id AND d.revoked_at IS NULL)
        FROM page p JOIN lolo_billing_plans b ON b.id=p.plan ORDER BY p.email,p.id""",
        (query,plan,plan,status,status,status,offset,month,month)).fetchall()
        return {"testOnly":True,"asOf":now.isoformat(),"usageMonth":month.isoformat(),"nextOffset":offset+25 if len(rows)>25 and offset+25<=1000 else None,
            "subscribers":[{"email":r[0],"planId":r[1],"endsAt":r[2].isoformat() if r[2] else None,"status":r[3],"childLimit":r[4],"voiceLimit":r[5],"pronunciationLimit":r[6],
                "childCount":r[7],"voiceReserved":r[8],"pronunciationReserved":r[9],"registeredNotRevoked":r[10]} for r in rows[:25]]}
