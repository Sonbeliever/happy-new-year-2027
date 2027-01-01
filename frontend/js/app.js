const API_BASE = document.body.dataset.apiBase || location.origin;
window.NewYearApp = { API_BASE, visitorId: null };
window.NewYearApp.visitorTrackingReady = (async () => {
  try {
    const response = await fetch(`${API_BASE}/api/visitor-analytics/status`, {
      cache: "no-store"
    });
    if (!response.ok) throw new Error("Visitor analytics status is unavailable.");
    const { enabled } = await response.json();
    if (enabled !== true) {
      localStorage.removeItem("ny-visitor");
      return false;
    }

    let visitorId = localStorage.getItem("ny-visitor");
    if (!visitorId || !/^[0-9a-f-]{36}$/i.test(visitorId)) {
      visitorId = crypto.randomUUID();
      localStorage.setItem("ny-visitor", visitorId);
    }
    window.NewYearApp.visitorId = visitorId;
    return true;
  } catch {
    try {
      localStorage.removeItem("ny-visitor");
    } catch {
      // Storage may be unavailable in private browsing.
    }
    return false;
  }
})();

const toast = document.querySelector("#toast");
function showToast(message) {
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.remove("show"), 2600);
}
window.showToast = showToast;

const navWrap = document.querySelector(".nav-wrap");
window.addEventListener("scroll", () => navWrap?.classList.toggle("scrolled", window.scrollY > 20), { passive:true });

const menuToggle = document.querySelector(".menu-toggle");
const navLinks = document.querySelector("#nav-links");
menuToggle?.addEventListener("click", () => {
  const open = navLinks.classList.toggle("open");
  menuToggle.setAttribute("aria-expanded", String(open));
});

document.querySelectorAll("section, .glass-card, .growth-card").forEach(element => element.classList.add("reveal"));
const observer = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add("visible");
      observer.unobserve(entry.target);
    }
  });
}, { threshold:0.08 });
document.querySelectorAll(".reveal").forEach(element => observer.observe(element));

const effectsToggle = document.querySelector("#effects-toggle");
const savedEffects = localStorage.getItem("ny-effects");
if (savedEffects === "off") document.body.classList.add("effects-off");
function updateEffectsButton() {
  const off = document.body.classList.contains("effects-off");
  effectsToggle?.setAttribute("aria-pressed", String(off));
  if (effectsToggle) effectsToggle.textContent = off ? "Effects off" : "Effects on";
}
updateEffectsButton();
effectsToggle?.addEventListener("click", () => {
  document.body.classList.toggle("effects-off");
  localStorage.setItem("ny-effects", document.body.classList.contains("effects-off") ? "off" : "on");
  updateEffectsButton();
});

const canvas = document.querySelector("#particle-canvas");
if (canvas && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const context = canvas.getContext("2d");
  let particles = [];
  function resizeCanvas() {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = window.innerWidth * ratio;
    canvas.height = window.innerHeight * ratio;
    canvas.style.width = `${window.innerWidth}px`;
    canvas.style.height = `${window.innerHeight}px`;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
  }
  function createParticles() {
    particles = Array.from({ length: Math.min(55, Math.floor(window.innerWidth / 22)) }, () => ({
      x: Math.random() * window.innerWidth,
      y: Math.random() * window.innerHeight,
      radius: Math.random() * 1.2 + 0.3,
      speed: Math.random() * 0.12 + 0.03,
      drift: (Math.random() - 0.5) * 0.08,
      alpha: Math.random() * 0.42 + 0.12
    }));
  }
  function drawParticles() {
    context.clearRect(0, 0, window.innerWidth, window.innerHeight);
    particles.forEach(particle => {
      particle.y -= particle.speed;
      particle.x += particle.drift;
      if (particle.y < -4) particle.y = window.innerHeight + 4;
      if (particle.x < -4) particle.x = window.innerWidth + 4;
      if (particle.x > window.innerWidth + 4) particle.x = -4;
      context.beginPath();
      context.fillStyle = `rgba(223, 180, 91, ${particle.alpha})`;
      context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
      context.fill();
    });
    if (!document.body.classList.contains("effects-off")) requestAnimationFrame(drawParticles);
  }
  resizeCanvas();
  createParticles();
  drawParticles();
  window.addEventListener("resize", () => { resizeCanvas(); createParticles(); });
}

document.querySelectorAll(".copy-button").forEach(button => {
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      showToast("Copied to your clipboard");
    } catch {
      showToast("Copy is unavailable in this browser");
    }
  });
});

document.querySelectorAll(".appreciation-card").forEach(button => {
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.appreciation);
      showToast(`${button.textContent.trim()} appreciation copied`);
    } catch {
      showToast("Copy is unavailable in this browser");
    }
  });
});
