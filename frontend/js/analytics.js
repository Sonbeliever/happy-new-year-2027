(function () {
  const API_BASE = window.NewYearApp?.API_BASE || "http://localhost:5000";
  const visitorId = window.NewYearApp?.visitorId;

  async function trackEvent(eventType, metadata = {}) {
    try {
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
