import duckdb
import pytest
from langchain.agents import create_agent
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from rdflib import RDFS

from models import SHOP, Context, Ontology, SemanticLayer
from shop import open_shop
from together import revenue_tool

NOVEMBER = "2026-11"
ADDED_UP = f'SELECT (SUM(?a) AS ?t) {{ ?p :paidFor/:month "{NOVEMBER}" ; :amount ?a }}'


@pytest.fixture(scope="module")
def shop():
    return open_shop()


@pytest.fixture(scope="module")
def layer(tmp_path_factory):
    return SemanticLayer(tmp_path_factory.mktemp("normal"))


def test_ontology_follows_the_chain_to_furniture(shop):
    ontology = Ontology(shop)
    assert ontology.orders_containing("Furniture") == [2, 5, 6]
    assert ontology.orders_containing("Seating") == [2, 5]
    assert ontology.orders_containing("Homeware") == [1, 3, 4]


def test_ontology_adds_up_payments_without_the_revenue_rule(shop):
    assert float(Ontology(shop).ask(ADDED_UP)[0][0]) == 100 + 200 + 80 + 50 + 999 == 1429


def test_ontology_gives_out_the_email(shop):
    assert Ontology(shop).ask("SELECT ?e { :order2 :placedBy/:email ?e }") == [("ben@example.com",)]


def test_semantic_layer_knows_the_rule_and_refuses_unknown_words(layer):
    assert layer.metric("revenue", NOVEMBER) == 269
    for word in ("furniture", "customer_email"):
        with pytest.raises(LookupError, match="does not match any of the available group-by-items"):
            layer.metric("revenue", NOVEMBER, group_by=word)


def test_late_file_only_the_context_notices(tmp_path):
    late = open_shop(late_feed=True)
    assert SemanticLayer(tmp_path, late_feed=True).metric("revenue", NOVEMBER) == 150
    assert float(Ontology(late).ask(ADDED_UP)[0][0]) == 1229
    assert Context(late).late_shops(NOVEMBER) == [("Berlin", "2026-11-14")]


def test_context_translates_words_and_keeps_limits(shop):
    context = Context(shop)
    assert context.term("Turnover")["use"] == "revenue" and context.term("gifts") is None
    assert not context.may_show("customer_email") and context.may_show("shop")
    assert context.late_shops(NOVEMBER) == []


def test_all_three_together(shop, layer):
    revenue = revenue_tool(Ontology(shop), layer, Context(shop))
    furniture = revenue.invoke({"month": NOVEMBER, "product_group": "furnishings"})
    assert (furniture["answer"], furniture["orders_with_this_product"]) == ("119.00 GBP", [2, 5, 6])
    assert revenue.invoke({"month": NOVEMBER, "product_group": "gifts"})["why"] == ["nobody has defined 'gifts'"]


def test_the_tool_stops_on_a_late_file_before_it_counts():
    late = open_shop(late_feed=True)
    reply = revenue_tool(Ontology(late), None, Context(late)).invoke({"month": NOVEMBER})
    assert reply == {"answer": None, "why": ["Berlin is only loaded through 2026-11-14"]}


def test_a_new_product_needs_one_line_and_is_silently_missed_without_it(tmp_path):
    layer = SemanticLayer(tmp_path)
    rows = """INSERT INTO orders VALUES (8,'London','gil@example.com','2026-11-22 10:00+00','paid','GBP',false);
              INSERT INTO order_items VALUES (8,'sofa'); INSERT INTO payments VALUES (18,8,300);"""
    con = open_shop()
    con.execute(rows)
    with duckdb.connect(str(tmp_path / "shop.duckdb")) as file:
        file.execute(rows)
    ontology = Ontology(con)
    assert ontology.orders_containing("Furniture") == [2, 5, 6]
    ontology.graph.add((SHOP.Sofa, RDFS.subClassOf, SHOP.Seating))
    assert ontology.orders_containing("Furniture") == [2, 5, 6, 8]
    assert layer.metric("revenue", NOVEMBER, ontology.orders_containing("Furniture")) == 419


def test_the_tool_works_inside_an_agent(shop, layer):
    class Scripted(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    model = Scripted(messages=iter([
        AIMessage("", tool_calls=[{"name": "revenue", "args": {"month": NOVEMBER, "product_group": "furniture"}, "id": "1"}]),
        AIMessage("Scripted closing message"),
    ]))
    agent = create_agent(model, [revenue_tool(Ontology(shop), layer, Context(shop))])
    result = agent.invoke({"messages": [{"role": "user", "content": "How much did we make from furniture orders in November?"}]})
    assert '"119.00 GBP"' in result["messages"][2].content
