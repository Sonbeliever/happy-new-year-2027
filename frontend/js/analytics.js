(function () {
  const API_BASE = window.NewYearApp?.API_BASE || "http://localhost:5000";
  const visitorTrackingReady = window.NewYearApp?.visitorTrackingReady
    || Promise.resolve(false);

  async function trackEvent(eventType, metadata = {}) {
    try {
      if (!await visitorTrackingReady) return;
      const visitorId = window.NewYearApp?.visitorId;
      if (!visitorId) return;
      await fetch(`${API_BASE}/api/events`, {
        method:"POST",
        headers:{ "Content-Type":"application/json" },
        body:JSON.stringify({
          anonymousVisitorId:visitorId,
          eventType,
          pagePath:location.pathname,
          metadata
        })
      });
    } catch {
      // Analytics must never interrupt the visitor experience.
    }
  }
  window.trackEvent = trackEvent;
  trackEvent("homepage_visit");
})();
