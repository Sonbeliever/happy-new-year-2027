(function () {
  const form = document.querySelector("#wish-form");
  const status = document.querySelector("#wish-status");
  const previewActions = document.querySelector("#preview-actions");
  let currentWish = null;
  let creationRequestId = null;

  function createRequestId() {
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

  function templates(wishCategory, recipientName, senderName, language) {
    const templatesByLanguage = {
      en: {
        success: `Dear ${recipientName}, may 2027 open clear paths to success, purpose, and meaningful achievements. With warm wishes, ${senderName}.`,
        happiness: `Dear ${recipientName}, may 2027 fill your days with happiness, peace, and moments worth remembering. Warm wishes, ${senderName}.`,
        health: `Dear ${recipientName}, may 2027 bring you strong health, renewed energy, and every reason to enjoy the journey. With care, ${senderName}.`,
        knowledge: `Dear ${recipientName}, may 2027 expand your knowledge, sharpen your wisdom, and lead you toward beneficial opportunities. With admiration, ${senderName}.`,
        provision: `Dear ${recipientName}, may 2027 bring lawful provision, wise stewardship, and abundant reasons to be grateful. Warmly, ${senderName}.`,
        love: `Dear ${recipientName}, may 2027 deepen your relationships and surround you with faithful, loving, and joyful connections. With love, ${senderName}.`,
        guidance: `Dear ${recipientName}, may 2027 protect you, guide your decisions, and keep you steady on the right path. Always, ${senderName}.`,
        blessings: `Dear ${recipientName}, may 2027 be a year of general blessings, peace, progress, and beautiful beginnings. Warm wishes, ${senderName}.`
      },
      ha: {
        success: `Da fatan alheri ga ${recipientName}, Allah ya kawo maka nasara, nishadi, da ci gaba mai amfani a 2027. Daga ${senderName}.`,
        happiness: `Da fatan alheri ga ${recipientName}, 2027 ya zama shekara ta farin ciki, zaman lafiya, da wasu abubuwan da za a tuna da su. Daga ${senderName}.`
      },
      ar: {
        success: `عزيزتي/عزيزي ${recipientName}، أتمنى أن يفتح عام 2027 أمامك آفاق النجاح والهدف والإنجازات المميزة. مع تحياتي، ${senderName}.`,
        happiness: `عزيزتي/عزيزي ${recipientName}، أتمنى أن يكون عام 2027 مليئاً بالسعادة والسلام واللحظات الجميلة التي تستحق الذكرى. تحياتي، ${senderName}.`
      }
    };
    const list = templatesByLanguage[language] || templatesByLanguage.en;
    return list[wishCategory] || list.success || templatesByLanguage.en[wishCategory];
  }

  function setPreview(data, message) {
    document.querySelector(".preview-recipient").textContent = `Dear ${data.recipientName},`;
    document.querySelector(".preview-message").textContent = message;
    document.querySelector(".preview-sender").textContent = `With warm wishes, ${data.senderName}`;
  }

  form?.addEventListener("submit", async event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form).entries());
    const message = templates(data.wishCategory, data.recipientName, data.senderName, data.language);
    setPreview(data, data.personalMessage ? `${message}\n\n${data.personalMessage}` : message);
    status.textContent = "Saving your wish...";
    const button = document.querySelector("#generate-button");
    button.disabled = true;

    try {
      creationRequestId = creationRequestId || createRequestId();
      if (!creationRequestId) {
        throw new Error("Secure request identification is unavailable.");
      }
      const response = await fetch(`${window.NewYearApp.API_BASE}/api/wishes`, {
        method: "POST",
        headers: { "Content-Type":"application/json" },
        body: JSON.stringify({
          senderName: data.senderName,
          recipientName: data.recipientName,
          recipientCategory: data.recipientCategory,
          language: data.language,
          wishCategory: data.wishCategory,
          personalMessage: data.personalMessage,
          requestId: creationRequestId,
          generatedMessage: data.personalMessage ? `${message}\n\n${data.personalMessage}` : message
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Could not save the wish");
      currentWish = { ...data, publicId: result.publicId, message: data.personalMessage ? `${message}\n\n${data.personalMessage}` : message };
      previewActions.hidden = false;
      status.textContent = "Your wish is ready to share.";
      window.showToast("Wish created");
      window.trackEvent?.("wish_created", { page_path:"/", wish_category:data.wishCategory });
    } catch (error) {
      status.textContent = "Preview ready. The server is unavailable, so this wish could not be saved yet.";
      previewActions.hidden = false;
      currentWish = { ...data, message: data.personalMessage ? `${message}\n\n${data.personalMessage}` : message };
      window.showToast(error.message);
    } finally {
      button.disabled = false;
    }
  });
  form?.addEventListener("input", () => {
    creationRequestId = null;
  });

  document.querySelector("#copy-wish")?.addEventListener("click", async () => {
    if (!currentWish) return;
    try {
      await navigator.clipboard.writeText(currentWish.message);
      window.showToast("Greeting copied");
    } catch {
      window.showToast("Copy is unavailable");
    }
  });

  document.querySelector("#share-whatsapp")?.addEventListener("click", () => {
    if (!currentWish) return;
    const shareUrl = currentWish.publicId
      ? `${location.origin}/w/${currentWish.publicId}`
      : location.href;
    const text = `${currentWish.message}\n\nOpen your animated greeting:\n${shareUrl}`;
    window.trackEvent?.("whatsapp_share_intent", { page_path:"/", wish_id:currentWish.publicId || null });
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
  });

  const goalsForm = document.querySelector("#goals-form");
  const goalsStatus = document.querySelector("#goals-status");
  goalsForm?.addEventListener("submit", async event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(goalsForm).entries());
    goalsStatus.textContent = "Saving your commitment...";
    try {
      const response = await fetch(`${window.NewYearApp.API_BASE}/api/goals`, {
        method:"POST",
        headers:{ "Content-Type":"application/json" },
        body:JSON.stringify({
          name:data.name,
          mainGoal:data.mainGoal,
          skillsToLearn:data.skills,
          habitsToDevelop:data.habits,
          personalCommitment:data.commitment
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Could not save your goals");
      goalsStatus.textContent = "Your 2027 commitment is saved. Return to it often and take the next small step.";
      window.trackEvent?.("goal_submitted", { page_path:"/" });
      goalsForm.reset();
    } catch (error) {
      goalsStatus.textContent = "Your goals could not be saved because the server is unavailable.";
      window.showToast(error.message);
    }
  });
})();
