// Cloudflare Email Worker: hands every message that reaches your domain to your own mail server.
//
// Settings (Worker > Settings > Variables and Secrets):
//   MAIL_URL       https://inbox.example.com, the address of your server behind the tunnel
//   SHARED_SECRET  the MAIL_SECRET that `mail_app.py setup` printed (type: Secret)
//   BACKUP_EMAIL   optional: a verified destination address that gets the mail while your server is off
//
// Your server answers 2xx only once the message is safely on disk, so nothing is lost in between.

const TIMEOUT_MS = 25_000;

export default {
  async email(message, env) {
    let problem;
    try {
      const response = await fetch(new URL("/inbox", env.MAIL_URL), {
        method: "POST",
        headers: {
          Authorization: `Bearer ${env.SHARED_SECRET}`,
          "Content-Type": "message/rfc822",
          "X-Mail-To": message.to,
          "X-Mail-From": message.from,
        },
        // Read whole, so the request carries a Content-Length: the server refuses a message without one.
        body: await new Response(message.raw).arrayBuffer(),
        signal: AbortSignal.timeout(TIMEOUT_MS),
      });
      if (response.ok) return;
      problem = `the server answered ${response.status}`;
      if (response.status === 404 && !env.BACKUP_EMAIL) {
        const reply = (await response.text()).trim();
        // Only the mail server's own "no such user" is final. A 404 from anything else in between may pass.
        if (reply === "no such user") return message.setReject("550 5.1.1 No such address here");
      }
    } catch (error) {
      problem = `the server can't be reached (${error.name})`;
    }
    console.log(`Not delivered: ${problem}`);
    if (env.BACKUP_EMAIL) return message.forward(env.BACKUP_EMAIL);
    // Without a backup, a temporary failure makes the sender try again later, usually for days.
    throw new Error(problem);
  },
};
