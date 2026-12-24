"""A small local token service. It copies the shape of OAuth token exchange (RFC 8693) without the HTTP parts."""
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

ISSUER = "https://login.shop.example"
AGENT = "spiffe://shop.example/refund-agent"
HELPER = "spiffe://shop.example/summary-helper"
ORDERS, REFUNDS = "https://orders.shop.example", "https://refunds.shop.example"


class Refused(Exception):
    pass


class Issuer:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.public = self.key.public_key()
        # The most each agent may ever hold, whoever is asking.
        self.agents = {AGENT: {"orders:read", "refunds:write"}, HELPER: {"orders:read"}}

    def sign(self, seconds, **claims):
        now = int(self.clock())
        return jwt.encode({"iss": ISSUER, "iat": now, "exp": now + seconds, **claims}, self.key, "ES256")

    def sign_in(self, user, audience, scope):
        """What a person gets after signing in to the app."""
        return self.sign(3600, sub=user, aud=audience, scope=scope)

    def workload(self, agent):
        """What the platform gives a running agent. Here it is simply handed over."""
        return self.sign(300, sub=agent, aud=ISSUER)

    def exchange(self, subject_token, actor_token, audience, scope):
        """Swap a person's token for a smaller one that names the agent."""
        actor = check(actor_token, self.public, ISSUER)["sub"]
        if actor not in self.agents:
            raise Refused("agent is not registered")
        subject = check(subject_token, self.public, actor)
        wanted = set(scope.split())
        if not wanted <= set(subject["scope"].split()) & self.agents[actor]:
            raise Refused("scope is wider than the person or the agent allows")
        act = {"sub": actor, **({"act": subject["act"]} if "act" in subject else {})}
        seconds = min(300, subject["exp"] - int(self.clock()))
        return self.sign(seconds, sub=subject["sub"], act=act, aud=audience, scope=scope)


def check(token, key, audience, scope=None):
    """What every service does before it reads the request."""
    try:
        claims = jwt.decode(token, key, algorithms=["ES256"], audience=audience, issuer=ISSUER, options={"require": ["exp", "sub", "aud"]})
    except jwt.InvalidTokenError as error:
        raise Refused(type(error).__name__) from None
    if scope and scope not in claims.get("scope", "").split():
        raise Refused(f"missing scope {scope}")
    return claims


class Service:
    """An API that serves one audience and logs who really asked."""

    def __init__(self, key, audience):
        self.key, self.audience, self.log = key, audience, []

    def call(self, token, action, scope):
        claims = check(token, self.key, self.audience, scope)
        who = claims["sub"] + (f" via {claims['act']['sub'].rsplit('/', 1)[1]}" if "act" in claims else "")
        self.log.append(f"{who}: {action}")
        return f"{action} done"
