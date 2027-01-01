(function () {
  const welcomeStage = document.querySelector("#welcome-stage");
  const letterStage = document.querySelector("#letter-stage");
  const continueButton = document.querySelector("#continue-to-letter");
  const envelope = document.querySelector("#envelope");
  const openButton = document.querySelector("#open-wish");
  const wishReveal = document.querySelector("#wish-reveal");
  const status = document.querySelector("#experience-status");
  const audioToggle = document.querySelector("#audio-toggle");
  const welcomeAudio = document.querySelector("#welcome-audio");
  const letterAudio = document.querySelector("#letter-audio");
  const visitPrivacy = document.querySelector("#visit-privacy");
  const allowVisitIp = document.querySelector("#allow-visit-ip");
  const declineVisitIp = document.querySelector("#decline-visit-ip");
  const canvas = document.querySelector("#fireworks-canvas");
  const context = canvas?.getContext("2d");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let particles = [];
  let animationFrame = null;
  let audioMuted = false;
  let welcomeHasPlayed = false;
  let welcomePlayPromise = null;
  let letterPlayPromise = null;
  let letterHasOpened = false;
  let visitId = null;
  let visitRequest = Promise.resolve(false);
  let ipConsentPending = false;

  function resizeCanvas() {
    if (!canvas || !context) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
    canvas.width = window.innerWidth * ratio;
    canvas.height = window.innerHeight * ratio;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
  }

  function createBurst(x, y) {
    for (let index = 0; index < 34; index += 1) {
      const angle = Math.random() * Math.PI * 2;
      const speed = Math.random() * 2.4 + 0.6;
      particles.push({
        x,
        y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        life: 1,
        radius: Math.random() * 2 + 1
      });
    }
  }

  function animateFireworks() {
    if (!context || !canvas) return;
    if (reducedMotion.matches || document.body.classList.contains("effects-off")) {
      particles = [];
      context.clearRect(0, 0, window.innerWidth, window.innerHeight);
      animationFrame = null;
      return;
    }

    context.clearRect(0, 0, window.innerWidth, window.innerHeight);
    particles = particles.filter(particle => particle.life > 0);
    particles.forEach(particle => {
      particle.x += particle.vx;
      particle.y += particle.vy;
      particle.vy += 0.018;
      particle.life -= 0.012;
      context.beginPath();
      context.fillStyle = `rgba(246, 221, 161, ${particle.life})`;
      context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
      context.fill();
    });

    if (particles.length) {
      animationFrame = window.requestAnimationFrame(animateFireworks);
    } else {
      animationFrame = null;
    }
  }

  function celebrate() {
    if (!context || reducedMotion.matches || document.body.classList.contains("effects-off")) return;
    createBurst(window.innerWidth * 0.28, window.innerHeight * 0.3);
    createBurst(window.innerWidth * 0.72, window.innerHeight * 0.26);
    if (animationFrame === null) animateFireworks();
  }

  function updateAudioControl() {
    audioToggle.classList.toggle("is-muted", audioMuted);
    audioToggle.setAttribute("aria-label", audioMuted ? "Unmute sound" : "Mute sound");
    audioToggle.setAttribute("title", audioMuted ? "Unmute sound" : "Mute sound");
    audioToggle.setAttribute("aria-pressed", String(audioMuted));
    welcomeAudio.muted = audioMuted;
    letterAudio.muted = audioMuted;
  }

  function playWelcomeAudio() {
    if (audioMuted || welcomeHasPlayed || !letterStage.hidden || welcomePlayPromise) return;
    welcomePlayPromise = welcomeAudio.play()
      .then(() => {
        welcomeHasPlayed = true;
        welcomePlayPromise = null;
      })
      .catch(error => {
        welcomePlayPromise = null;
        if (error.name !== "NotAllowedError" && error.name !== "AbortError") {
          status.textContent = "The welcome celebration sound could not be played.";
        }
      });
  }

  function playLetterAudio() {
    if (audioMuted || !letterHasOpened || !letterAudio.paused || letterPlayPromise) return;
    letterPlayPromise = letterAudio.play()
      .then(() => {
        letterPlayPromise = null;
      })
      .catch(error => {
        letterPlayPromise = null;
        if (error.name !== "NotAllowedError" && error.name !== "AbortError") {
          status.textContent = "The letter soundtrack could not be played.";
        }
      });
  }

  function createUuid() {
    if (!window.crypto) return "";
    if (window.crypto.randomUUID) return window.crypto.randomUUID();
    if (!window.crypto.getRandomValues) return "";
    const bytes = new Uint8Array(16);
    window.crypto.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    return Array.from(bytes, byte => byte.toString(16).padStart(2, "0"))
      .join("")
      .replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
  }

  function getVisitorSessionId() {
    let storage;
    try {
      storage = window.sessionStorage;
      const existing = storage.getItem("new-year-visitor-session");
      if (existing && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(existing)) {
        return existing;
      }
      const generated = createUuid();
      if (generated) storage.setItem("new-year-visitor-session", generated);
      return generated;
    } catch {
      return "";
    }
  }

  async function startRecipientVisitTracking() {
    if (document.body.dataset.visitTracking !== "true") return;
    if (!await (window.NewYearApp?.visitorTrackingReady || Promise.resolve(false))) {
      return;
    }
    try {
      visitId = createUuid();
      const anonymousVisitorId = window.NewYearApp?.visitorId;
      if (!visitId || !anonymousVisitorId) return;
      visitPrivacy.hidden = false;
      const sessionId = getVisitorSessionId();
      const apiBase = window.NewYearApp?.API_BASE || window.location.origin;
      visitRequest = fetch(`${apiBase}/api/wishes/${document.body.dataset.publicId}/visits`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ visitId, sessionId, anonymousVisitorId }),
        keepalive: true
      }).then(response => response.ok).catch(() => false);
    } catch {
      visitRequest = Promise.resolve(false);
      status.textContent = "Visit reporting is unavailable; your greeting is unaffected.";
    }
  }

  async function allowIpForVisit() {
    if (!visitId || ipConsentPending) return;
    ipConsentPending = true;
    allowVisitIp.disabled = true;
    const visitRecorded = await visitRequest;
    if (!visitRecorded) {
      status.textContent = "Visit reporting is unavailable; your greeting is unaffected.";
      allowVisitIp.disabled = false;
      ipConsentPending = false;
      return;
    }
    try {
      const apiBase = window.NewYearApp?.API_BASE || window.location.origin;
      const response = await fetch(
        `${apiBase}/api/wishes/${document.body.dataset.publicId}/visits/${visitId}/ip-consent`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ consent: true }),
          keepalive: true
        }
      );
      if (!response.ok) throw new Error("Could not save IP consent.");
      visitPrivacy.hidden = true;
    } catch {
      status.textContent = "Your greeting is available, but the IP preference could not be saved.";
      allowVisitIp.disabled = false;
    } finally {
      ipConsentPending = false;
    }
  }

  function onExistingInteraction(event) {
    if (!event.isTrusted || event.target.closest?.("#audio-toggle")) return;
    if (letterHasOpened) {
      playLetterAudio();
    } else {
      playWelcomeAudio();
    }
  }

  function transitionToLetter() {
    welcomeStage.classList.add("is-leaving");
    window.setTimeout(() => {
      welcomeStage.hidden = true;
      welcomeStage.classList.remove("is-leaving");
      letterStage.hidden = false;
      letterStage.classList.add("stage-enter");
      openButton.focus();
      window.setTimeout(() => letterStage.classList.remove("stage-enter"), 650);
    }, 220);
  }

  function openLetter() {
    if (envelope.classList.contains("open")) return;
    letterHasOpened = true;
    welcomeAudio.pause();
    welcomeAudio.currentTime = 0;
    playLetterAudio();
    envelope.classList.add("open");
    openButton.hidden = true;
    celebrate();
    window.setTimeout(() => {
      wishReveal.hidden = false;
      wishReveal.classList.add("visible");
      wishReveal.scrollIntoView({
        behavior: reducedMotion.matches ? "auto" : "smooth",
        block: "center"
      });
      wishReveal.querySelector("h2").focus();
      status.textContent = "Your special letter is open.";
    }, reducedMotion.matches ? 50 : 850);
  }

  continueButton.addEventListener("click", transitionToLetter);
  openButton.addEventListener("click", openLetter);
  envelope.addEventListener("click", openLetter);
  envelope.addEventListener("keydown", event => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openLetter();
    }
  });

  audioToggle.addEventListener("click", () => {
    audioMuted = !audioMuted;
    updateAudioControl();
    if (!audioMuted) {
      if (letterHasOpened) playLetterAudio();
      else playWelcomeAudio();
    }
  });
  allowVisitIp.addEventListener("click", allowIpForVisit);
  declineVisitIp.addEventListener("click", () => {
    visitPrivacy.hidden = true;
  });

  welcomeAudio.addEventListener("error", () => {
    status.textContent = "The welcome celebration sound could not be loaded.";
  });
  letterAudio.addEventListener("error", () => {
    status.textContent = "The letter soundtrack could not be loaded.";
  });

  updateAudioControl();
  document.addEventListener("pointerdown", onExistingInteraction, true);
  document.addEventListener("keydown", onExistingInteraction, true);
  resizeCanvas();
  window.addEventListener("resize", resizeCanvas, { passive: true });
  celebrate();
  startRecipientVisitTracking();
  playWelcomeAudio();
})();
