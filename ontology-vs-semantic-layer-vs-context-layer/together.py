"""One agent tool that uses all three: context decides whether to answer, the ontology finds the orders, the semantic layer counts."""
import json
import tempfile

from langchain.tools import tool

from models import Context, Ontology, SemanticLayer
from shop import open_shop


def revenue_tool(ontology, layer, context):
    @tool
    def revenue(month: str, product_group: str = "") -> dict:
        """Revenue in pounds for one month, written YYYY-MM. Add a product group, such as furniture, to count only orders that contain it."""
        late = context.late_shops(month)
        if late:
            return {"answer": None, "why": [f"{shop} is only loaded through {day}" for shop, day in late]}

        orders = None
        if product_group:
            term = context.term(product_group)
            if term is None or term["look_in"] != "ontology":
                return {"answer": None, "why": [f"nobody has defined '{product_group}'"]}
            orders = ontology.orders_containing(term["use"])

        value = layer.metric("revenue", month, orders)
        return {"answer": f"{value or 0:.2f} GBP", "month": month, "orders_with_this_product": orders,
                "metric": "revenue", "owner": context.term("revenue")["owner"]}

    return revenue


if __name__ == "__main__":
    con = open_shop()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        revenue = revenue_tool(Ontology(con), SemanticLayer(work), Context(con))
        for request in ({"month": "2026-11"}, {"month": "2026-11", "product_group": "furnishings"}, {"month": "2026-11", "product_group": "gifts"}):
            print(json.dumps(request), "->", json.dumps(revenue.invoke(request), indent=2), sep="\n", end="\n\n")
