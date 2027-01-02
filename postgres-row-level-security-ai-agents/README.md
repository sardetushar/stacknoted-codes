# Postgres row-level security for AI agents: ten attempts, four setups

Companion code for the StackNoted guide "Postgres row-level security for AI agents: limit what they can read".

Ten queries that an agent could send are run against four ways of connecting it to Postgres. The last setup has row, column, time and size limits, and stops all ten.

| File | What it does |
| --- | --- |
| `shop.sql` | A made-up shop with 300 orders, a reporting view and a function that can cancel an order |
| `limits.sql` | The agent's logins, grants, row rules and revoked rights |
| `ask.py` | Runs one query with a time limit and a row limit |
| `attempts.py` | The ten attempts and the four setups |
| `output.txt` | Output from our run |

You need an empty Postgres server, version 15 or later, and a superuser login for it. We used 19.0 with Python 3.14.7. **Don't use a server that holds anything you care about.** The script creates and drops databases and the logins `agent_berlin`, `agent_london` and `shop_agents`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
# Set ADMIN_URL to your server, for example: host=127.0.0.1 port=5432 dbname=postgres user=postgres password=...
python attempts.py       # under a minute
python -m pytest -q      # about a minute
```

To use `limits.sql` with psql on your own copy of the shop, pass the passwords and database name as variables: `psql -v berlin_password=... -v london_password=... -v database=... -f limits.sql`.

Read the full guide: https://stacknoted.com/blog/postgres-row-level-security-ai-agents/
