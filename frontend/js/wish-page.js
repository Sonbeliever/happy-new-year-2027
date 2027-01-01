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
  playWelcomeAudio();
})();
