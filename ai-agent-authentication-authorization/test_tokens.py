import base64
import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from agent import run
from compare import delegated, shared
from tokens import AGENT, HELPER, ISSUER, ORDERS, REFUNDS, Issuer, Refused, check


def test_shared_token_can_do_everything_ana_can():
    answers = shared()
    assert not any("REFUSED" in answer for answer in answers.values())
    assert answers["log entry"] == "ana: read 1042"


@pytest.mark.parametrize("step, answer", [
    ("read order 1042", "read 1042 done"), ("refund order 1042", "REFUSED: InvalidAudienceError"),
    ("order token, refund permission", "REFUSED: missing scope refunds:write"), ("helper reads", "read 1042 done"),
    ("helper asks to refund", "REFUSED: scope is wider than the person or the agent allows"),
    ("helper uses Ana's session", "REFUSED: InvalidAudienceError"), ("use it 10 minutes later", "REFUSED: ExpiredSignatureError"),
    ("new token after the agent is removed", "REFUSED: agent is not registered"), ("old token after the agent is removed", "read 1042 done"),
    ("log entries", "ana via refund-agent: read 1042; ana via summary-helper: read 1042")])
def test_delegated_token(step, answer):
    assert delegated()[step] == answer


def test_claims_name_the_person_and_the_whole_chain():
    issuer = Issuer()
    session = issuer.sign_in("ana", AGENT, "orders:read refunds:write")
    note = issuer.exchange(session, issuer.workload(AGENT), HELPER, "orders:read")
    child = check(issuer.exchange(note, issuer.workload(HELPER), ORDERS, "orders:read"), issuer.public, ORDERS)
    assert (child["sub"], child["scope"]) == ("ana", "orders:read")
    assert child["act"] == {"sub": HELPER, "act": {"sub": AGENT}}
    assert child["exp"] - child["iat"] <= 300


def test_person_without_a_permission_cannot_lend_it():
    issuer = Issuer()
    session = issuer.sign_in("ben", AGENT, "orders:read")
    with pytest.raises(Refused, match="wider"):
        issuer.exchange(session, issuer.workload(AGENT), REFUNDS, "refunds:write")


def test_child_never_outlives_the_sign_in():
    issuer = Issuer(lambda: time.time() - 3540)
    session = issuer.sign_in("ana", AGENT, "orders:read")
    issuer.clock = time.time
    claims = check(issuer.exchange(session, issuer.workload(AGENT), ORDERS, "orders:read"), issuer.public, ORDERS)
    assert claims["exp"] - claims["iat"] <= 60


def test_forged_and_unsigned_tokens_are_refused():
    issuer = Issuer()
    claims = {"iss": ISSUER, "sub": "ana", "aud": ORDERS, "scope": "orders:read", "exp": int(time.time()) + 60}
    part = lambda value: base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()
    for token in (jwt.encode(claims, ec.generate_private_key(ec.SECP256R1()), "ES256"), f"{part({'alg': 'none'})}.{part(claims)}."):
        with pytest.raises(Refused):
            check(token, issuer.public, ORDERS)


def test_the_model_never_sees_a_token():
    messages, session = run()
    assert session.orders.log == ["ana via refund-agent: read 1042"]
    assert "eyJ" not in str(messages)
