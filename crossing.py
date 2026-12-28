#!/usr/bin/env python3
"""Two pretend servers that follow the docking contract, and a player who crosses between them.

It runs a first visit, the way home and a second visit, then tries what must be refused, and writes
every signed message to examples.json. Times, keys and codes are fixed. A P-384 signature is different each
time, so a token already in examples.json is kept while its contents are the same and its signature is good.
The keys are made from public text: never use them for anything else.

    python3 crossing.py            run, and write examples.json
    python3 crossing.py --check    run, and fail if examples.json or an example in contract.md differs

Needs Python 3.10 or later and the "cryptography" package.
"""
import base64, copy, hashlib, json, pathlib, re, sys, uuid
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature
from cryptography.hazmat.primitives.hashes import SHA384

HERE = pathlib.Path(__file__).resolve().parent
WORDS = (HERE / "words.txt").read_text().split()
ORDER = int("ffffffffffffffffffffffffffffffffffffffffffffffffc7634d81f4372ddf581a0db248b0a77aecec196accc52973", 16)   # of P-384
V, TYP, KINDS = "0.1", "docking+jwt", {"state", "ask", "drop", "landed", "linked", "arrived", "ended", "fetch"}
LIFE, SKEW, CODE_LIFE, WAIT, FETCH_AFTER = 60, 60, 120, 600, 3600
MAX_MESSAGE = 65536
now = 1798315200                      # 2026-12-26 20:00:00 UTC, moved on by hand
count = 0


def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def unb64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
def compact(o): return json.dumps(o, separators=(",", ":"), ensure_ascii=False).encode()


def seeded(what):
    global count
    count += 1
    return hashlib.sha256(f"docking example {what} {count}".encode()).digest()


def new_id(): return str(uuid.UUID(bytes=seeded("id")[:16], version=4))


def new_code():
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    n, out = int.from_bytes(seeded("code"), "big"), ""
    while len(out) < 32:
        n, r = divmod(n, 62)
        out += alphabet[r]
    return out


def thumbprint(jwk):                  # RFC 7638: these members, in this order, no spaces
    return b64(hashlib.sha256(compact({m: jwk[m] for m in ("crv", "kty", "x", "y")})).digest())


def six_words(jwk):                   # the first 66 bits of the thumbprint's bytes, 11 at a time
    bits = int.from_bytes(unb64(thumbprint(jwk)), "big") >> (256 - 66)
    return " ".join(WORDS[(bits >> (55 - 11 * i)) & 2047] for i in range(6))


def sign_bytes(key, data):            # ES384: r and s, 48 bytes each, one after the other
    r, s = decode_dss_signature(key.sign(data, ec.ECDSA(SHA384())))
    return r.to_bytes(48, "big") + s.to_bytes(48, "big")


def good_signature(jwk, signature, data):
    if len(signature) != 96: return False
    x, y = (int.from_bytes(unb64(jwk[m]), "big") for m in "xy")
    r, s = int.from_bytes(signature[:48], "big"), int.from_bytes(signature[48:], "big")
    try: ec.EllipticCurvePublicNumbers(x, y, ec.SECP384R1()).public_key().verify(encode_dss_signature(r, s), data, ec.ECDSA(SHA384()))
    except InvalidSignature: return False
    return True


class Refused(Exception):
    def __init__(self, code, say=""): super().__init__(code); self.code, self.say = code, say


class Silent(Exception): pass          # no answer, after trying again


class Server:
    def __init__(self, name, address, seed):
        self.name, self.address = name, address
        self.secret = int.from_bytes(hashlib.sha384(seed.encode()).digest(), "big") % (ORDER - 1) + 1
        self.key = ec.derive_private_key(self.secret, ec.SECP384R1())
        at = self.key.public_key().public_numbers()
        self.jwk = {"kty": "EC", "crv": "P-384", "x": b64(at.x.to_bytes(48, "big")), "y": b64(at.y.to_bytes(48, "big"))}
        self.kid = thumbprint(self.jwk)
        self.peers, self.seen = {}, {}
        self.people = {}              # number -> name, avatar, present
        self.links = {}               # (peer, their number) -> our number
        self.out, self.inn = {}, {}   # trips that left here, trips that came here
        self.files, self.shelf = {}, {}      # hash -> bytes, (our number, item) -> hash
        self.open, self.banned, self.silent = True, set(), False

    # --- signed messages
    def sign(self, kind, body, aud=None, re_=None, **change):
        p = {"v": V, "kind": kind, "iss": self.address}
        if aud: p["aud"] = aud
        p |= {"jti": new_id()}
        if re_: p["re"] = re_
        p |= {"iat": now, "exp": now + LIFE, "body": body}
        p |= change.pop("payload", {})
        h = {"alg": "ES384", "typ": TYP, "kid": self.kid} | change.pop("header", {})
        first = b64(compact(h)) + "." + b64(compact(p))
        return first + "." + b64(sign_bytes(self.key, first.encode()))

    def read(self, token, kinds, re_=None):
        if len(token) > MAX_MESSAGE: raise Refused("unreadable")
        try:
            h64, p64, s64 = token.split(".")
            h = json.loads(unb64(h64))
        except ValueError: raise Refused("unreadable")
        if h.get("alg") != "ES384" or h.get("typ") != TYP or "crit" in h: raise Refused("unreadable")
        peer = next((p for p in self.peers.values() if p["kid"] == h.get("kid")), None)
        if not peer or not peer["live"]: raise Refused("not_paired")
        if not good_signature(peer["key"], unb64(s64), f"{h64}.{p64}".encode()): raise Refused("unreadable")
        p = json.loads(unb64(p64))
        if not {"v", "kind", "iss", "jti", "iat", "exp", "body"} <= set(p): raise Refused("bad_body")
        if p["iss"] != peer["address"] or p.get("aud") != self.address: raise Refused("wrong_server")
        if p["v"] != V: raise Refused("version")
        if p["iat"] > now + SKEW or p["exp"] < now - SKEW or p["exp"] - p["iat"] > 120: raise Refused("time")
        if p["jti"] in self.seen: raise Refused("repeated")
        self.seen[p["jti"]] = p["exp"]
        if p["kind"] == "error" and re_ and p.get("re") == re_: raise Refused(p["body"]["code"])
        if p["kind"] not in kinds: raise Refused("unknown_kind")
        if re_ and p.get("re") != re_: raise Refused("wrong_answer")
        return p

    def card(self):
        return self.sign("card", {
            "name": self.name, "address": self.address, "key": self.jwk, "versions": [V],
            "messages": self.address + "/docking/messages", "landing": self.address + "/docking/arrive",
            "link": self.address + "/docking/link", "linked": self.address + "/docking/linked",
            "accepts": [{"kind": "avatar", "formats": ["vrm-1.0", "vrm-0.x"], "max_bytes": 52428800}]})

    def pair(self, other):            # stands for both owners reading out the words
        self.peers[other.address] = {"address": other.address, "kid": other.kid, "key": other.jwk, "live": True}

    def send(self, other, kind, body, label=None):
        if getattr(other, "silent", False): raise Silent()
        q = self.sign(kind, body, aud=other.address)
        a = other.receive(q)
        keep(label, self, q); keep(label and label + "-answer", other, a if isinstance(a, str) else None)
        if not isinstance(a, str): return a
        asked = json.loads(unb64(q.split(".")[1]))["jti"]
        return self.read(a, {"answer"}, re_=asked)["body"]

    def receive(self, token):         # POST to "messages"
        try:
            p = self.read(token, KINDS)
        except Refused as r:
            if r.code in ("unreadable", "not_paired"): raise   # nobody to sign an answer to: plain HTTP 400 or 403
            q = json.loads(unb64(token.split(".")[1]))
            return self.sign("error", {"code": r.code}, aud=q.get("iss"), re_=q.get("jti"))
        try:
            answer = getattr(self, "on_" + p["kind"])(p["iss"], p["body"])
            return answer if isinstance(answer, bytes) else self.sign("answer", answer, aud=p["iss"], re_=p["jti"])
        except Refused as r: code = r.code
        except (KeyError, TypeError, AttributeError): code = "bad_body"
        return self.sign("error", {"code": code}, aud=p["iss"], re_=p["jti"])

    # --- the server being entered
    def on_state(self, peer, b): return {"door": "open" if self.open else "closed"}

    def on_ask(self, peer, b):
        if not b["travellers"]: raise Refused("bad_body")
        if len(b["travellers"]) > 1: raise Refused("too_many")
        old = self.inn.get((peer, b["trip"]))
        if old:                        # asked again, because our answer was lost
            if old["ask"] != b: raise Refused("trip_differs")
            if old["state"] == "ended" or (old["state"] == "promised" and now > old["code_ends"]): raise Refused("unknown_trip")
            return old["answer"]
        t = b["travellers"][0]
        ours = self.links.get((peer, t["leaving_number"]))
        if ours != t.get("entering_number"):      # undone on one side: gone on both
            self.links = {k: n for k, n in self.links.items()
                          if k != (peer, t["leaving_number"]) and not (k[0] == peer and n == t.get("entering_number"))}
            ours = None
        back = self.out.get(b.get("returning"))
        homeward = bool(back and back["peer"] == peer and ours and back["number"] == ours and back["state"] == "arrived" and not back["home"])
        if ours in self.banned: return {"trip": b["trip"], "result": "no", "reason": "not_welcome"}
        if not self.open and not homeward: return {"trip": b["trip"], "result": "no", "reason": "closed"}
        things = []
        for c in t["things"]:
            why = None if c["kind"] == "avatar" else "kind"
            if not why and c["size"] > 52428800: why = "too_big"
            if not why and not all(c["terms"][k]["ok"] for k in ("wear", "change", "pass_on", "pass_on_changed")): why = "terms"
            if not why and ours and self.shelf.get((ours, c["item"]), c["hash"]) != c["hash"]: why = "item_differs"
            have = ours and self.has(ours, c["hash"])
            things.append({"item": c["item"]} | ({"answer": "no", "reason": why} if why else {"answer": "have" if have else "send"}))
        for x in self.inn.values():    # a new trip ends the one before it
            if x["peer"] == peer and x["number"] == t["leaving_number"] and x["state"] != "arrived": x["state"] = "ended"
        code = new_code()
        answer = {"trip": b["trip"], "result": "yes", "travellers": [{
            "leaving_number": t["leaving_number"], "code": code, "code_ends": now + CODE_LIFE, "wait": WAIT,
            "linked": bool(ours), "newcomers": "invite", "keeps_look": bool(ours and self.people[ours].get("look")), "things": things}]}
        self.inn[(peer, b["trip"])] = {"peer": peer, "trip": b["trip"], "ask": copy.deepcopy(b), "answer": answer, "code": code,
            "code_ends": now + CODE_LIFE, "ends": now + CODE_LIFE, "state": "promised", "number": t["leaving_number"], "ours": ours, "holder": None, "asked_link": None}
        return answer

    def has(self, person, file): return any(p == person and h == file for (p, _), h in self.shelf.items())

    def on_drop(self, peer, b):
        t = self.inn.get((peer, b["trip"]))
        if not t: raise Refused("unknown_trip")
        if t["state"] != "arrived": t["state"] = "ended"
        return {"trip": b["trip"], "reached": t["state"]}

    def land(self, other, browser, code, label=None):       # the landing page hands in the code
        t = next((t for t in self.inn.values() if t["code"] == code), None)
        if not t: return "entrance"
        if t["holder"]: return "landed" if browser.get(self.address, {}).get("arrival") == t["holder"] else "entrance"
        if t["state"] != "promised" or now > t["code_ends"] or not self.peers[t["peer"]]["live"]: return "entrance"
        t["holder"], t["state"], t["ends"] = new_code(), "landed", now + WAIT
        browser.setdefault(self.address, {})["arrival"] = t["holder"]
        return "entrance" if self.tell_landed(other, t, label) == "dropped" else "landed"

    def tell_landed(self, other, t, label=None):
        try: t["go"] = self.send(other, "landed", {"trip": t["trip"], "leaving_number": t["number"]}, label)["go"]
        except Silent: t["go"] = None
        if t["go"] == "dropped": t["state"] = "ended"
        return t["go"]

    def arrival(self, browser):
        held = browser.get(self.address, {}).get("arrival")
        t = next((t for t in self.inn.values() if held and t["holder"] == held and t["state"] == "landed" and self.peers[t["peer"]]["live"]), None)
        return t if t and now <= t["ends"] else None

    def ask_link(self, browser):       # the player, signed in here, has said "yes, that is me"
        t, me = self.arrival(browser), browser[self.address]["person"]
        taken = (t["peer"], t["number"]) in self.links or any(k[0] == t["peer"] and n == me for k, n in self.links.items())
        if taken: raise Refused("already_linked")
        q = self.sign("link", {"trip": t["trip"], "leaving_number": t["number"]}, aud=t["peer"])
        t["asked_link"], t["who"] = json.loads(unb64(q.split(".")[1]))["jti"], me
        return q

    def take_link(self, other, browser, token, label=None):
        p = self.read(token, {"link-answer"})
        t, b = self.arrival(browser), p["body"]
        if not t or not t["asked_link"] or p["re"] != t["asked_link"] or b["trip"] != t["trip"] or p["iss"] != t["peer"]: raise Refused("wrong_browser")
        t["asked_link"] = None
        if browser[self.address].get("person") != t["who"]: raise Refused("wrong_browser")
        if b["result"] != "yes": return False
        self.send(other, "linked", {"trip": t["trip"], "leaving_number": t["number"], "entering_number": t["who"]}, label)
        self.links[(t["peer"], t["number"])] = t["who"]
        t["ours"] = t["who"]
        return True

    def enter(self, other, browser, label=None):            # the inner door
        t, me = self.arrival(browser), browser[self.address].get("person")
        if not t or not me or me in self.banned: return "outside"
        if t["go"] != "on" and self.tell_landed(other, t) != "on":
            if t["state"] == "ended" or t["ours"] != me: return "outside"      # dropped, or new and to try later
            self.people[me]["present"] = True                 # known here: in, with nothing new
            return "in"
        self.people[me]["present"] = True
        if t["ours"] != me:                                  # goes in as an ordinary visitor
            t["state"] = "ended"
            self.send(other, "ended", {"trip": t["trip"], "leaving_number": t["number"], "reason": "visitor"})
            return "visitor"
        for c, a in zip(t["ask"]["travellers"][0]["things"], t["answer"]["travellers"][0]["things"]):
            if self.shelf.get((me, c["item"]), c["hash"]) != c["hash"]: continue   # keeps the one it has
            if a["answer"] == "send" and not self.has(me, c["hash"]):
                data = self.send(other, "fetch", {"trip": t["trip"], "leaving_number": t["number"], "hash": c["hash"]}, label and "fetch")
                if len(data) != c["size"] or "sha256:" + hashlib.sha256(data).hexdigest() != c["hash"]: continue   # the stand-in
                self.files[c["hash"]] = data
            if a["answer"] != "no":
                self.shelf[(me, c["item"])] = c["hash"]      # an item it had already stays one item
                self.people[me]["wears"] = c["hash"]
        t["state"] = "arrived"
        back = self.out.get(t["ask"].get("returning"))
        if back and back["number"] == me: back["home"] = True                         # that way home is used
        self.send(other, "arrived", {"trip": t["trip"], "leaving_number": t["number"], "keeps_look": False}, label)
        return "in"

    # --- the server being left
    def go(self, other, browser, things, returning=None, label=None, wear="brought"):
        me = browser[self.address]["person"]
        for old in self.out.values():
            if old["number"] == me and old["state"] in ("asked", "promised", "leaving", "landed"): old["state"] = "ended"
        trip = new_id()
        t = {"leaving_number": me, "name": self.people[me]["name"], "wear": wear, "things": things}
        theirs = next((k[1] for k, n in self.links.items() if k[0] == other.address and n == me), None)
        if theirs: t["entering_number"] = theirs
        body = {"trip": trip, "dock": "dock-1", "travellers": [t]} | ({"returning": returning} if returning else {})
        self.out[trip] = {"peer": other.address, "number": me, "state": "asked", "body": body, "linked": bool(theirs), "until": None, "link_ok": False, "home": False, "ends": now + CODE_LIFE}
        a = self.send(other, "ask", body, label)
        if a["result"] != "yes": self.out[trip]["state"] = "ended"; return trip, a
        self.out[trip].update(state="leaving", ends=a["travellers"][0]["code_ends"], wait=a["travellers"][0]["wait"], linked=a["travellers"][0]["linked"])
        if not a["travellers"][0]["linked"]:                  # undone over there: forget it here
            self.links = {k: n for k, n in self.links.items() if k[0] != other.address or n != me}
        return trip, a["travellers"][0]

    def mine(self, peer, b):
        t = self.out.get(b["trip"])
        if not t or t["peer"] != peer or t["number"] != b["leaving_number"]: raise Refused("unknown_trip")
        if t["state"] in ("leaving", "landed") and now > t["ends"] + SKEW: t["state"] = "ended"
        return t

    def on_landed(self, peer, b):
        t = self.mine(peer, b)
        if t["state"] == "leaving": t["ends"] = now + t["wait"]
        if t["state"] not in ("leaving", "landed"): return {"go": "dropped"}
        t["state"] = "landed"
        return {"go": "on"}

    def answer_link(self, browser, token):                   # the page at "link"
        p = self.read(token, {"link"})
        t = self.mine(p["iss"], p["body"])
        ok = t["state"] == "landed" and browser.get(self.address, {}).get("person") == t["number"]
        t["link_ok"] = t["link_ok"] or ok
        return self.sign("link-answer", {"trip": p["body"]["trip"], "result": "yes" if ok else "no"}, aud=p["iss"], re_=p["jti"])

    def on_linked(self, peer, b):
        t = self.mine(peer, b)
        if t["state"] == "ended": raise Refused("unknown_trip")
        if not t["link_ok"]: raise Refused("not_linked")
        if t.setdefault("linked_to", b["entering_number"]) != b["entering_number"]: raise Refused("already_linked")
        known = self.links.get((peer, b["entering_number"]))
        if known not in (None, t["number"]): raise Refused("already_linked")
        self.links[(peer, b["entering_number"])] = t["number"]
        t["linked"] = True
        return {"trip": b["trip"], "stored": True}

    def on_fetch(self, peer, b):
        t = self.mine(peer, b)
        if not t["linked"]: raise Refused("not_linked")
        if t["state"] == "ended" or (t["until"] and now > t["until"]): raise Refused("unknown_trip")
        if b["hash"] not in [c["hash"] for c in t["body"]["travellers"][0]["things"]]: raise Refused("not_packed")
        return self.files[b["hash"]]

    def on_arrived(self, peer, b):
        t = self.mine(peer, b)
        if t["state"] == "arrived": return {"trip": b["trip"], "removed": True}
        if t["state"] != "landed" or not t["linked"]: return {"trip": b["trip"], "removed": False}
        t["state"], t["until"] = "arrived", now + FETCH_AFTER
        self.people[t["number"]]["present"] = False
        return {"trip": b["trip"], "removed": True}

    def on_ended(self, peer, b):
        t = self.mine(peer, b)
        if t["state"] != "arrived": t["state"] = "ended"
        return {"trip": b["trip"], "reached": t["state"]}

    def comes_back(self, browser, other=None):               # back button, or our own address
        me = browser[self.address]["person"]
        for trip, t in self.out.items():
            if t["number"] == me and t["state"] in ("leaving", "landed"):
                t["state"] = "ended"
                if other: self.send(other, "drop", {"trip": trip})
        self.people[me]["present"] = True


examples, results = {}, []


def keep(label, by, token):
    if label and token and label not in examples:
        h, p, _ = token.split(".")
        examples[label] = {"signed_by": by.address, "header": json.loads(unb64(h)), "payload": json.loads(unb64(p)), "token": token}


def check(name, ok):
    results.append((name, bool(ok)))


def refused(name, code, do):
    try: got = do()
    except Refused as r: got = r.code
    else:
        if isinstance(got, str) and got.count(".") == 2:
            p = json.loads(unb64(got.split(".")[1])); got = p["body"].get("code") or p["body"]
    check(f"{name}: {code}" + ("" if got == code else f", got {got}"), got == code)


def world():
    a = Server("The Station", "https://station.example", "docking example station")
    b = Server("Starbase", "https://starbase.example", "docking example starbase")
    a.pair(b); b.pair(a)
    a.people = {"p-1041": {"name": "Alice", "present": True}, "p-1042": {"name": "Mallory", "present": True}}
    b.people = {"u7": {"name": "alice_b", "present": False}, "u8": {"name": "mal", "present": False}}
    for number, text in (("p-1041", b"stands in for a VRM file"), ("p-1042", b"stands in for another VRM file")):
        h = "sha256:" + hashlib.sha256(text).hexdigest()
        a.files[h] = text; a.shelf[(number, item_of(h))] = h; a.people[number]["avatar"] = h
    return a, b


def item_of(h): return str(uuid.UUID(bytes=hashlib.sha256(h.encode()).digest()[:16], version=4))


def avatar(a, number, **change):
    h = a.people[number]["avatar"]
    yes = {"ok": True, "says": "file"}
    return {"kind": "avatar", "item": item_of(h), "name": "Fox engineer",
            "hash": h, "size": len(a.files[h]), "format": "vrm-1.0", "turn": 0, "made_by": ["Alice"], "credit": None,
            "terms": {"wear": yes, "change": yes, "pass_on": {"ok": True, "says": "maker"}, "pass_on_changed": yes}, "from": None} | change


def signed_in(a=None, b=None):
    return {k: {"person": v} for k, v in ((A_, a), (B_, b)) if v}


A_, B_ = "https://station.example", "https://starbase.example"


def first_visit(a, b, browser, label=False):
    L = lambda s: s if label else None
    trip, t = a.go(b, browser, [avatar(a, browser[A_]["person"])], label=L("ask"))
    assert b.land(a, browser, t["code"], L("landed")) == "landed"
    q = b.ask_link(browser); keep(L("link"), b, q)
    r = a.answer_link(browser, q); keep(L("link-answer"), a, r)
    assert b.take_link(a, browser, r, L("linked"))
    return trip, t, b.enter(a, browser, L("arrived"))


def run():
    global now
    a, b = world()
    keep("card", a, a.card())
    alice = signed_in("p-1041", "u7")
    a.send(b, "state", {"dock": "dock-1"}, "state")
    trip, t, where = first_visit(a, b, alice, True)
    check("first visit: in, linked, avatar fetched, gone from the station",
          where == "in" and not a.people["p-1041"]["present"] and b.people["u7"]["wears"] == a.people["p-1041"]["avatar"])

    now += 1800
    b.files.setdefault(a.people["p-1041"]["avatar"], b"")
    a.open = False
    home, t2 = b.go(a, alice, [avatar(a, "p-1041")], returning=trip, label="ask-home")
    check("way home: no second link, file not sent again, let in though closed",
          t2.get("linked") and t2["things"][0]["answer"] == "have")
    a.land(b, alice, t2["code"])
    check("way home: standing in the station, gone from the other", a.enter(b, alice) == "in" and not b.people["u7"]["present"])
    check("and the avatar came home as the one item it was", len(a.shelf) == 2 and len(b.shelf) == 1)
    _, t2 = b.go(a, alice, [], returning=trip, label="ask-refused")
    check("the same way home does not open a closed door twice", t2.get("reason") == "closed")
    a.open = True
    again, t3 = a.go(b, alice, [avatar(a, "p-1041")], label="ask-again")
    check("second visit: known, nothing to send", t3["linked"] and t3["things"][0]["answer"] == "have" and "entering_number" in a.out[again]["body"]["travellers"][0])
    b.land(a, alice, t3["code"])
    check("second visit: straight in", b.enter(a, alice) == "in")

    # --- a message changed in one way each
    a, b = world()
    ok = lambda **c: a.sign("state", {"dock": "dock-1"}, aud=B_, **c)
    check("the unchanged message is taken", json.loads(unb64(b.receive(ok()).split(".")[1]))["kind"] == "answer")
    refused("another algorithm named", "unreadable", lambda: b.receive(ok(header={"alg": "none"})))
    refused("a record passed off as a message", "unreadable", lambda: b.receive(ok(header={"typ": "docking-record+jwt"})))
    good = ok(); h, p, s = good.split(".")
    forged = b64(compact(json.loads(unb64(p)) | {"body": {"dock": "dock-2"}}))
    refused("a changed body", "unreadable", lambda: b.receive(f"{h}.{forged}.{s}"))
    refused("meant for another server", "wrong_server", lambda: b.receive(ok(payload={"aud": "https://third.example"})))
    refused("sent in another's name", "wrong_server", lambda: b.receive(ok(payload={"iss": "https://third.example"})))
    refused("too old", "time", lambda: b.receive(ok(payload={"iat": now - 200, "exp": now - 140})))
    refused("from the future", "time", lambda: b.receive(ok(payload={"iat": now + 90, "exp": now + 150})))
    refused("good for too long", "time", lambda: b.receive(ok(payload={"exp": now + 121})))
    refused("another version", "version", lambda: b.receive(ok(payload={"v": "9.0"})))
    refused("an unknown kind", "unknown_kind", lambda: b.receive(ok(payload={"kind": "teleport"})))
    refused("the header names ES256", "unreadable", lambda: b.receive(ok(header={"alg": "ES256"})))
    cut = ok(); h, p, s = cut.split(".")
    der = b64(encode_dss_signature(int.from_bytes(unb64(s)[:48], "big"), int.from_bytes(unb64(s)[48:], "big")))
    refused("a signature in DER form", "unreadable", lambda: b.receive(f"{h}.{p}.{der}"))
    refused("nobody travelling", "bad_body", lambda: b.receive(a.sign("ask", {"trip": new_id(), "travellers": []}, aud=B_)))
    refused("a body with a field missing", "bad_body", lambda: b.receive(a.sign("ask", {"trip": new_id()}, aud=B_)))
    refused("a link's token sent to the messages address", "unknown_kind", lambda: b.receive(a.sign("link", {}, aud=B_)))
    check("a field it does not know is ignored", json.loads(unb64(b.receive(a.sign("state", {"shields": "up"}, aud=B_)).split(".")[1]))["kind"] == "answer")
    twice = ok(); b.receive(twice); keep("error", b, b.receive(twice))
    refused("the same message twice", "repeated", lambda: b.receive(twice))
    b.peers[A_]["live"] = False
    refused("after the pairing ended", "not_paired", lambda: b.receive(ok()))

    # --- asking
    a, b = world(); alice = signed_in("p-1041", "u7")
    trip, t = a.go(b, alice, [avatar(a, "p-1041")])
    body = a.out[trip]["body"]
    check("asked again: the same code and one place", a.send(b, "ask", body)["travellers"][0]["code"] == t["code"] and len(b.inn) == 1)
    refused("the same trip with other luggage", "trip_differs", lambda: b.receive(a.sign("ask", body | {"dock": "dock-9"}, aud=B_)))
    shut = avatar(a, "p-1041"); shut["terms"] = shut["terms"] | {"change": {"ok": False, "says": "file"}}
    _, t = a.go(b, alice, [shut]); check("an avatar that may not be changed: named, and the player may still go", t["things"][0] == {"item": shut["item"], "answer": "no", "reason": "terms"} and t["code"])
    _, t = a.go(b, alice, [avatar(a, "p-1041", kind="plushie")]); check("a kind it does not know", t["things"][0]["reason"] == "kind")
    b.open = False; _, t = a.go(b, alice, []); check("closed to somebody on their way out", t.get("reason") == "closed")

    # --- codes, tabs and late messages
    a, b = world(); alice, other = signed_in("p-1041", "u7"), signed_in("p-1042", "u8")
    _, t = a.go(b, alice, [avatar(a, "p-1041")])
    check("a code nobody gave", b.land(a, alice, "A" * 32) == "entrance")
    b.land(a, alice, t["code"])
    check("the page loaded again in the same browser", b.land(a, alice, t["code"]) == "landed")
    check("a used code in another browser", b.land(a, other, t["code"]) == "entrance")
    a, b = world(); alice = signed_in("p-1041", "u7"); _, t = a.go(b, alice, []); now += CODE_LIFE + 1
    check("a code that has run out", b.land(a, alice, t["code"]) == "entrance")
    a, b = world(); alice = signed_in("p-1041", "u7"); _, t = a.go(b, alice, []); a.comes_back(alice)
    check("came back before landing: dropped", b.land(a, alice, t["code"]) == "entrance" and a.people["p-1041"]["present"])
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, []); b.land(a, alice, t["code"]); a.comes_back(alice)
    late = a.receive(b.sign("arrived", {"trip": trip, "leaving_number": "p-1041", "keeps_look": False}, aud=A_))
    check("a late arrival removes nobody who came back", json.loads(unb64(late.split(".")[1]))["body"]["removed"] is False and a.people["p-1041"]["present"])
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, []); b.land(a, alice, t["code"])
    bare = a.receive(b.sign("arrived", {"trip": trip, "leaving_number": "p-1041", "keeps_look": False}, aud=A_))
    check("arrived for somebody never linked removes nobody", json.loads(unb64(bare.split(".")[1]))["body"]["removed"] is False and a.people["p-1041"]["present"])
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, []); a.comes_back(alice, b)
    refused("asking again about a trip that was dropped", "unknown_trip", lambda: b.receive(a.sign("ask", a.out[trip]["body"], aud=B_)))
    check("and its code is dead", b.land(a, alice, t["code"]) == "entrance")
    a, b = world(); alice = signed_in("p-1041", "u7"); _, t = a.go(b, alice, []); b.peers[A_]["live"] = False
    check("the pairing ended while they were on the way", b.land(a, alice, t["code"]) == "entrance")
    a, b = world(); alice = signed_in("p-1041", "u7"); _, t = a.go(b, alice, []); a.silent = True
    check("the station silent, a new traveller: try later", b.land(a, alice, t["code"]) == "landed" and b.enter(a, alice) == "outside")
    a.silent = False
    check("and it speaks again: in as a visitor", b.enter(a, alice) == "visitor")
    first_visit(a, b, alice); a.comes_back(alice); _, t = a.go(b, alice, []); a.silent = True; b.land(a, alice, t["code"])
    check("the station silent, a known traveller: in", b.enter(a, alice) == "in")
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, [])
    early = a.receive(b.sign("arrived", {"trip": trip, "leaving_number": "p-1041", "keeps_look": False}, aud=A_))
    check("arrived before landing removes nobody", json.loads(unb64(early.split(".")[1]))["body"]["removed"] is False and a.people["p-1041"]["present"])
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, []); b.land(a, alice, t["code"]); now += WAIT + 1
    check("too long at the sign-in", b.enter(a, alice) == "outside")
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, []); b.land(a, alice, t["code"])
    b.take_link(a, alice, a.answer_link(alice, b.ask_link(alice))); now += WAIT + SKEW + 1
    late = a.receive(b.sign("arrived", {"trip": trip, "leaving_number": "p-1041", "keeps_look": False}, aud=A_))
    check("arrived after the wait is over removes nobody", json.loads(unb64(late.split(".")[1]))["body"]["removed"] is False)

    # --- things
    a, b = world(); alice = signed_in("p-1041", "u7"); first_visit(a, b, alice); a.comes_back(alice)
    twin = avatar(a, "p-1041", item=item_of("a second one")); _, t = a.go(b, alice, [twin])
    b.land(a, alice, t["code"]); b.enter(a, alice)
    check("a second item of the same shape: two items, and the file not sent again", t["things"][0]["answer"] == "have" and len(b.shelf) == 2 and len(b.files) == 1)
    a.comes_back(alice); _, t = a.go(b, alice, [avatar(a, "p-1041") | {"hash": "sha256:" + "0" * 64}])
    check("another file under an item it has", t["things"][0]["reason"] == "item_differs")

    # --- somebody else's link
    fetch = lambda a, b, trip, n="p-1041": a.receive(b.sign("fetch", {"trip": trip, "leaving_number": n, "hash": a.people[n]["avatar"]}, aud=A_))
    a, b = world(); alice, mal = signed_in("p-1041", "u7"), signed_in("p-1042", "u8")
    trip, t = a.go(b, alice, [avatar(a, "p-1041")]); b.land(a, mal, t["code"])
    q = b.ask_link(mal); r = a.answer_link(mal, q)
    check("Alice's address opened by Mallory: the station says no", b.take_link(a, mal, r) is False and not b.links)
    check("and Mallory goes in as an ordinary visitor", b.enter(a, mal) == "visitor" and "wears" not in b.people["u8"])
    refused("and no file is handed over", "not_linked", lambda: fetch(a, b, trip))
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, [avatar(a, "p-1041")]); b.land(a, alice, t["code"])
    refused("a server that claims a link the player never confirmed", "not_linked", lambda: a.receive(b.sign("linked", {"trip": trip, "leaving_number": "p-1041", "entering_number": "u8"}, aud=A_)))
    a, b = world(); alice, mal = signed_in("p-1041", "u7"), signed_in("p-1042", "u8")
    trip, t = a.go(b, alice, [avatar(a, "p-1041")]); b.land(a, mal, t["code"])
    q = b.ask_link(mal); r = a.answer_link(alice, q)
    refused("Mallory has Alice finish the link: her browser holds no arrival", "wrong_browser", lambda: b.take_link(a, alice, r))
    refused("and Mallory cannot use that answer afterwards", "repeated", lambda: b.take_link(a, mal, r))
    check("and neither server stores it", not a.links and not b.links)
    refused("and no file is handed over", "not_linked", lambda: fetch(a, b, trip))
    a, b = world(); alice = signed_in("p-1041", "u7"); trip, t = a.go(b, alice, [avatar(a, "p-1041")]); b.land(a, alice, t["code"])
    q = b.ask_link(alice); r = a.answer_link(alice, q); b.take_link(a, alice, r)
    refused("a link's answer shown twice", "repeated", lambda: b.take_link(a, alice, r))
    refused("a second account for a trip that has one", "already_linked", lambda: a.receive(b.sign("linked", {"trip": trip, "leaving_number": "p-1041", "entering_number": "u8"}, aud=A_)))
    refused("a file that was not packed", "not_packed", lambda: a.receive(b.sign("fetch", {"trip": trip, "leaving_number": "p-1041", "hash": a.people["p-1042"]["avatar"]}, aud=A_)))
    b.enter(a, alice); now += FETCH_AFTER + 1
    refused("a file more than an hour after arriving", "unknown_trip", lambda: fetch(a, b, trip))
    b.links.clear(); a.comes_back(alice); _, t = a.go(b, alice, [avatar(a, "p-1041")])
    check("a link undone at B is gone from A at the next ask", t["linked"] is False and not a.links)
    b.links[(A_, "p-1041")] = "u7"; _, t = a.go(b, alice, [avatar(a, "p-1041")])
    check("a link undone at A is gone from B at the next ask", t["linked"] is False and not b.links)
    b.banned.add("u7"); b.links[(A_, "p-1041")] = "u7"; a.links[(B_, "u7")] = "p-1041"; _, t = a.go(b, alice, [])
    check("somebody banned", t.get("reason") == "not_welcome")

    a, b = world(); alice, tablet = signed_in("p-1041", "u7"), signed_in("p-1041", "u7")
    _, t = a.go(b, alice, []); b.land(a, alice, t["code"]); r = a.answer_link(alice, b.ask_link(alice))
    refused("a link's answer in another browser of the same person", "wrong_browser", lambda: b.take_link(a, tablet, r))

    # --- pairing
    c = Server("The Station", A_, "docking example impostor")
    check("the same address with another key has other words", six_words(c.jwk) != six_words(a.jwk))
    refused("and is not taken for the first", "not_paired", lambda: b.receive(c.sign("state", {}, aud=B_)))
    return a, b


a, b = run()
bad = [n for n, ok in results if not ok]
for n, ok in results: print("ok  " if ok else "FAIL", n)
print(f"{len(results) - len(bad)} of {len(results)} as the contract says")
path, doc = HERE / "examples.json", HERE / "contract.md"
kept = json.loads(path.read_text())["messages"] if path.exists() else {}
for label, m in examples.items():
    k, jwk = kept.get(label), next(s.jwk for s in (a, b) if s.address == m["signed_by"])
    first, _, signature = k["token"].rpartition(".") if k else ("", "", "")
    if first == m["token"].rpartition(".")[0] and good_signature(jwk, unb64(signature), first.encode()): m["token"] = k["token"]
out = json.dumps({"contract": V, "note": "Made by crossing.py. The keys are made from public text and are for testing only.",
    "servers": [{"name": s.name, "address": s.address, "key": s.jwk, "private": b64(s.secret.to_bytes(48, "big")), "kid": s.kid, "words": six_words(s.jwk)}
                for s in (a, b)],
    "messages": examples}, indent=2, ensure_ascii=False) + "\n"
if "--check" in sys.argv:
    if not path.exists() or path.read_text() != out: bad.append("examples.json"); print("FAIL examples.json differs")
else: path.write_text(out)
if doc.exists():
    def fill(m):
        return f"<!-- example: {m[1]} -->\n```json\n" + json.dumps(examples[m[1]]["payload"], indent=2, ensure_ascii=False) + "\n```"
    old = doc.read_text(); new = re.sub(r"<!-- example: ([a-z-]+) -->\n```json\n.*?```", fill, old, flags=re.S)
    if new != old:
        if "--check" in sys.argv: bad.append("contract.md"); print("FAIL an example in contract.md differs")
        else: doc.write_text(new)
sys.exit(bool(bad))
