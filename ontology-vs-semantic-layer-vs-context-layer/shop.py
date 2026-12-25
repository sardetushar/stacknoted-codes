"""A made-up online shop with six orders. Exchange rate and customers are invented."""
import duckdb

SCHEMA = """
CREATE TABLE orders(order_id INTEGER PRIMARY KEY, shop VARCHAR, customer_email VARCHAR,
                    placed_at TIMESTAMPTZ, status VARCHAR, currency VARCHAR, is_test BOOLEAN);
CREATE TABLE order_items(order_id INTEGER, sku VARCHAR);
CREATE TABLE payments(payment_id INTEGER PRIMARY KEY, order_id INTEGER, amount DECIMAL(10,2));
CREATE TABLE refunds(refund_id INTEGER PRIMARY KEY, order_id INTEGER, amount DECIMAL(10,2));
CREATE TABLE fx(currency VARCHAR, to_gbp DECIMAL(6,4));
CREATE TABLE loads(shop VARCHAR, loaded_through TIMESTAMPTZ);
"""
ROWS = """
INSERT INTO orders VALUES
  (1, 'London', 'ana@example.com',   '2026-11-03 10:00+00', 'paid',      'GBP', false),
  (2, 'Berlin', 'ben@example.com',   '2026-11-15 12:00+00', 'paid',      'EUR', false),
  (3, 'London', 'cara@example.com',  '2026-11-20 09:00+00', 'cancelled', 'GBP', false),
  (4, 'London', 'dev@example.com',   '2026-11-30 23:30+00', 'paid',      'GBP', false),
  (5, 'Berlin', 'eli@example.com',   '2026-12-01 00:20+00', 'paid',      'EUR', false),
  (6, 'London', 'staff@example.com', '2026-11-10 08:00+00', 'paid',      'GBP', true);
INSERT INTO order_items VALUES
  (1,'mug'), (1,'lamp'), (2,'chair'), (3,'mug'), (4,'mug'), (4,'rug'), (4,'lamp'), (5,'chair'), (6,'desk');
INSERT INTO payments VALUES (11,1,100), (12,2,200), (13,3,80), (14,4,50), (15,5,120), (16,6,999);
INSERT INTO refunds VALUES (21,2,60);
INSERT INTO fx VALUES ('GBP',1), ('EUR',0.85);
INSERT INTO loads VALUES ('London','2026-12-01 02:00+00'), ('Berlin','2026-12-01 02:00+00');
"""


def open_shop(late_feed=False, time_zone="UTC", path=":memory:"):
    con = duckdb.connect(path)
    con.execute(f"SET TimeZone = '{time_zone}'")
    con.execute(SCHEMA + ROWS)
    if late_feed:  # The Berlin shop's file stopped arriving on 14 November.
        con.execute("""
            DELETE FROM payments WHERE order_id IN (2, 5);
            DELETE FROM refunds WHERE order_id = 2;
            DELETE FROM order_items WHERE order_id IN (2, 5);
            DELETE FROM orders WHERE order_id IN (2, 5);
            UPDATE loads SET loaded_through = '2026-11-14 02:00+00' WHERE shop = 'Berlin';
        """)
    return con
