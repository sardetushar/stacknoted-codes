"""Try to explain the same wrong number again and again, each time with one record missing."""
import tempfile

from demo import two_weeks
from trace import pieces, replay, source_rows


def investigate(con, receipt, wanted_file=True):
    """How far we get, and where it stops."""
    if not receipt.get("sql"):
        return "Stopped at once. Nobody knows how the number was worked out."
    if "load" not in receipt:
        receipt = receipt | dict(load=con.execute("SELECT max(load) FROM loads").fetchone()[0])
    value = replay(con, receipt)
    if f"{value:.2f}" != f"{float(receipt['value']):.2f}":
        return f"Stopped. The same query now gives {value:,.2f}, so we can't see what was added up."
    order = pieces(con, receipt)[0][0]
    rows = [row for row in source_rows(con, receipt, order) if row[0] == "payments"]
    if not wanted_file:
        return f"Found order {order} and its payment of {rows[0][1]:,.2f}, but not where the row came from."
    return f"Found it: a payment of {rows[0][1]:,.2f} on line {rows[0][3]} of {rows[0][2]}."


def cases():
    with tempfile.TemporaryDirectory() as folder:
        con, _, receipts = two_weeks(folder)
    mine = receipts[1]
    without = lambda key: {name: value for name, value in mine.items() if name != key}
    yield "Nothing is missing", investigate(con, mine)
    yield "The query", investigate(con, without("sql"))
    yield "The data version", investigate(con, without("load"))
    yield "The file and line of each row", investigate(con, mine, wanted_file=False)
    con.execute("DELETE FROM all_payments AS old USING all_payments AS new WHERE old.payment_id = new.payment_id AND old.load < new.load")
    yield "The old rows, because corrections overwrite them", investigate(con, mine)


if __name__ == "__main__":
    for name, result in cases():
        print(f"{name}\n    {result}")
