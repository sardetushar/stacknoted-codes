-- One row for each order that counts, in pounds.
select o.order_id,
       cast(o.placed_at at time zone 'Europe/London' as date) as placed_on,
       o.shop,
       coalesce(r.refunded, 0) * fx.to_gbp as refunded_gbp,
       (p.paid - coalesce(r.refunded, 0)) * fx.to_gbp as gbp
from main.orders o
join (select order_id, sum(amount) as paid from main.payments group by order_id) p using (order_id)
join main.fx fx using (currency)
left join (select order_id, sum(amount) as refunded from main.refunds group by order_id) r using (order_id)
where o.status = 'paid' and not o.is_test
