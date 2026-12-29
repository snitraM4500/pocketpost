# Running it

## Update

```bash
cd ~/pocketpost && git pull && python3 build.py
```

**If you start it with tmux, as on a phone:** the app can replace itself. It backs up all the mail, restarts only the tmux session called `mail`, and goes back to the previous version if the new one doesn't answer.

```bash
source ~/mail/env.sh && python3 dist/mail_app.py install
```

**With systemd:** as the `mail-app` user, `cp dist/mail_app.py ~/mail_app.py`. Then `sudo systemctl restart pocketpost`.

## Languages

One installation speaks every language in `lang/`. People get their browser's language. They can choose another one below the sign-in form, or in Settings, General. Notices and automatic emails follow the choice of the person they go to.

## Back up

Everything is in `~/mail`: messages, contacts, calendar, accounts and settings. With the app stopped, copy the folder to another machine:

```bash
tar czf mail-backup.tgz -C ~ mail
```

That file holds the passwords' hashes, your SMTP key and all your mail, so keep it somewhere private. To restore, unpack it in the home folder of the new machine.

Each person can also download their own mailbox from the settings page.

## Commands

Run `source ~/mail/env.sh` first.

| Command | What it does |
| --- | --- |
| `python3 ~/mail_app.py users` | Lists the accounts |
| `python3 ~/mail_app.py adduser alice` | Creates an account |
| `python3 ~/mail_app.py passwd alice` | Changes a password |
| `python3 ~/mail_app.py deluser alice` | Removes an account and keeps its mail files |
| `python3 ~/mail_app.py admin alice` | Lets an account manage the others |
| `python3 ~/mail_app.py no2fa alice` | Turns off two-step sign-in for someone who lost their phone and backup codes |

If the only administrator is locked out, the last two are the way back in.

## Good to know

- Spam and trash are deleted after 30 days.
- When the disk is nearly full, the app stops accepting mail instead of losing it. The message goes to the backup address, or the sender tries again later.
- Notifications on an iPhone work only after you add the page to the home screen.
