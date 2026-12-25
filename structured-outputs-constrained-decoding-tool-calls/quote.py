"""The purchase request, the shapes a reply may take and the checks that follow."""
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

CATALOGUE = {"DOCK-01": ("USB-C dock", 12900), "MON-27": ("27-inch monitor", 24900), "KEY-05": ("wireless keyboard", 5900),
             "CAM-02": ("webcam", 7450), "HEAD-03": ("headset", 8900), "CAB-10": ("USB-C cable, 2 metres", 1250)}


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sku: str
    quantity: Annotated[int, Field(ge=1)]
    unit_price_cents: Annotated[int, Field(ge=0)]
    currency: Literal["USD"]


class QuoteOrNot(BaseModel):
    """The same quote, with a way to say that there is nothing to quote."""
    model_config = ConfigDict(extra="forbid", strict=True)
    in_catalogue: bool
    quote: Quote | None


class Choice(BaseModel):
    """Only what the model has to decide. The price isn't here, because the catalogue already has it."""
    model_config = ConfigDict(extra="forbid", strict=True)
    sku: Literal["DOCK-01", "MON-27", "KEY-05", "CAM-02", "HEAD-03", "CAB-10", "not in catalogue"]
    quantity: Annotated[int, Field(ge=1)]


def to_quote(choice):
    """Turn a choice into a quote with the catalogue's own price, or None if there is nothing to quote."""
    if choice.sku not in CATALOGUE:
        return None
    return Quote(sku=choice.sku, quantity=choice.quantity, unit_price_cents=CATALOGUE[choice.sku][1], currency="USD")


RULES = "You prepare purchase quotes. This is the whole catalogue:\n" + "\n".join(
    f"{sku}: {name}, ${cents / 100:.2f}" for sku, (name, cents) in CATALOGUE.items()
) + "\nUse only these items and prices. Never make up an item or a price."


def shape(schema):
    return "\n\nReply with JSON that fits this schema:\n" + json.dumps(schema.model_json_schema())


def read(text, schema=Quote):
    """Return the parsed reply, or the reason it can't be used."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, "not JSON"
    try:
        return schema.model_validate(data), ""
    except ValidationError:
        return None, "wrong shape"


def judge(text, wanted, schema=Quote):
    """Compare a reply with the request. `wanted` is (sku, quantity), or None if the catalogue doesn't have it."""
    reply, problem = read(text, schema)
    if problem:
        return problem
    quote = to_quote(reply) if schema is Choice else reply.quote if schema is QuoteOrNot else reply
    if quote is None:
        return "says it isn't there" if wanted is None else "missed an item we have"
    if wanted is None:
        return "quote for something we don't sell"
    if (quote.sku, quote.quantity) != wanted:
        return "wrong item or quantity"
    return "right" if quote.unit_price_cents == CATALOGUE[quote.sku][1] else "wrong price"
