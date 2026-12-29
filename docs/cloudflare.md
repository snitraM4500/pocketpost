# Connect Cloudflare

The examples use `example.com` and `inbox.example.com`. Put your own domain in their place.

Your domain must already use Cloudflare's DNS. If another provider receives its mail today, save what you need first: from step 3 on, new mail comes here.

## 1. The tunnel

It makes the app reachable at an HTTPS address without opening a port. On the machine that runs PocketPost, [install cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/), then:

```bash
cloudflared tunnel login                                     # opens a page: choose your domain
cloudflared tunnel create pocketpost                         # prints the tunnel's id
cloudflared tunnel route dns pocketpost inbox.example.com
```

Create `~/.cloudflared/config.yml` with the id it printed:

```yaml
tunnel: pocketpost
credentials-file: /home/mail-app/.cloudflared/THE-ID.json    # in Termux: /data/data/com.termux/files/home/.cloudflared/THE-ID.json
ingress:
  - hostname: inbox.example.com
    service: http://127.0.0.1:8025
  - service: http_status:404
```

Start it with `cloudflared tunnel run pocketpost`. On a phone, put it in tmux as the [install guide](install.md) shows. On Linux, `sudo cloudflared --config /home/mail-app/.cloudflared/config.yml service install` keeps it running.

**Check:** `https://inbox.example.com` shows the sign-in page. Don't put Cloudflare Access in front of `/inbox`, or the Worker can't deliver.

## 2. The Worker

It passes each message to your app. In the dashboard, create a Worker, replace its code with [`worker/email-worker.js`](../worker/email-worker.js), and add these under its variables and secrets:

| Name | Type | Value |
| --- | --- | --- |
| `MAIL_URL` | Text | `https://inbox.example.com` |
| `SHARED_SECRET` | Secret | The secret that setup printed |
| `BACKUP_EMAIL` | Text | Optional: an address outside your domain that gets the mail while your machine is off |

From the command line instead, edit `MAIL_URL` in `worker/wrangler.toml`, then:

```bash
cd worker
npx wrangler secret put SHARED_SECRET
npx wrangler deploy
```

If you use `BACKUP_EMAIL`, add it under **Destination addresses** in Email Routing and click the link Cloudflare sends there. Cloudflare only forwards to addresses that were confirmed this way.

## 3. The mail routing

1. In the dashboard, open **Email Routing** for your domain and turn it on. Let Cloudflare add the DNS records it asks for. Any other MX record has to go.
2. Under **Routing rules**, edit the **catch-all** rule: choose **Send to a Worker**, pick your Worker and turn the rule on.

With the catch-all rule, each account you create receives mail at once. Without it, you need a rule for every address.

**Check:** write to your new address from another provider. It should appear within seconds, without reloading the page.

## If nothing arrives

- **The Worker's logs** in the dashboard say what your app answered. `401` means the two secrets are different. `404` means no account has that name.
- **`can't be reached`** means the tunnel or the app is not running.
- **No log at all** means the catch-all rule is off, or an old MX record is still there.

Next: [set up sending](sending.md).
