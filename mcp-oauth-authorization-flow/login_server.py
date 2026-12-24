"""A tiny authorization server for local tests. It approves every request as Ana, so never deploy it."""
import base64
import hashlib
import secrets
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from starlette.applications import Starlette
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Route


class LoginServer:
    def __init__(self, url, advertise_pkce=True, bind_resource=True, issuer_in_callback=None):
        self.url, self.advertise_pkce, self.bind_resource = url, advertise_pkce, bind_resource
        self.issuer_in_callback = issuer_in_callback or url
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.public, self.codes = self.key.public_key(), {}
        self.app = Starlette(routes=[
            Route("/.well-known/oauth-authorization-server", self.metadata), Route("/register", self.register, methods=["POST"]),
            Route("/authorize", self.authorize), Route("/token", self.token, methods=["POST"])])

    def sign(self, audience, scope, seconds=300):
        now = int(time.time())
        return jwt.encode({"iss": self.url, "sub": "ana", "aud": audience, "scope": scope, "client_id": "support-agent", "iat": now, "exp": now + seconds}, self.key, "ES256")

    async def metadata(self, request):
        pkce = {"code_challenge_methods_supported": ["S256"]} if self.advertise_pkce else {}
        return JSONResponse({"issuer": self.url, "authorization_endpoint": f"{self.url}/authorize", "token_endpoint": f"{self.url}/token", "registration_endpoint": f"{self.url}/register",
                             "response_types_supported": ["code"], "grant_types_supported": ["authorization_code"], "token_endpoint_auth_methods_supported": ["none"],
                             "authorization_response_iss_parameter_supported": True, **pkce})

    async def register(self, request):
        return JSONResponse({**await request.json(), "client_id": "support-agent", "token_endpoint_auth_method": "none"}, 201)

    async def authorize(self, request):
        q = request.query_params
        code = secrets.token_urlsafe(16)
        self.codes[code] = dict(q)
        parts = {"code": code, "state": q["state"], "iss": self.issuer_in_callback}
        return RedirectResponse(q["redirect_uri"] + "?" + "&".join(f"{k}={v}" for k, v in parts.items()))

    async def token(self, request):
        form = await request.form()
        asked = self.codes.pop(form["code"], None)
        proof = base64.urlsafe_b64encode(hashlib.sha256(form.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
        if not asked or proof != asked["code_challenge"] or form["redirect_uri"] != asked["redirect_uri"]:
            return JSONResponse({"error": "invalid_grant"}, 400)
        audience = asked["resource"] if self.bind_resource else "https://some-other-api.example"
        return JSONResponse({"access_token": self.sign(audience, asked["scope"]), "token_type": "Bearer", "expires_in": 300, "scope": asked["scope"]})
