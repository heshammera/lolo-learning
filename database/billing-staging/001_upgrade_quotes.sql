-- Apply explicitly only to isolated disposable billing staging database.
CREATE TABLE IF NOT EXISTS lolo_billing_upgrade_quotes (
 id UUID PRIMARY KEY,
 parent_id UUID NOT NULL REFERENCES lolo_parents(id) ON DELETE CASCADE,
 operation_id UUID NOT NULL,
 source_order_id UUID NOT NULL REFERENCES lolo_billing_orders(id) ON DELETE CASCADE,
 source_end TIMESTAMPTZ NOT NULL,
 period TEXT NOT NULL CHECK(period IN ('monthly','yearly')),
 family_price_minor INTEGER NOT NULL CHECK(family_price_minor>0),
 credit_minor INTEGER NOT NULL CHECK(credit_minor>=0),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0),
 plan_revision INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'quoted' CHECK(status IN ('quoted','confirmed','cancelled','settled')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
 expires_at TIMESTAMPTZ NOT NULL,
 settled_order_id UUID UNIQUE REFERENCES lolo_billing_orders(id) ON DELETE CASCADE,
 UNIQUE(parent_id,operation_id),
 CHECK(amount_minor=family_price_minor-credit_minor),
 CHECK((status='settled')=(settled_order_id IS NOT NULL))
);
REVOKE ALL ON lolo_billing_upgrade_quotes FROM PUBLIC;
