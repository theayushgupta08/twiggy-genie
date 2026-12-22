// Cache only the offline fallback. Never cache profiles, chats, orders or auth.
const cacheName = "twiggy-offline-v1";
self.addEventListener("install", (event) =>
  event.waitUntil(
    caches
      .open(cacheName)
      .then((c) => c.add("/offline.html"))
      .then(() => self.skipWaiting()),
  ),
);
self.addEventListener("activate", (event) =>
  event.waitUntil(self.clients.claim()),
);
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (
    event.request.mode === "navigate" &&
    url.origin === location.origin &&
    !/^\/(api|mcp)(\/|$)/.test(url.pathname)
  )
    event.respondWith(
      fetch(event.request).catch(() => caches.match("/offline.html")),
    );
});
const copy = {
  ACCEPTED: "The kitchen accepted your order.",
  PREPARING: "Your food is cooking!",
  OUT_FOR_DELIVERY: "Your meal is on the way.",
  DELIVERED: "Your order arrived. Enjoy!",
  CANCELLED: "Your order has been cancelled.",
};
self.addEventListener("push", (event) => {
  const data = event.data?.json();
  if (
    !data ||
    !Object.hasOwn(copy, data.status) ||
    !/^[0-9a-f-]{36}$/.test(data.id)
  )
    return;
  event.waitUntil(
    self.registration.showNotification("Twiggy Genie", {
      body: copy[data.status],
      tag: "twiggy-" + data.id,
      renotify: true,
      icon: "/icon-192.png",
      data: { id: data.id },
    }),
  );
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = new URL(
    "/orders?order=" + encodeURIComponent(event.notification.data.id),
    location.origin,
  );
  event.waitUntil(self.clients.openWindow(url.href));
});
