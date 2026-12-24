import pytest

from run_flow import scenarios


@pytest.fixture(scope="module")
def result():
    return scenarios()


@pytest.mark.parametrize("step, answer", [
    ("sign in and read", "ticket 7 is open"), ("no token", 401), ("expired token", 401), ("token for another API", 401),
    ("token without the required scope", 403), ("bad token through the SDK", "AuthorizationRequiredError: token_rejected"),
    ("token for another API, audience check off", "ticket 7 is open"), ("login server ignores resource", "OAuthError: new_token_rejected"),
    ("server advertises localhost, client uses 127.0.0.1", "OAuthError: resource_mismatch"),
    ("login server does not advertise PKCE", "OAuthError: pkce_not_advertised"), ("callback names another issuer", "AuthorizationFailedError: iss_mismatch"),
    ("mislabelled tool with write scope", "tidied, ticket is now closed")])
def test_outcome(result, step, answer):
    assert result[step] == answer


def test_write_scope_is_checked_inside_the_tool(result):
    assert "needs the tickets:write scope" in result["close without the scope"]
    assert result["mislabelled tool with read scope"].endswith("Ticket is still open.")


def test_sign_in_order(result):
    assert [(name, path.split("/")[-1], status) for name, _, path, status in result["_trace"]][:7] == [
        ("tickets", "mcp", 401), ("tickets", "mcp", 200), ("login", "oauth-authorization-server", 200), ("login", "register", 201),
        ("login", "authorize", 307), ("login", "token", 200), ("tickets", "mcp", 200)]


def test_browser_carries_a_challenge_and_the_resource_but_no_secret(result):
    asked = result["_asked"]
    assert asked["code_challenge_method"] == "S256" and asked["resource"].endswith("/mcp")
    assert "code_verifier" not in asked and "client_secret" not in asked
