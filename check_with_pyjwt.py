#!/usr/bin/env python3
"""Reads examples.json with PyJWT, a library that crossing.py does not use.

Every example has to be taken, and has to be refused once a letter of its contents or its signature is changed.

    python3 check_with_pyjwt.py [examples.json]
"""
import base64, hashlib, json, pathlib, sys
import jwt
from jwt.algorithms import ECAlgorithm

path = sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent / "examples.json"
data = json.loads(pathlib.Path(path).read_text())
servers = {s["address"]: s for s in data["servers"]}


def thumbprint(key):
    members = json.dumps({m: key[m] for m in ("crv", "kty", "x", "y")}, separators=(",", ":"))
    return base64.urlsafe_b64encode(hashlib.sha256(members.encode()).digest()).rstrip(b"=").decode()


def read(token, key):                 # the examples are old, so their times are left out
    return jwt.decode(token, key, algorithms=["ES384"], options={"verify_exp": False, "verify_iat": False, "verify_aud": False})


def changed(token, i):
    return token[:i] + ("B" if token[i] == "A" else "A") + token[i + 1:]


bad, taken, refused = [], 0, 0
for s in servers.values():
    if thumbprint(s["key"]) != s["kid"]: bad.append(f"{s['name']}: the thumbprint differs")
    try: fits = ECAlgorithm.from_jwk(json.dumps(s["key"] | {"d": s["private"]})).public_key().public_numbers() == ECAlgorithm.from_jwk(json.dumps(s["key"])).public_numbers()
    except (ValueError, jwt.InvalidKeyError): fits = False
    if not fits: bad.append(f"{s['name']}: the two halves of the key do not fit")
for name, m in data["messages"].items():
    token, key = m["token"], ECAlgorithm.from_jwk(json.dumps(servers[m["signed_by"]]["key"]))
    try:
        if read(token, key) != m["payload"] or jwt.get_unverified_header(token) != m["header"]: bad.append(f"{name}: says something else")
        else: taken += 1
    except jwt.InvalidTokenError as e: bad.append(f"{name}: refused, {e}")
    for i in (token.index(".") + 40, len(token) - 40):
        try: read(changed(token, i), key); bad.append(f"{name}: taken though changed")
        except jwt.InvalidTokenError: refused += 1
for b in bad: print("FAIL", b)
print(f"PyJWT {jwt.__version__} takes {taken} of {len(data['messages'])} examples and refuses {refused} of {2 * len(data['messages'])} changed ones")
sys.exit(bool(bad))
