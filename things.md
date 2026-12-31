# Things that travel: a proposal

**A proposal for comment, 2026-12-30. We know of no server that does any of this yet.** [contract.md](contract.md), version 0.1, carries avatars and nothing else. This says how a plushie, a mug or a lamp could go from one world to another, and lists what might follow. If a part is awkward for your world, please say so. The [questions](#questions-for-you) are at the end.

There are two halves, and the first is of use without the second:

1. **A form that things have,** so that what was made for one world can be shown in another.
2. **Three ways to carry them:** by hand, as a parcel, or as luggage when you walk across.

## What stays true

The contract's rules hold here too. Four matter most:

- **Things are data. No program travels.** Treat every file as hostile until you have checked it.
- **Things travel as copies.** A plushie that you take to a friend's world is still on your shelf at home.
- **Each world decides for itself** what it takes, how big it may be, and what one can do with it. A thing says what it is, and never what happens.
- **What a world does not take, it names,** and the rest goes through.

## An object

An object is something that can be put down or held, and does nothing by itself. It is a **model**, a **picture** and a **card**.

### The model

One glTF 2.0 file in its binary form, `.glb`.

A world refuses a model that breaks one of these:

- **It has everything in it.** There is no `uri` anywhere, not even a `data:` one.
- **No extension is marked as required,** and Draco, Meshopt and KTX2 are not used at all. Their decoders are usually WebAssembly, and a world that runs in a closed frame may forbid that.
- **Pictures inside it are PNG or JPEG.**
- **It is within the world's limits.** Suggested, until somebody has a reason for others: 2,097,152 bytes, 20,000 triangles as drawn, and pictures of 1024 by 1024. The `accepts` of a server's card says how many bytes of model it takes.

The rest is up to the maker, since a program cannot judge all of it. A world shows the model as it is:

- **Metres, y up, and its front looks along +z.** It stands on y = 0, with its middle over the origin.
- **It stands still.** Skins, animations, cameras and lights are left out, and a world ignores any that it finds.

### The picture

One PNG, square, 256 to 1024 pixels wide, and 1,048,576 bytes at most. It should show the thing from the front, on a clear background.

**Every object has one,** so that a world can always show something: in a list, on a flat page, while the model loads, or in place of a model that it cannot take.

### The card

The card has the fields that an avatar's has, with these differences. All have to be there but those marked optional. `credit` may be null, an optional field may be null or missing, and a field that you do not know is ignored.

| Field | Means |
|---|---|
| `kind` | `object` |
| `item`, `name`, `hash`, `size`, `made_by`, `credit` | As for an avatar. `item` is in lower case. `hash` and `size` are the model's |
| `from` | Optional, as for an avatar |
| `format` | `glb-2.0` |
| `terms` | `show` in place of `wear`: may this player show it in a world. `change`, `pass_on` and `pass_on_changed` as before. A `.glb` has no agreed place for terms, so `says` is `maker`. For an object that means that whoever made it has said so, and not that the player made it |
| `licence` | Optional. A name from the [SPDX list](https://spdx.org/licenses/), such as `CC0-1.0`, for people to read |
| `picture` | The picture's `hash` and `size` |
| `measures` | Width, height and depth in metres. Measure the model when it arrives. If the two differ, the model is right |
| `grip` | Optional. The place in the model, in metres, where a hand holds it. How it is held is the world's affair |

There is no `turn`. A model that looks the wrong way is mended by its maker.

An example. Its hashes and sizes are made up, and belong to no file:

```json
{
  "kind": "object",
  "item": "7d0c1f6e-52a3-4b0e-9a55-0f4f2f0f8c11",
  "name": "Biscuit, a small bear",
  "hash": "sha256:13befaefccdb193065b21251cb0d89243679c37dff82c1675b21f0f80517be99",
  "size": 184320,
  "format": "glb-2.0",
  "made_by": ["Alice"],
  "credit": null,
  "licence": "CC0-1.0",
  "terms": {
    "show": {"ok": true, "says": "maker"},
    "change": {"ok": true, "says": "maker"},
    "pass_on": {"ok": true, "says": "maker"},
    "pass_on_changed": {"ok": true, "says": "maker"}
  },
  "picture": {
    "hash": "sha256:2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae",
    "size": 40960
  },
  "measures": [0.18, 0.22, 0.15],
  "grip": [0, 0.12, 0],
  "from": "won at the claw game"
}
```

**Two of the same shape** have the same `hash` and different `item`s. So the `hash` says which plushie it is, and the `item` says which one of them.

## Three ways to carry one

| | You need | The other server needs |
|---|---|---|
| **By hand** | A button that makes a bundle | A place to upload one or paste a link to it, and the checks |
| **As a parcel** | Pairing, and a link between the two accounts | The same, and one new message |
| **As luggage** | The whole crossing | The same |

Build them in this order. Each one uses the checks of the one before.

### By hand

The player downloads a **bundle** in one world and uploads it in the other. The servers do not have to know each other.

A bundle is a ZIP file, whose name ends in `.thing.zip`, with exactly three files and no folders:

| File | Is |
|---|---|
| `card.json` | `{"bundle": 1, "thing": …}`, with the card in place of the dots |
| `thing.glb` | The model |
| `picture.png` | The picture |

**A world makes one** only of a thing that belongs to the player and whose card has `pass_on` ok.

**A world that is given one** checks, in this order:

1. The bundle is no larger than what it takes for the model and the picture, and 131,072 bytes more for the card and the ZIP itself.
2. It has these three names, once each, and nothing else. Each is stored or deflated, and none is encrypted.
3. Unpack them in memory, never to a path from the ZIP. Stop at each file's own limit, which is 65,536 bytes for `card.json`. A file that unpacks to another size than the ZIP says is refused, since two programs could read it differently.
4. `bundle` is 1, and the card has its fields.
5. Both files have the `hash` and `size` that the card gives.
6. The player's shelf may have this `item` already. With the same `hash`, stop here: nothing is added, the card on the shelf stays as it is, and that is no error. With another `hash` it is refused.
7. `show` and `pass_on` are ok. If the world rebuilds models before it shows them, `change` and `pass_on_changed` are too, as for an avatar.
8. The model and the picture keep the rules above.

Then it belongs to whoever uploaded it. **Nothing in a bundle is proved.** Anybody can write a card, so *won at the claw game* is only a claim. Friends can hand each other bundles too, and then each has one.

#### From a link

A world may also take a link to a bundle that lies somewhere public. Its **server** fetches the bundle, and not the player's browser: another site often refuses a browser's request, a world in a closed frame may have no network, and a visitor's address would be shown to a stranger.

It is fetched once, checked like an upload, and kept. After that the link is not used again, so nothing changes when the file behind it does.

A server that fetches whatever address it is given can be sent to places that only it can reach. So it keeps to these:

- **Only `https`,** on port 443, with no name or password in the address.
- **Only public addresses.** Look the name up, refuse if any address it gives is private, loopback, link-local or otherwise not public, in IPv4 or IPv6, and connect to the address that was checked. Looking it up a second time could give another one.
- **At most three redirects,** each checked in the same way.
- **Nothing about the player goes along:** no cookie, no sign-in, no name.
- **Stop at the size that an upload may have,** counted as it arrives and not as the other side states it, and after 30 seconds.
- **Only a player who is signed in may ask,** and only so often.
- **When it fails, say only that it could not be fetched.** What was found there may be a clue to somebody who is feeling their way around.

### As a parcel

*Send this to my shelf over there.* Nobody walks anywhere.

It needs two servers that are [paired](contract.md#pairing-two-servers), and a player whose accounts are [linked](contract.md#the-link-once-for-each-player). One new message, `parcel`, goes from the server that has the thing:

| Field | Means |
|---|---|
| `parcel` | A UUID for this parcel. Asked again with the same one, the receiver gives the same answer |
| `leaving_number`, `entering_number` | The player's numbers at the two servers, as in *ask*. Both have to fit the link |
| `things` | The cards |

The answer has the `parcel`, and for each thing `have`, `send` or `no` with a reason, as in the answer to *ask*. For each `send` the receiver uses `fetch` for the model and for the picture, with `parcel` in place of `trip`, until an hour after the answer. Later, or for a parcel that the sender does not know, the error is `unknown_parcel`.

**A parcel comes to a tray that only its owner sees.** They put it on their shelf or throw it away. So nothing appears in a world because another server said so.

**The gap:** in version 0.1 a link is made only during a crossing. Parcels are meant to come before that, so linking would have to work from a settings page as well: the player starts at one server, signs in at the other in the same browser, and is asked there, by name, whether both are theirs. The rule that only the browser which started may finish would stay as it is.

### As luggage

An object goes into `things` beside the avatar, and is fetched and checked in the same way. A server packs it only if `show` and `pass_on` are ok. Its picture is packed with it, and is fetched by its own hash. `max_bytes` counts the model alone.

**Servers of today need no change for it.** One that follows version 0.1 answers `no` with the reason `kind` for a kind it does not know, and the player goes in without it.

## What might follow

None of these is worked out. They are here to show that the form has room for them.

| Kind | Would be | Beyond an object, its card would have |
|---|---|---|
| **Book** | A text to read: one Markdown file in place of the model, with its cover as the picture. It has no HTML in it, and nothing that is loaded from elsewhere. Each world puts the cover on a book of its own, and an agent can read it as well as a person can. What it says is never an instruction | Its language, which parts were measured and which are only remembered, and perhaps a link to what it rests on |
| **Accessory** | A hat or a bag: a small model on one of the bones that every VRM has | The bone, and how it sits there |
| **Outfit** | Another whole avatar, as the contract says | Which avatar it belongs with |
| **Pet** | A model with a skeleton and movements of its own | Which movement is standing, walking and so on, and how fast each one goes. When it does what is the world's affair |
| **Game box** | An object that stands for a game. **The game does not travel** | The game's name, version and hash. It opens where the owner of that world has put the same game in, and is a box on a shelf everywhere else |
| **Ticket** | The same for a whole world that one can visit | Where it leads |

Games and worlds are programs. Whoever runs a server chooses which of them it runs, and a visitor's luggage never does.

## Questions for you

1. **Where would a thing from elsewhere be with you first:** on a table, on a shelf, or in somebody's hand?
2. **What can your world load?** Is a plain `.glb` all right, and what would your limits be?
3. **Does it run in a closed frame?** Then the page around it has to hand it the files. Is that possible?
4. **Is carrying by hand enough to begin with?** Would you take an upload, a link, or both?
5. **May two accounts be linked without a crossing,** from a settings page?
6. **Would you have a use for books,** and what would a book's card have to say?
7. **What is missing, or more than you want to build?**
