import sqlite3

def demo():
    with sqlite3.connect(":memory:") as db:
        db.executescript("""CREATE TABLE payments(id TEXT PRIMARY KEY, amount INTEGER); INSERT INTO payments VALUES ('a',60000),('b',40000); CREATE TABLE tags(payment_id TEXT, tag TEXT); INSERT INTO tags VALUES ('a','approved'),('a','approved'),('a','reviewed'),('b','approved');""")
        bad=db.execute("SELECT SUM(amount) FROM payments JOIN tags ON id=payment_id WHERE tag='approved'").fetchone()[0]
        correct=db.execute("SELECT SUM(amount) FROM payments WHERE EXISTS (SELECT 1 FROM tags WHERE payment_id=id AND tag='approved')").fetchone()[0]
        assert (bad,correct)==(160000,100000)
        return bad,correct
if __name__=='__main__': print('duplicate-join, semijoin:',demo())
