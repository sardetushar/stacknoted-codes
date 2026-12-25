-- A made-up shop with two branches. Run as the owner of the database.
CREATE TABLE orders (
    order_id integer PRIMARY KEY,
    shop text NOT NULL,
    customer_email text NOT NULL,
    placed_at timestamptz NOT NULL,
    status text NOT NULL,
    amount numeric(10,2) NOT NULL
);
INSERT INTO orders
SELECT n, CASE WHEN n % 5 < 3 THEN 'London' ELSE 'Berlin' END, 'customer' || n % 90 || '@example.com',
       timestamptz '2026-11-01 09:00+00' + n * interval '2 hours', CASE WHEN n % 9 = 0 THEN 'cancelled' ELSE 'paid' END, 20 + n % 7 * 15
FROM generate_series(1, 300) AS n;

-- Two things that many databases already have: a reporting view, and a helper that is allowed to write.
CREATE VIEW shop_totals AS SELECT shop, count(*) AS orders, sum(amount) AS total FROM orders WHERE status = 'paid' GROUP BY shop;
CREATE FUNCTION cancel_order(id integer) RETURNS text LANGUAGE sql SECURITY DEFINER SET search_path = public
    AS $$ UPDATE orders SET status = 'cancelled' WHERE order_id = id RETURNING status $$;
