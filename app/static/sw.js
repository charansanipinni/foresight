// Shows the incoming call while the page is closed.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("push", (e) => e.waitUntil((async () => {
  const { title, text, url } = e.data.json();
  const open = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
  if (open.some((c) => c.visibilityState === "visible" && new URL(c.url).pathname === new URL(url, self.location.origin).pathname)) return;  // it already rings there
  await self.registration.showNotification(title, {
    body: text, icon: "/icon.png", tag: "foresight", renotify: true, requireInteraction: true, data: url,
    vibrate: [900, 400, 900, 400, 900, 400, 900], actions: [{ action: "answer", title: "Answer" }],
  });
})()));
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    const open = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    const same = open.find((c) => new URL(c.url).pathname === new URL(e.notification.data, self.location.origin).pathname);
    return same ? same.focus() : self.clients.openWindow(e.notification.data);
  })());
});
