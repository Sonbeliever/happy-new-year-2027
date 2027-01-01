(function () {
  const welcomeStage = document.querySelector("#welcome-stage");
  const letterStage = document.querySelector("#letter-stage");
  const continueButton = document.querySelector("#continue-to-letter");
  const envelope = document.querySelector("#envelope");
  const openButton = document.querySelector("#open-wish");
  const wishReveal = document.querySelector("#wish-reveal");
  const status = document.querySelector("#experience-status");
  const musicToggle = document.querySelector("#music-toggle");
  const audio = document.querySelector("#celebration-audio");
  const canvas = document.querySelector("#fireworks-canvas");
  const context = canvas?.getContext("2d");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let particles = [];
  let animationFrame = null;
  let audioUnavailable = false;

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

  function setUnavailableMusic() {
    audioUnavailable = true;
    musicToggle.disabled = true;
    musicToggle.textContent = "Sound unavailable";
    musicToggle.setAttribute("aria-pressed", "false");
    status.textContent = "The celebration audio could not be loaded.";
  }

  function updateMusicControl() {
    if (audioUnavailable) return;
    if (audio.paused) {
      musicToggle.textContent = "Play celebration sound";
      musicToggle.setAttribute("aria-pressed", "false");
      return;
    }
    musicToggle.textContent = audio.muted ? "Unmute sound" : "Mute sound";
    musicToggle.setAttribute("aria-pressed", String(audio.muted));
  }

  async function startMusic() {
    if (audioUnavailable || !audio.paused) return;
    try {
      await audio.play();
      audio.muted = false;
      updateMusicControl();
      status.textContent = "Celebration music is playing.";
    } catch (error) {
      if (audio.error) {
        setUnavailableMusic();
      } else {
        status.textContent = "Tap Play celebration sound to start the music.";
      }
    }
  }

  function startOnFirstInteraction(event) {
    if (!event.isTrusted || event.target === musicToggle) return;
    document.removeEventListener("pointerdown", startOnFirstInteraction, true);
    document.removeEventListener("keydown", startOnFirstInteraction, true);
    startMusic();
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

  audio.addEventListener("error", setUnavailableMusic);
  audio.addEventListener("play", updateMusicControl);
  audio.addEventListener("pause", updateMusicControl);
  musicToggle.addEventListener("click", async () => {
    if (audioUnavailable) return;
    if (audio.paused) {
      await startMusic();
      return;
    }
    audio.muted = !audio.muted;
    updateMusicControl();
    status.textContent = audio.muted ? "Celebration music muted." : "Celebration music is playing.";
  });

  audio.load();
  document.addEventListener("pointerdown", startOnFirstInteraction, true);
  document.addEventListener("keydown", startOnFirstInteraction, true);
  resizeCanvas();
  window.addEventListener("resize", resizeCanvas, { passive: true });
  celebrate();
})();
