(function () {
  const target = new Date("2027-01-01T00:00:00");
  const countdown = document.querySelector("#countdown");
  const nodes = {
    days: document.querySelector("#days"),
    hours: document.querySelector("#hours"),
    minutes: document.querySelector("#minutes"),
    seconds: document.querySelector("#seconds")
  };

  function celebrate() {
    if (!countdown) return;
    countdown.innerHTML = "<div style='width:auto;padding-inline:24px'><strong>2027</strong><span>Happy New Year</span></div>";
  }

  function tick() {
    const remaining = target.getTime() - Date.now();
    if (remaining <= 0) {
      celebrate();
      return;
    }
    const totalSeconds = Math.floor(remaining / 1000);
    nodes.days.textContent = String(Math.floor(totalSeconds / 86400)).padStart(2, "0");
    nodes.hours.textContent = String(Math.floor((totalSeconds % 86400) / 3600)).padStart(2, "0");
    nodes.minutes.textContent = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, "0");
    nodes.seconds.textContent = String(totalSeconds % 60).padStart(2, "0");
  }
  tick();
  setInterval(tick, 1000);
})();
