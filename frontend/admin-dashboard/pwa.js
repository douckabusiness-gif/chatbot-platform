/**
 * PWA Install + Push Notifications helper
 * Include this in any page to enable PWA features.
 */

(function () {
  // Register Service Worker
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/admin/sw.js").catch(() => {
      // Silently fail — PWA features optional
    });
  }

  // Install prompt
  let deferredPrompt = null;

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredPrompt = e;

    // Show install button
    const installBtn = document.getElementById("pwa-install-btn");
    if (installBtn) {
      installBtn.style.display = "flex";
      installBtn.addEventListener("click", async () => {
        if (!deferredPrompt) return;
        deferredPrompt.prompt();
        const { outcome } = await deferredPrompt.userChoice;
        if (outcome === "accepted") {
          installBtn.style.display = "none";
        }
        deferredPrompt = null;
      });
    }
  });

  window.addEventListener("appinstalled", () => {
    deferredPrompt = null;
  });

  // Push notification subscription
  window.subscribeToPush = async function () {
    if (!("Notification" in window) || !("PushManager" in window)) {
      console.warn("Push notifications non supportées");
      return null;
    }

    const permission = await Notification.requestPermission();
    if (permission !== "granted") return null;

    const registration = await navigator.serviceWorker.ready;
    let subscription = await registration.pushManager.getSubscription();

    if (!subscription) {
      const vapidPublicKey = window.PWA_VAPID_KEY || "";
      if (!vapidPublicKey) {
        console.warn("VAPID key not configured");
        return null;
      }

      subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(vapidPublicKey),
      });
    }

    return subscription;
  };

  window.unsubscribeFromPush = async function () {
    const registration = await navigator.serviceWorker.ready;
    const subscription = await registration.pushManager.getSubscription();
    if (subscription) {
      await subscription.unsubscribe();
    }
  };

  function urlBase64ToUint8Array(base64String) {
    const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
      outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
  }

  // Offline detection
  window.addEventListener("online", () => {
    document.body.classList.remove("offline");
    const banner = document.getElementById("offline-banner");
    if (banner) banner.style.display = "none";
  });

  window.addEventListener("offline", () => {
    document.body.classList.add("offline");
    const banner = document.getElementById("offline-banner");
    if (banner) banner.style.display = "block";
  });
})();
