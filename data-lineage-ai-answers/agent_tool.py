"""The tool the agent calls. The number it gets back carries the receipt's id, and the app keeps the whole receipt."""
from langchain.tools import tool

from receipt import answer


def sales_tool(con, question, load, asked, receipts):
    @tool(response_format="content_and_artifact")
    def run_sql(sql: str):
        """Run one SELECT that returns a single number from orders, payments, refunds and fx."""
        receipt = answer(con, question, sql, load, asked, receipts)
        return f"{receipt['value']} (answer {receipt['id']})", receipt

    return run_sql
