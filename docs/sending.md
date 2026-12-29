# Set up sending

Other providers refuse most mail that comes straight from a home connection. An SMTP relay sends it for you, from servers they trust. Any relay with STARTTLS on port 587 works.

## With Brevo

1. Create an account at [brevo.com](https://www.brevo.com). The free plan allowed 300 emails a day when this was written.
2. Add your domain in Brevo and create the DNS records it shows (DKIM and DMARC) in Cloudflare. Wait until Brevo says the domain is authenticated. Without this, your mail lands in spam.
3. On Brevo's SMTP page, copy the login and create an SMTP key. An API key doesn't work here. Brevo may ask you to contact support before it activates sending.
4. Put them in `~/mail/env.sh`:

   ```bash
   export SMTP_HOST=smtp-relay.brevo.com
   export SMTP_PORT=587
   export SMTP_LOGIN='the login Brevo shows'
   export SMTP_KEY='the SMTP key'
   ```

5. Restart the app.

## With another relay

Change the same four settings. The relay must let you send from any address of your domain.

## Check

Write to an address at another provider. Open the message's original there and look for `spf`, `dkim` and `dmarc`: `dkim` and `dmarc` should say `pass`.

If sending fails, the message goes back to Drafts and says why. A refused login usually means the API key was used in place of the SMTP key.
