// Notifications only. Caches nothing but this device's own notification token.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
const show = (title, body, hash, tag) => self.registration.showNotification(title, { body, icon: "/assets/icon-192.png", badge: "/assets/icon-192.png", tag, data: { hash } });
// The push itself is empty: what is new is asked of our own server, so nobody in between reads it.
self.addEventListener("push", (e) => e.waitUntil((async () => {
  const kept = await (await caches.open("correio")).match("/push-token"), token = kept && await kept.text();
  let d = null;
  try { const r = await fetch("/api/news?t=" + encodeURIComponent(token || "")); if (r.ok) d = await r.json(); } catch { /* the phone may be unreachable */ }
  if (!d) return show(tr("Mail"), tr("There is something new in your mail."), "#/inbox", "news");
  try { d.unread ? await navigator.setAppBadge?.(d.unread) : await navigator.clearAppBadge?.(); } catch { /* not supported */ }
  const looking = (await self.clients.matchAll({ type: "window", includeUncontrolled: true })).some((c) => c.focused);
  if (!looking) for (const n of d.items) await show(n.title, n.body, n.hash, "n" + n.n);
})()));
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const hash = (e.notification.data && e.notification.data.hash) || "#/inbox";
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((all) => {
    if (!all.length) return self.clients.openWindow("/" + hash);
    all[0].postMessage({ hash });
    return all[0].focus();
  }));
});
