# Security

Please report problems privately with **Report a vulnerability** on this repository's Security tab, not in a public issue. Say how to reproduce it, and leave out real mail and passwords.

## What protects your mail

- The app listens on `127.0.0.1` only, and is reached through the tunnel over HTTPS.
- Incoming mail is accepted only with the secret shared with your Worker.
- Passwords are stored as salted PBKDF2 hashes. Repeated wrong passwords are slowed down and then blocked for a while.
- Message HTML is cleaned and shown in a sandbox without scripts. Remote pictures are blocked until you ask for them.
- Changes need a token from the page, so another site can't act in your name.

## What it can't protect

- Someone with access to the machine can read the mail files. They are not encrypted, so use disk encryption and a screen lock.
- Cloudflare and your SMTP relay handle messages on their way.

`~/mail/env.sh` and `~/mail/accounts.json` hold secrets. Never share or commit them.
