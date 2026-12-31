(function () {
  const canvas = document.querySelector("#greeting-card");
  if (!canvas) return;
  const context = canvas.getContext("2d");
  const styleSelect = document.querySelector("#card-style");
  const recipientInput = document.querySelector("#card-recipient");
  const messageInput = document.querySelector("#card-message");
  const downloadButton = document.querySelector("#download-card");

  function wrapText(text, x, y, maxWidth, lineHeight, maxLines = 5) {
    const words = text.split(/\s+/);
    let line = "";
    let lineCount = 0;
    for (const word of words) {
      const test = line ? `${line} ${word}` : word;
      if (context.measureText(test).width > maxWidth && line) {
        context.fillText(line, x, y + lineCount * lineHeight);
        line = word;
        lineCount += 1;
        if (lineCount >= maxLines) return;
      } else {
        line = test;
      }
    }
    if (lineCount < maxLines) context.fillText(line, x, y + lineCount * lineHeight);
  }

  function drawCard() {
    const style = styleSelect.value;
    const recipient = recipientInput.value.trim() || "Someone special";
    const message = messageInput.value.trim() || "May 2027 bring you peace, purpose, and meaningful growth.";
    const backgrounds = {
      premium:["#08090d","#201a10"],
      minimal:["#eee7d8","#b9a98c"],
      islamic:["#071510","#17382a"],
      family:["#100b12","#402333"],
      friend:["#0b111d","#263653"],
      professional:["#0d1013","#2e343a"]
    };
    const [base, accent] = backgrounds[style];
    const gradient = context.createLinearGradient(0,0,1080,1350);
    gradient.addColorStop(0,base);
    gradient.addColorStop(1,accent);
    context.fillStyle = gradient;
    context.fillRect(0,0,1080,1350);

    context.strokeStyle = style === "minimal" ? "#7d6b50" : "#dfb45b";
    context.lineWidth = 4;
    context.strokeRect(55,55,970,1240);
    context.textAlign = "center";
    context.fillStyle = style === "minimal" ? "#2f2a22" : "#f6dda1";
    context.font = "700 74px Georgia";
    context.fillText("HAPPY NEW YEAR",540,260);
    context.font = "700 166px Georgia";
    context.fillText("2027",540,435);
    context.font = "600 48px Georgia";
    context.fillText(`For ${recipient}`,540,710);
    context.font = "44px Georgia";
    context.fillStyle = style === "minimal" ? "#514638" : "#f7f2e8";
    wrapText(message,540,815,820,62,5);
  }

  [styleSelect,recipientInput,messageInput].forEach(control =>
    control.addEventListener(control.tagName === "SELECT" ? "change" : "input", drawCard)
  );
  downloadButton.addEventListener("click", () => {
    drawCard();
    const link = document.createElement("a");
    link.download = "happy-new-year-2027-card.png";
    link.href = canvas.toDataURL("image/png");
    link.click();
    window.trackEvent?.("card_download", { page_path:"/" });
  });
  drawCard();
})();
