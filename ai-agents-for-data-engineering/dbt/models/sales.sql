{{ config(materialized='incremental', unique_key='order_id') }}

select order_id, shop, placed_at, status, amount
from {{ source('feed', 'sales_file') }}
{% if is_incremental() %}
where placed_at >= (select max(placed_at) - interval 3 day from {{ this }})
{% endif %}
