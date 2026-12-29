# PocketPost

**Your own email system on your own domain, on hardware you already have.** An old Android phone, a Raspberry Pi or any Linux machine is enough. No open ports, no fixed IP address, and no dependencies beyond Python.

![The inbox: folders on the left, conversations in the middle, an open conversation on the right](docs/screenshots/inbox.png)

Running a mail server at home usually fails for two reasons: home connections block port 25, and other providers don't trust mail from a home address. PocketPost avoids both. Cloudflare receives the mail for your domain and hands it to your machine through a tunnel, and an SMTP relay such as Brevo, Mailgun or Amazon SES sends what you write. Your messages are kept on your machine, in plain files.

```
 Receiving   sender ──> Cloudflare Email Routing ──> Worker ──> tunnel ──┐
                                                                         ├── PocketPost, on your phone or server
 Sending     recipient <── SMTP relay <──────────────────────────────────┘
```

## What it does

- **Mail:** conversations, live updates, search with operators, folders, tags, rules, snooze, scheduled sending, undo send, templates, signatures, an away reply and keyboard shortcuts.
- **Filters:** build a search from conditions (people, words, attachments, dates, size, state, folders, tags), group them, see the matches while you build, and save it to the menu. The same builder makes rules for new mail, with several actions, and can run them on the mail you already have.
- **Spam:** a filter that learns from what you mark, checks SPF, DKIM and DMARC, and tells you why it stopped a message.
- **Attachments:** a page with every file you were ever sent, sorted by type and by person, with previews for pictures, PDF and Office documents.
- **Accounts:** an administrator page to create, pause and remove mailboxes, password recovery through a second address, and optional two-step sign-in with an authenticator app.
- **Calendar, contacts and tasks:** invitations, repeating events, and import and export in the usual formats.
- **Privacy:** remote pictures are blocked until you ask for them, message HTML runs in a sandbox, and there is no tracking.
- **Extra addresses:** `you+shop@your-domain` works at once, and you can make separate addresses and switch each one off later.
- **Phones:** it can be added to the home screen, sends notifications and has a dark theme.
- **Languages:** English and Portuguese. Each person picks their own, and one installation serves them all. A [new language](CONTRIBUTING.md#translations) is one file.

![The filter: conditions for sender and attachments, and the messages they find](docs/screenshots/filter.png)

| Files | Calendar | On a phone |
| --- | --- | --- |
| ![Files page with folders by type and by person](docs/screenshots/files.png) | ![Month view of the calendar](docs/screenshots/calendar.png) | ![The inbox on a phone in the dark theme](docs/screenshots/phone.png) |

## What you need

- A domain that uses Cloudflare for its DNS. The free plan is enough. The domain can't have another mail provider at the same time.
- A machine that stays on, with Python 3.11 or newer: an Android phone with [Termux](https://termux.dev), a Raspberry Pi, an old laptop or a small server.
- An account with an SMTP relay, to send. [Brevo's free plan](https://www.brevo.com/free-smtp-server/) allowed 300 emails a day when this was written.

## Quick start

```bash
git clone https://github.com/snitraM4500/pocketpost.git
cd pocketpost
python3 build.py                                 # packs everything into dist/mail_app.py
cp dist/mail_app.py ~/mail_app.py
python3 ~/mail_app.py setup                      # asks for your domain, first account and SMTP relay
source ~/mail/env.sh && python3 ~/mail_app.py serve
```

Your mail is now at `http://127.0.0.1:8025`, on that machine only. To see whether you like it, you can stop here. To connect it to the world, follow the guides in order:

1. [Install it so it keeps running](docs/install.md), on an old phone or on Linux
2. [Connect Cloudflare](docs/cloudflare.md): the tunnel, the Worker and the mail routing
3. [Set up sending](docs/sending.md)

After that: [updating, backups and what to do when something breaks](docs/running-it.md).

## What it doesn't do

Please read this before you move an important address here.

- It has no IMAP, so apps such as Thunderbird or Apple Mail can't connect to it. You read your mail in the browser.
- Your mail passes through Cloudflare and your SMTP relay. It is stored only on your machine, but they handle it on the way. There is no OpenPGP or S/MIME.
- While your machine is off, mail goes to a backup address if you set one. Without one, the sender's server tries again later, and gives up after some days.
- Attachments are limited to 14 MB per message you send. Cloudflare refuses incoming messages over 25 MB.
- It is made for a person, a family or a small team, not for hundreds of mailboxes.

## How it is built

The server is Python's standard library and SQLite. The page is plain JavaScript. Mail is kept in Maildir folders that other programs can read. `build.py` packs `src/` into one file, so installing or updating means copying that file.

```bash
python3 -m unittest discover tests               # starts a real server on a temporary mailbox
```

To help, see [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

## Licence

[MIT](LICENSE). The typeface is [Schibsted Grotesk](https://github.com/schibsted/schibsted-grotesk), under the [SIL Open Font License](licenses/SchibstedGrotesk-OFL.txt).
