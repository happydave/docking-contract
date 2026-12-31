# Docking contract

How a player passes from one friend's virtual world to another's, as themselves. They walk into an airlock on one server and out of an airlock, a transporter or whatever you like on the other, wearing their own [VRM](https://vrm.dev/en/) avatar, and can come back.

Each server keeps its own accounts, its own rules and its own way of looking. There is no server in the middle and no shared sign-in. It is for a handful of servers whose owners know each other, and not for a public network.

**This is a draft, version 0.1.** No real server speaks it yet, and messages may still change. It stops being a draft when two worlds that were written apart have passed a player to each other and back.

**Start with [contract.md](contract.md).** It says what to read first, which takes two minutes. *Build it in this order* has five steps, and you can stop after any of them. The first is a plain link.

## What is here

| File | What it is |
|---|---|
| [contract.md](contract.md) | The contract: pairing two servers, each message, the browser's steps, avatars and their cards, refusals, times and limits |
| [things.md](things.md) | A proposal, not part of the contract yet: how plushies and other objects could travel, by hand to begin with |
| [crossing.py](crossing.py) | Two small pretend servers that follow it. They play a first visit, the way home and a second visit, and then what has to be refused |
| [examples.json](examples.json) | The messages of that run, signed, with the keys of both servers |
| [check_with_pyjwt.py](check_with_pyjwt.py) | Reads the examples with a JWT library that `crossing.py` does not use |
| [words.txt](words.txt) | The word list for pairing |

The two pretend servers pass messages in memory. There is nothing here yet with web pages, HTTP or a real avatar file to test against.

## Try it

It needs Python 3.10 or later.

```sh
python3 -m venv .venv
.venv/bin/pip install cryptography pyjwt
.venv/bin/python crossing.py --check
.venv/bin/python check_with_pyjwt.py
```

The first says how many of its checks went as the contract says, and also compares the examples in `contract.md` and `examples.json` with what it made. Without `--check` it writes them anew.

**The private keys in `examples.json` are there on purpose,** so that you can sign as either server in your tests. They are made from public text. Never use them for anything else.

## Say what is wrong with it

Open an issue. The most useful ones say what is awkward for your world, what the contract leaves you to guess, and what is more than you want to build. It ends with [questions](contract.md#questions-for-you) that are worth answering even if you build nothing.

A change to a message goes into `contract.md` and `crossing.py` together, with the examples made anew.

## Versions

The contract's version is the `v` in every message and is changed when messages change. [CHANGELOG.md](CHANGELOG.md) lists what did. While it starts with 0, a new version may break the one before.

## AI use

AI coding tools, mainly Anthropic's Claude, were used heavily in this project. The maintainers direct the work and are responsible for what is released.

## Licence

[MIT](LICENSE). `words.txt` is the English word list of [BIP-39](https://github.com/bitcoin/bips/blob/master/bip-0039.mediawiki), also under MIT; its notice is in [LICENSE-words](LICENSE-words).
