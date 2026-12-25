"""Ask each model the same questions on its own and print exactly what comes back."""
import tempfile

from models import Context, Ontology, SemanticLayer
from shop import open_shop

NOVEMBER = "2026-11"


def refusal(call):
    try:
        return str(call())
    except LookupError as error:
        return f"ERROR: {error}"


def answers():
    normal, late = open_shop(), open_shop(late_feed=True)
    ontology, context = Ontology(normal), Context(normal)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as a, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as b:
        layer, late_layer = SemanticLayer(a), SemanticLayer(b, late_feed=True)
        added_up = ontology.ask(f'SELECT (SUM(?amount) AS ?total) {{ ?payment :paidFor/:month "{NOVEMBER}" ; :amount ?amount }}')[0][0]
        revenue = context.term("sales")
        yield "What was our revenue in November?", {
            "ontology": f"{added_up} (every payment added up)",
            "semantic layer": str(layer.metric("revenue", NOVEMBER)),
            "context": f"no number. 'sales' means {revenue['use']}, in the {revenue['look_in']}, owned by {revenue['owner']}"}
        yield "Which orders included furniture?", {
            "ontology": f"orders {ontology.orders_containing('Furniture')}",
            "semantic layer": refusal(lambda: layer.metric("revenue", NOVEMBER, group_by="furniture")),
            "context": f"no orders. 'furniture' is in the {context.term('furniture')['look_in']}"}
        yield "Who placed order 2?", {
            "ontology": ontology.ask("SELECT ?email { :order2 :placedBy/:email ?email }")[0][0],
            "semantic layer": refusal(lambda: layer.metric("revenue", NOVEMBER, group_by="customer_email")),
            "context": "allowed" if context.may_show("customer_email") else "refused: customer_email is never shown"}
        yield "Berlin's file is late. What was our revenue in November?", {
            "ontology": f"{Ontology(late).ask(f'SELECT (SUM(?a) AS ?t) {{ ?p :paidFor/:month "{NOVEMBER}" ; :amount ?a }}')[0][0]} (no warning)",
            "semantic layer": f"{late_layer.metric('revenue', NOVEMBER)} (no warning)",
            "context": "; ".join(f"{shop} is loaded through {day}" for shop, day in Context(late).late_shops(NOVEMBER))}


if __name__ == "__main__":
    for question, replies in answers():
        print(question)
        for model, reply in replies.items():
            print(f"  {model:<15} {reply}")
        print()
