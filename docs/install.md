# Install

Choose one: [an old Android phone](#an-old-android-phone) or [Linux](#linux).

## An old Android phone

1. Install [Termux](https://termux.dev) from F-Droid or its GitHub page.
2. Keep the phone plugged in and on Wi-Fi. In Android's settings, turn off battery optimisation for Termux, or Android will stop it.
3. In Termux:

   ```bash
   pkg update && pkg install python tmux git cloudflared
   git clone https://github.com/snitraM4500/pocketpost.git
   cd pocketpost && python build.py && cp dist/mail_app.py ~/mail_app.py
   python ~/mail_app.py setup
   ```

4. Write down the `SHARED_SECRET` that setup prints. You need it for the Worker. It is also in `~/mail/env.sh`.
5. Start it in a tmux session called `mail`, so it goes on after you close the window:

   ```bash
   termux-wake-lock
   tmux new-session -d -s mail "bash -c 'source ~/mail/env.sh && python ~/mail_app.py serve'"
   ```

6. Open `http://127.0.0.1:8025` in the phone's browser and sign in.

To start again after a reboot, install [Termux:Boot](https://github.com/termux/termux-boot) from the same place as Termux, open it once, and put this in `~/.termux/boot/start-mail.sh`:

```bash
#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock
tmux new-session -d -s mail "bash -c 'source ~/mail/env.sh && python ~/mail_app.py serve'"
tmux new-session -d -s tunnel "cloudflared tunnel run pocketpost"
```

Then run `chmod +x ~/.termux/boot/start-mail.sh`. The tunnel is made in the [next guide](cloudflare.md).

## Linux

1. Make a user for the mail, and install the app as that user:

   ```bash
   sudo useradd --create-home --shell /bin/bash mail-app
   sudo -iu mail-app
   git clone https://github.com/snitraM4500/pocketpost.git
   cd pocketpost && python3 build.py && cp dist/mail_app.py ~/mail_app.py
   python3 ~/mail_app.py setup
   exit
   ```

2. Write down the `SHARED_SECRET` that setup prints. You need it for the Worker. It is also in `~/mail/env.sh`.
3. Create `/etc/systemd/system/pocketpost.service`:

   ```ini
   [Unit]
   Description=PocketPost
   After=network-online.target
   Wants=network-online.target

   [Service]
   User=mail-app
   ExecStart=/bin/bash -c 'source ~/mail/env.sh && exec python3 ~/mail_app.py serve'
   Restart=always
   RestartSec=5
   NoNewPrivileges=yes
   PrivateTmp=yes
   ProtectSystem=strict
   ReadWritePaths=/home/mail-app

   [Install]
   WantedBy=multi-user.target
   ```

4. Start it with `sudo systemctl enable --now pocketpost`.

## Settings

They are in `~/mail/env.sh`. Restart the app after you change them.

| Name | What it is |
| --- | --- |
| `MAIL_DOMAIN` | Your domain, the part after the @ |
| `MAIL_SECRET` | The password between the Worker and the app. The Worker calls it `SHARED_SECRET` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_LOGIN`, `SMTP_KEY` | Your SMTP relay |
| `MAIL_LANG` | The language for people who haven't opened the mail yet and for the commands, such as `en` or `pt`. Everybody else gets their browser's language or the one they chose |
| `MAIL_PORT` | The local port, 8025 if you leave it out |
| `MAIL_HOME` | Where the mail is kept, `~/mail` if you leave it out |

The app listens on `127.0.0.1` only. Nobody else can reach it until you connect the tunnel.

Next: [connect Cloudflare](cloudflare.md).
