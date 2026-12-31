# Docking contract

**Version 0.1, a draft for comment, 2026-12-26.** Nothing here is fixed yet, and no real server speaks it so far. If a part is awkward for your world, please say so.

This is how two friends' servers pass a player between them. The player walks into an airlock in one world and out of an airlock, a transporter or whatever you like in the other, wearing their own VRM avatar, and
can come back. Each server keeps its own accounts, its own rules and its own way of looking.

It is for a handful of servers whose owners know each other. It is not a public network, and there is no server in the middle.

**A** is the server being left. **B** is the server being entered. On the way home they swap, so every server ends up playing both.

## What to read first

1. *How a crossing goes* and *What has to stay true*, below. Two minutes.
2. *Build it in this order*. You can stop after any step and have something that works.
3. *Questions for you*, at the end. The answers will change this document.

Beside this document are `crossing.py`, two small pretend servers that follow it, `examples.json`, every message below as it was really signed, and `words.txt`, the word list for pairing.

## How a crossing goes

1. The player presses *go* at A's airlock. **A asks B:** this traveller, with this luggage?
2. **B says yes,** holds a place, and gives a code. It also says which things it will take.
3. A sends the browser to B's page, with the code in the address.
4. B's page hands the code in. **B tells A: landed.** A says *go on*.
5. The player is signed in at B, by B's own cookie or B's own sign-in page.
6. **The first time only,** the browser goes to A and straight back, to prove that it is the same person. This is *the link*.
7. B fetches the avatar from A, if it does not have it.
8. The player stands in B's world. **B tells A: arrived.** Only now does A remove them.

## What has to stay true

1. **Each server decides for itself** who comes in, what may be brought, and how an arrival looks.
2. **There is a way back.** Every page that B shows before the player is in has a plain link to A.
3. **A code signs nobody in,** and neither does the other server's word. The player's own sign-in at B says who they are.
4. **Things go only to the person who brought them.** B gets no file until it is certain whose it is.
5. **Things are data.** No program travels. Treat every file as hostile until you have checked it.
6. **Things travel as copies.** Nothing disappears from A's shelves because it went to B.
7. **What B does not take, it names,** and the player can still go without it.

## Build it in this order

| Step | You can then | You need |
|---|---|---|
| 1. A plain door | Have a link in another world that opens yours | A web page that can be reached |
| 2. Pairing | See each other's server and whether its door is open | A key, the card, the messages address, *state* |
| 3. Receive a visitor | Let somebody walk in from another world and stand in yours, in any body you give them | Accounts, *ask*, the landing page, *landed*, *ended* |
| 4. Receive an avatar | Show them as themselves, and know them next time | The link, *fetch*, *arrived*, a VRM loader, limits and checks |
| 5. Send a player | Let them go home through your airlock, and let your own people visit other worlds | *ask* and the rest from the other side |

At step 3 your card says `"accepts": []`. Everybody comes in as an ordinary visitor without luggage, you send *ended* with the reason `visitor`, and the plain link takes them home. That is a proper version of this contract and not a broken one.

Your world itself must be able to do two things that no helper program can do for it: say **when a player is really standing in it**, and, for step 4, **change what a player wears**.

## Pairing two servers

Each server has one signing key on the curve **P-384**, and a **card** at a fixed address:

`GET https://your-server/.well-known/docking`

The answer is a signed token like every other, made fresh for each request. Inside it:

<!-- example: card -->
```json
{
  "v": "0.1",
  "kind": "card",
  "iss": "https://station.example",
  "jti": "c2933bb1-d43a-472c-961f-8b202c468a97",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "name": "The Station",
    "address": "https://station.example",
    "key": {
      "kty": "EC",
      "crv": "P-384",
      "x": "n2OakxN018gzhzIVASqEUVWKB2uEnYjwHmvXkYj9iiteczD8Hiz-ro7o3ysQkadM",
      "y": "LqsoWKQCmTSJK0s751BztcP3vK5qMEcOHiqMCEhryvFbId5utjJh3Sh91lrgWsqP"
    },
    "versions": [
      "0.1"
    ],
    "messages": "https://station.example/docking/messages",
    "landing": "https://station.example/docking/arrive",
    "link": "https://station.example/docking/link",
    "linked": "https://station.example/docking/linked",
    "accepts": [
      {
        "kind": "avatar",
        "formats": [
          "vrm-1.0",
          "vrm-0.x"
        ],
        "max_bytes": 52428800
      }
    ]
  }
}
```

| Field in the card | Means |
|---|---|
| `name` | What players see |
| `address` | Your server's origin: `https`, a host, and no path. It must be what the owner typed, and the same as `iss`. The four addresses below must have the **same origin,** which is more than starting with the same letters |
| `key` | The public key, as a JWK. `x` and `y` are 48 bytes each, with any leading zeros kept |
| `versions` | The contract versions you speak |
| `messages` | Where the other server POSTs its messages |
| `landing` | Your page where a player arrives |
| `link`, `linked` | Your two addresses for the link: where a browser is sent to prove who it is, and where it comes back with the answer |
| `accepts` | The kinds of thing you take, in which formats and up to what size |

It is signed like a message (next section), with `kind` `card` and no `aud`. Before pairing it can be checked only against the key it carries, which proves nothing by itself. **The owners make it certain:**

1. Each owner types the other's address into their own server, which fetches the card.
2. Each server shows **six words for each of the two keys.**
3. On a call, each owner reads out the six words for **their own** server. The other checks them against their screen, and confirms.
4. Until an owner has confirmed, their server answers every message with *not paired*. The card is open to anybody.

**The six words:** take the RFC 7638 thumbprint of the key (SHA-256 over `crv`, `kty`, `x` and `y`, as bytes). Its first 66 bits, 11 at a time, are six numbers from 0 to 2047. Each is a line in `words.txt`, counting from 0. The list is the English one of BIP-39.

From then on use the address, the key and the four page addresses **as they were when you confirmed.** `name`, `versions` and `accepts` may change, so fetch the card again now and then. Anything else means pairing again. A key is replaced by pairing again too, never by a message.

Either owner can end a pairing at any moment. Codes, held places and fetches stop at once.

## Messages

Each message is a **JWT signed with ES384** (a compact JWS: ECDSA on P-384 with SHA-384), sent as the body of a POST to `messages`, with `Content-Type: application/jwt`. The answer is another one. A JWT library can do this. Do not write the signing yourself.

**Header:** `{"alg": "ES384", "typ": "docking+jwt", "kid": "<thumbprint of the key>"}`. The signature is `r` and `s`, 48 bytes each, one after the other. JWT libraries do this for you.
General cryptography libraries often give the DER form instead, which is refused here.

**Payload:**

| Field | Means |
|---|---|
| `v` | The contract version, `"0.1"` |
| `kind` | At `messages`: `state`, `ask`, `drop`, `landed`, `linked`, `arrived`, `ended`, `fetch`. In answers: `answer` or `error`. Elsewhere: `card`, and `link` and `link-answer`, which are taken only at the `link` and `linked` addresses |
| `iss`, `aud` | Sender's and receiver's address |
| `jti` | This message's own number, a new UUID each time |
| `re` | In an answer: the `jti` it answers |
| `iat`, `exp` | Sent, and good until, in seconds since 1970. At most 120 seconds apart |
| `body` | The rest |

**Check every message in this order,** and stop at the first that fails:

1. No longer than 64 KB, and in three parts.
2. `alg` is `ES384` and nothing else, `typ` is `docking+jwt`, and there is no `crit`.
3. `kid` is a key you have paired with, and the pairing has not ended.
4. The signature fits that key. **Never use a key or an address that the message itself brings.**
5. `iss` is that pairing's address, and `aud` is yours.
6. `v` is a version you speak.
7. The time is right, allowing a minute either way.
8. You have not seen this `jti`. Remember each until a minute after its `exp`.
9. You know the `kind`, and it belongs at this address. Ignore fields you do not know. Anything that may not be ignored will come with a new version.

If 1 to 4 fails you do not know who is asking, so answer with a bare HTTP 400 (or 403 for *not paired*). After that, answer with a signed `error`, still HTTP 200:

<!-- example: error -->
```json
{
  "v": "0.1",
  "kind": "error",
  "iss": "https://starbase.example",
  "aud": "https://station.example",
  "jti": "d859f15a-1616-4764-a379-ca7b9eaf5a15",
  "re": "4b1e0a13-6101-46ae-9c45-42bbae150735",
  "iat": 1798317000,
  "exp": 1798317060,
  "body": {
    "code": "repeated"
  }
}
```

**Answers are checked in the same way,** and `re` has to be the message you sent.

**Trying again.** No answer in 5 seconds? Send the same body in a new message, with a new `jti`. The receiver knows the trip by its number, and gives the same answer. It never holds a second place or makes a second code. After three tries, tell the player that the other world
is not answering.

Follow no redirects. Call no private address, unless the owner has allowed it for testing on one machine, where `http://localhost` is all right too.

## The crossing, message by message

### state: is your door open?

For the light on the airlock. It says nothing about any player and promises nothing.

<!-- example: state -->
```json
{
  "v": "0.1",
  "kind": "state",
  "iss": "https://station.example",
  "aud": "https://starbase.example",
  "jti": "9a0fe0e8-7460-45b1-9be0-fe942249c858",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "dock": "dock-1"
  }
}
```

The answer's `door` is `open`, `full` or `closed`:

<!-- example: state-answer -->
```json
{
  "v": "0.1",
  "kind": "answer",
  "iss": "https://starbase.example",
  "aud": "https://station.example",
  "jti": "3fa287e1-c592-448b-a1b1-d557825b6efb",
  "re": "9a0fe0e8-7460-45b1-9be0-fe942249c858",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "door": "open"
  }
}
```

### ask: may this traveller come?

Before asking, A makes sure that the player is standing in its world and that the things are theirs.

<!-- example: ask -->
```json
{
  "v": "0.1",
  "kind": "ask",
  "iss": "https://station.example",
  "aud": "https://starbase.example",
  "jti": "d52d96fa-a09c-44c5-af30-9e9643653beb",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "dock": "dock-1",
    "travellers": [
      {
        "leaving_number": "p-1041",
        "name": "Alice",
        "wear": "brought",
        "things": [
          {
            "kind": "avatar",
            "item": "63ea9e6c-27e0-47ee-98a5-ebf333ca907c",
            "name": "Fox engineer",
            "hash": "sha256:13befaefccdb193065b21251cb0d89243679c37dff82c1675b21f0f80517be99",
            "size": 24,
            "format": "vrm-1.0",
            "turn": 0,
            "made_by": [
              "Alice"
            ],
            "credit": null,
            "terms": {
              "wear": {
                "ok": true,
                "says": "file"
              },
              "change": {
                "ok": true,
                "says": "file"
              },
              "pass_on": {
                "ok": true,
                "says": "maker"
              },
              "pass_on_changed": {
                "ok": true,
                "says": "file"
              }
            },
            "from": null
          }
        ]
      }
    ]
  }
}
```

| Field | Means |
|---|---|
| `trip` | A UUID for this crossing. Every later message names it. It means something only between these two servers |
| `dock` | Optional. A's name for the airlock. B may use it to choose where they come out |
| `returning` | Optional. On the way home: the number of the trip that brought them |
| `travellers` | A list of one, in this version. The rest of these are inside it |
| `leaving_number` | The player's number at A: up to 64 characters, lasting, never their name, never given to anybody else later |
| `entering_number` | The player's number at B. Only if A has a link for them |
| `name` | Shown as text and never trusted |
| `wear` | `brought`: what is in the luggage. `kept`: what they wear at B, if B said that it keeps something. Without the field: `brought` |
| `things` | The luggage: a card for each thing. It can be empty |

<!-- example: ask-answer -->
```json
{
  "v": "0.1",
  "kind": "answer",
  "iss": "https://starbase.example",
  "aud": "https://station.example",
  "jti": "0b63f562-1120-406e-8d1b-25fd695e8aea",
  "re": "d52d96fa-a09c-44c5-af30-9e9643653beb",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "result": "yes",
    "travellers": [
      {
        "leaving_number": "p-1041",
        "code": "0YI3dH7QV5qSYWVDUeUEjyWUbUmgKhx4",
        "code_ends": 1798315320,
        "wait": 600,
        "linked": false,
        "newcomers": "invite",
        "keeps_look": false,
        "things": [
          {
            "item": "63ea9e6c-27e0-47ee-98a5-ebf333ca907c",
            "answer": "send"
          }
        ]
      }
    ]
  }
}
```

| Field | Means |
|---|---|
| `result` | `yes` or `no`. A *no* has only `trip`, `result` and a `reason`: `full`, `closed` or `not_welcome` |
| `code` | 32 to 64 letters and digits, from a good random source |
| `code_ends` | When the code and the held place run out. Two minutes from now |
| `wait` | How many seconds B will wait after landing for the player to sign in. Up to 600 |
| `linked` | Whether B already knows this traveller |
| `newcomers` | For somebody with no account at B: `welcome`, `invite` (they need one) or `closed` |
| `keeps_look` | Optional. Whether B keeps something for them to wear, such as a uniform. A then offers it next time |
| `things` | For each one: `have` (this player already has that file here), `send` (B will fetch it), or `no` with a `reason`: `kind`, `format`, `too_big`, `terms`, `item_differs` |

- If something is refused, A asks the player whether to go without it. To take something else, A starts a new trip.
- **B never turns away somebody who is coming home** because it is full, closed or has a switch set. `returning` has to name a trip that B itself sent to
  A, for this same linked person, that ended in *arrived*. It is used up when they are home. Bans still count.
- If only one side has a link, or the numbers differ, both forget it, and `linked` is `false`. That is how an *undo* at one server reaches the other.

### The browser goes to B

`https://starbase.example/docking/arrive?from=https%3A%2F%2Fstation.example#code=…`

A builds this from the `landing` address it paired with, its own address, and the code. Check that the code is only letters and digits. **Never open an address that an answer brings.** What follows `#` is not sent to servers, so it stays out of their logs.

B's landing page:

1. Loads no script from anywhere else, and is sent with `Cache-Control: no-store` and `Referrer-Policy: no-referrer`.
2. Takes the code out of the address bar at once, with `history.replaceState`.
3. POSTs the code to its own server, before any redirect to a sign-in page.
4. Gets back a short-lived cookie that holds the arrival: `HttpOnly`, `Secure`, `SameSite=Lax`. From now on **only this browser** has this arrival. Loading the page again is fine. The same code from another browser is refused.
5. Shows a plain link back. It looks `from` up in its own list of servers, ended pairings included, and links to nothing that is not there. Once the code is known, the trip says which server it is, and not `from`.

A code that is wrong, used or too late leads to B's normal entrance, with the link back.

Your own sign-in cookie has to be `SameSite=Lax` too. A `Strict` one is not sent on the first page, and the player looks signed out.

### landed: the code has been handed in

<!-- example: landed -->
```json
{
  "v": "0.1",
  "kind": "landed",
  "iss": "https://starbase.example",
  "aud": "https://station.example",
  "jti": "ff79842e-14e0-437f-9915-166b65f50bfe",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "leaving_number": "p-1041"
  }
}
```

A answers `{"go": "on"}` or `{"go": "dropped"}`. *Dropped* means that the player has come back or gone elsewhere, and B shows its normal entrance.

**A keeps the player standing where they were,** though their page has closed, until *arrived*, *ended* or the end of B's `wait`. If nobody has landed when the code runs out, A lets the place go. Opening A again counts as coming back: the trip is over, and A sends *drop*.

If A does not answer, B lets in a player it already has a link for, with no new luggage, and asks a new one to try later. B sends *landed* again before it sends *arrived*. If A is still silent, the player stays in, and B sends nothing.

### arrived: they are standing here, as themselves

Sent when the player is in the world, with a body on. Not at the sign-in, and not when the code is used. **Only for a linked traveller.** Anybody else who gets in is an ordinary visitor, and B sends *ended*: otherwise a stranger with Alice's address could have Alice
removed from A. Check bans and the pairing once more just before.

<!-- example: arrived -->
```json
{
  "v": "0.1",
  "kind": "arrived",
  "iss": "https://starbase.example",
  "aud": "https://station.example",
  "jti": "77a388cd-8e2e-4d3c-a950-d0fdb7bcb006",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "leaving_number": "p-1041",
    "keeps_look": false
  }
}
```

<!-- example: arrived-answer -->
```json
{
  "v": "0.1",
  "kind": "answer",
  "iss": "https://station.example",
  "aud": "https://starbase.example",
  "jti": "ab29824f-d921-410d-bef5-f7fbb27bccbf",
  "re": "77a388cd-8e2e-4d3c-a950-d0fdb7bcb006",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "removed": true
  }
}
```

**A removes the player only if** this is the trip it sent them on, B has said *landed*, the traveller is linked, and they have not come back since. Otherwise `removed` is `false`, and nobody is removed. The same *arrived* again gets the
same answer.

### ended, and drop

- **ended,** from B: `{"trip", "leaving_number", "reason"}`. The player did not get in as this traveller. Reasons: `visitor` (they are in, but not linked, or as somebody else), `ran_out` (too long at the sign-in), `refused`. A lets the place go,
  and answers `{"trip", "reached": "ended"}`.
- **drop,** from A: `{"trip"}`. The player changed their mind. B lets the place and the code go, and answers `{"trip", "reached"}` with `ended`, or `arrived` if they are already in.

Both are a courtesy. Everything also ends by itself when its time runs out. 

**Letting a place go** means that a player whose page is open stays, and one whose page has closed leaves the world as they would on any other day. So nobody can have Alice removed by opening her address.

**A trip that is over stays over.** *Ask*, *linked* and *fetch* then get `unknown_trip`. *Landed* gets `dropped`, *arrived* gets `"removed": false`, and *ended* and *drop* get `reached`. A trip that you never made or have forgotten gets `unknown_trip` for all of them. A new *ask* for the same traveller ends
the one before it, unless they have already arrived.

**Opening A's own address after arriving** is not a crossing, and B is not told. The player may stand in both worlds until the page at B closes. Nothing is harmed, and `returning` is not used up.

### fetch: send me that file

`{"trip", "leaving_number", "hash"}`. The answer is the file itself, as `application/octet-stream`, or a signed `error`, as `application/jwt`. A hands a file over only when:

- it is in the luggage of that trip,
- the traveller is linked. If they were already, B may fetch from the *yes* on. If not, from the moment A has stored the link,
- and it is no later than an hour after they arrived.

B stops reading at the size on the card, and throws the file away if its SHA-256 is not the one on the card.

## Who has arrived?

| At B, the player is | Then |
|---|---|
| Signed in, and linked to this traveller | Straight in |
| Signed in, and this traveller is new to B | Make the link first. A server at step 3 skips it, and lets them in as an ordinary visitor |
| Signed in as somebody else than the linked person | "You are signed in as Bob here. Carry on as Bob, or change?" Bob goes in as an ordinary visitor. Do not say who was expected |
| Not signed in | B's own sign-in, and then one of the rows above |

### The link, once for each player

People forward addresses to each other. Without this step, whoever opened Alice's address could say "yes, that is me" and be given her avatar.

1. The player is signed in at B, in the browser that holds the arrival. B asks: *You are signed in here as **bob**. Is Alice from the Station you too?* **Name the account,** because
   two people may share a computer.
2. On a yes, B sends the browser to A's `link` address with `?ask=` and a signed token. B keeps its `jti` with the arrival.

<!-- example: link -->
```json
{
  "v": "0.1",
  "kind": "link",
  "iss": "https://starbase.example",
  "aud": "https://station.example",
  "jti": "96acb611-fcd6-4e83-876a-c901c05df855",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "leaving_number": "p-1041"
  }
}
```

3. A looks at **its own cookie.** Is this browser signed in as that traveller, and is the trip one that has landed? A sends it back to B's `linked` address with `?answer=` and a token. The result is `yes` or `no`, and A shows no page in
   between. If the token is bad, old or already used, A shows a small page of its own and sends the browser nowhere.

<!-- example: link-answer -->
```json
{
  "v": "0.1",
  "kind": "link-answer",
  "iss": "https://station.example",
  "aud": "https://starbase.example",
  "jti": "47441e5f-90f3-48fa-ac20-330d200f2034",
  "re": "96acb611-fcd6-4e83-876a-c901c05df855",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "result": "yes"
  }
}
```

4. B accepts it **only in the browser that holds the arrival,** with `re` naming the token it sent, for the same signed-in person. An answer works one time, wherever it is first shown.
5. B tells A, server to server. **A stores the link only if it has itself said *yes* for this trip,** and only for one `entering_number`. Otherwise another server could make up a link and ask for the file. A answers
   `{"trip", "stored": true}`, and then B stores it.

<!-- example: linked -->
```json
{
  "v": "0.1",
  "kind": "linked",
  "iss": "https://starbase.example",
  "aud": "https://station.example",
  "jti": "72dbb424-b1dc-4e1d-b956-066933f09590",
  "iat": 1798315200,
  "exp": 1798315260,
  "body": {
    "trip": "4375a26a-be11-4980-b80f-56a4174ae8cf",
    "leaving_number": "p-1041",
    "entering_number": "u7"
  }
}
```

If any of it fails, or either person is linked to somebody else already, nothing is stored and no file is handed over. They may still go in as an ordinary visitor. The link signs nobody in, now or later. A player can see their links and undo them.

## Things and their cards

Everything that travels is a **thing:** one file and one card. This version has one kind, `avatar`.

| Field | Means |
|---|---|
| `kind` | `avatar` |
| `item` | **A UUID for this one thing,** given when it is made, won or first uploaded. It stays the same on every copy, in every world |
| `name` | Shown as text |
| `hash`, `size` | SHA-256 and bytes of the file **as the player has it,** not of a version you made from it |
| `format` | `vrm-1.0` or `vrm-0.x` |
| `turn` | Optional. Degrees to turn it about the upright axis, anticlockwise seen from above, after loading it the usual way for its format. For avatars that were made facing backwards. Usually 0 |
| `made_by`, `credit` | Who made it, and the line to show if they ask for one |
| `terms` | Four separate answers: may this player `wear` it, may it be `change`d, may the original be passed on (`pass_on`), may a changed copy be passed on (`pass_on_changed`). `says` is `file` if the VRM says so, `maker` if the player made it and gave their word |
| `from` | Optional: where it came from, such as "won at the claw game". Only a claim |

**The avatar is the original VRM,** not something baked for one world. You load it with whatever you use, for instance `three-vrm` in a browser.

**Terms.** A packs a thing only if `wear` and `pass_on` are ok. B refuses with `terms` if it needs more. A server that rebuilds avatars before showing them also needs `change` and `pass_on_changed`. A viewer that shows the file as it came does not. VRM's own default for most of these is *no*, so read the file and do not
guess. The card is only A's word: when the file has come, read its terms yourself. If the card says `file` and the file says otherwise, the file is right.

**The UUID stops accidental doubles.** A shelf holds an item once. If a player takes a plushie home and brings it back, the server sees the same `item` and adds nothing. Two plushies of the same shape have the same `hash` and different `item`s, so somebody can own two. A different file under an `item` the
player already has is refused, with `item_differs`. For a new traveller B sees this only after the link, when it has said `send` already. Then it keeps the one it has, and fetches nothing. The UUID does not stop somebody from copying on purpose, and it proves nothing about who won what.

**Checking a file.** At least: one self-contained `.vrm`, with no reference to anything outside it. A limit on size, triangles and picture sizes, counted after unpacking. No glTF extension marked as *required* that you do not know. Until it is ready, or if it fails, the player wears a stand-in. Nobody waits at
the door for a file.

## Refusals

| Code | Means |
|---|---|
| HTTP 400 | Cannot be read, or the signature does not fit |
| HTTP 403 | Not paired, or no longer |
| HTTP 429 | Too many. Wait |
| `wrong_server` | Not from who it says, or not for me |
| `version` | I do not speak that version |
| `time` | Too old, from the future, or good for too long. Look at both clocks |
| `repeated` | I have seen this `jti` |
| `unknown_kind` | I do not know this kind, or it does not belong at this address |
| `bad_body` | A field is missing or is not what it should be |
| `unknown_trip` | No such trip for you, or it is over |
| `trip_differs` | That trip number, with another body |
| `too_many` | More than one traveller |
| `not_linked`, `already_linked` | The link has not been made, or one of the two has another |
| `not_packed` | That file is not in this trip |

## Times and limits

| What | How much |
|---|---|
| A message is good for | 60 seconds is plenty, 120 at most |
| Clocks may differ by | 60 seconds |
| Waiting for an answer | 5 seconds, then try again |
| A code and its held place | 120 seconds |
| Signing in after landing | What B's `wait` says, up to 600 seconds |
| Fetching after arriving | 1 hour |
| Remembering a trip | A day after it is over. One that arrived: until they are home, or 90 days, because of `returning` |
| A message | 64 KB |
| A file | What B's card says |

Set limits of your own for each traveller, each paired server and altogether: held places, crossings a minute, files being checked, and storage.

## What each side learns

Before *go*, B learns nothing about the player. After it, B learns their name, their number at A and their luggage, and then gets the original file, which can hold its maker's contact details. Tell the player the first time, and that you cannot make another server delete its copy.

If your server is broken into, end the pairing and tell the other owner. The intruder cannot sign in as anybody at the other server. They can take the avatars and names of your visitors, and show anything to people who walk through your door.

Never log codes, cookies or whole messages.

## What comes later

None of this is in version 0.1. It is here so that you can say early if it is about to go wrong.

- **Plushies and other objects,** won in one world and taken to a shelf or a guest room in the other. One plain glTF file, its real size, and an `item`. There is [a proposal](things.md) for these.
- **Outfits:** another whole avatar that belongs with the first. **Accessories:** a hat or a bag on one of the bones that every VRM has.
- **Going together:** several travellers in one trip. That is why `travellers` is a list.
- **Pictures** of servers and of things, for the panel and the shelves.
- **A shuttle bay:** a shuttle from one world lands in the other's bay with its passengers. The shuttle is a thing that belongs to the trip.
- **Signed prizes,** so that another world can show who won something.
- **Signing in with the other server's word,** for owners and players who both want it. Off for now.
- **A world that is a program of its own** and not a web page.

## Try your side

`crossing.py` needs Python 3.10 or later and the `cryptography` package. Run it, and it plays a first visit, the way home and a second visit between two pretend servers, and then the things that must be refused. It passes messages in memory, so it has no web pages in it.

`examples.json` has the two servers' keys, their six words, and each message with its signed token. The keys are made from public text and their private halves are in the file, so never use them for anything real. An ES384 signature is different each time, so yours will not equal these. Check them and do not compare them. Three things to try first:

1. Work out the thumbprint and six words of each key.
2. Check each token's signature. Leave its time out of it, because the examples are old.
3. Change one letter in the middle of a token, and see your server refuse it. (Not the last letter: some changes to that one mean the same.)

## Questions for you

1. **Does your world run in a browser?** This version expects a web page.
2. **How will people sign in?** Anything is fine, as long as your server knows who is at the browser. Do you want newcomers from the other side, or by invitation only?
3. **Can your world tell when somebody is really standing in it,** and can it change what they wear while they are there?
4. **What does it load avatars with, and what are its limits?** Size, triangles, VRM 1.0 or 0.x.
5. **Is one room enough to begin with?** It is for this contract. Where should people from outside appear, and how should it look?
6. **How many people fit?**
7. **What is missing, or more than you want to build?**
