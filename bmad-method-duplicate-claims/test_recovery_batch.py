from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import closing
from threading import Barrier
from collections import Counter
import sqlite3
from claims import submit, initialize

def test_ten_retries_each_for_two_tenants(tmp_path):
    path=tmp_path/"claims.db"
    initialize(path)
    barrier=Barrier(20, timeout=10)
    def invoke(i):
        tenant="A" if i<10 else "B"
        barrier.wait()
        return tenant, submit(path,tenant,"retry-1","P-4",12500)
    with ThreadPoolExecutor(max_workers=20) as pool:
        receipts=list(pool.map(invoke,range(20)))
    created=Counter(tenant for tenant, receipt in receipts if receipt.created)
    assert created == {"A":1,"B":1}
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("select count(*) from claims").fetchone()[0] == 2
    print("20 concurrent attempts, 2 created, 18 existing receipts")
