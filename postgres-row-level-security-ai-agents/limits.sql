-- One login for each shop's agent. A login can't be changed from inside a query.
CREATE ROLE agent_berlin LOGIN PASSWORD :'berlin_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE agent_london LOGIN PASSWORD :'london_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE shop_agents NOLOGIN;
GRANT shop_agents TO agent_berlin, agent_london;

-- Which shop each login may see.
CREATE TABLE agent_shops (login name PRIMARY KEY, shop text NOT NULL);
INSERT INTO agent_shops VALUES ('agent_berlin', 'Berlin'), ('agent_london', 'London');
GRANT SELECT ON agent_shops TO shop_agents;
ALTER TABLE agent_shops ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_login ON agent_shops FOR SELECT TO shop_agents USING (login = session_user);

-- Columns: everything except the customer's email.
GRANT SELECT (order_id, shop, placed_at, status, amount) ON orders TO shop_agents;

-- Rows: only that login's shop.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_shop ON orders FOR SELECT TO shop_agents
    USING (shop = (SELECT a.shop FROM agent_shops a WHERE a.login = session_user));

-- Views run with the rights of their owner unless you say otherwise.
ALTER VIEW shop_totals SET (security_invoker = true);
GRANT SELECT ON shop_totals TO shop_agents;

-- Everyone may call a new function unless you say otherwise.
REVOKE EXECUTE ON FUNCTION cancel_order FROM PUBLIC;
ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- No temporary tables.
REVOKE TEMPORARY ON DATABASE :"database" FROM PUBLIC;
