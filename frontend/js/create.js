(function () {
  const categoryStep = document.querySelector("#category-step");
  const namesStep = document.querySelector("#names-step");
  const carouselStep = document.querySelector("#carousel-step");
  const stepIndicator = document.querySelector("#step-indicator");
  const categoryButtons = [...document.querySelectorAll(".category-choice")];
  const continueButton = document.querySelector("#continue-button");
  const backButton = document.querySelector("#back-button");
  const form = document.querySelector("#create-wish-form");
  const status = document.querySelector("#create-status");
  const generateButton = document.querySelector("#generate-button");
  const categoryText = document.querySelector("#chosen-category");
  const carouselIntro = document.querySelector("#carousel-intro");
  const wishCard = document.querySelector("#wish-card");
  const wishTheme = document.querySelector("#wish-theme");
  const wishTitle = document.querySelector("#wish-title");
  const wishRecipient = document.querySelector("#wish-recipient");
  const wishMessage = document.querySelector("#wish-message");
  const wishPersonalNote = document.querySelector("#wish-personal-note");
  const wishSender = document.querySelector("#wish-sender");
  const wishPosition = document.querySelector("#wish-position");
  const previousButton = document.querySelector("#previous-wish");
  const nextButton = document.querySelector("#next-wish");
  const createLinkButton = document.querySelector("#create-link-button");
  const editDetailsButton = document.querySelector("#edit-details-button");
  const selectionStatus = document.querySelector("#selection-status");
  const shareActions = document.querySelector("#share-actions");
  const shareStatus = document.querySelector("#share-status");
  const generatedLink = document.querySelector("#generated-link");
  const whatsappLink = document.querySelector("#whatsapp-link");
  const copyLinkButton = document.querySelector("#copy-link-button");
  const openWishLink = document.querySelector("#open-wish-link");
  const wishCategory = document.querySelector("#wish-category");
  const customInstructionsField = document.querySelector("#custom-instructions-field");
  const customInstructions = document.querySelector("#custom-instructions");
  let selectedCategory = null;
  let creator = null;
  let wishes = [];
  let currentIndex = 0;
  let savedWish = null;
  let creationRequestId = null;
  let pointerStartX = null;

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

  const categoryLabels = {
    family: "Family",
    loved_one: "Loved One",
    father: "Father",
    mother: "Mother",
    friend: "Friend",
    brother: "Brother",
    sister: "Sister",
    mentor: "Mentor",
    teacher: "Teacher",
    colleague: "Colleague",
    general: "General"
  };
  const wishCategoryLabels = {
    success: "Success and progress",
    wealth: "Wealth and blessings",
    health: "Good health and long life",
    protection: "Protection and guidance",
    family: "Marriage and family happiness",
    academic: "Academic success",
    career: "Career and business growth",
    blessings: "General New Year blessings",
    personal_dua: "Original personal supplication",
    custom: "Custom wish or supplication"
  };
  const visualThemes = {
    loved_one: { symbols: ["♥", "❦", "♥"], label: "romantic" },
    family: { symbols: ["⌂", "♥", "⌂"], label: "family" },
    father: { symbols: ["◆", "♜", "◆"], label: "father" },
    mother: { symbols: ["❀", "♥", "❀"], label: "mother" },
    friend: { symbols: ["★", "☺", "★"], label: "friend" },
    brother: { symbols: ["◆", "✦", "◆"], label: "brother" },
    sister: { symbols: ["❀", "✦", "❀"], label: "sister" },
    mentor: { symbols: ["✦", "↑", "✦"], label: "mentor" },
    teacher: { symbols: ["▣", "✦", "▣"], label: "teacher" },
    colleague: { symbols: ["◆", "✓", "◆"], label: "colleague" },
    general: { symbols: ["✦", "★", "✦"], label: "general" }
  };

  function getLanguage() {
    const language = localStorage.getItem("ny-language");
    return ["en", "ha", "ar"].includes(language) ? language : "en";
  }

  function updateWishCard() {
    const wish = wishes[currentIndex];
    if (!wish || !creator) return;
    const theme = visualThemes[selectedCategory] || visualThemes.general;
    wishCard.dataset.category = selectedCategory || "general";
    wishCard.dataset.arrangement = String(currentIndex % 3);
    wishCard.setAttribute("aria-label", `${theme.label} wish card, ${currentIndex + 1} of ${wishes.length}`);
    wishCard.querySelectorAll(".wish-decor").forEach((decor, index) => {
      decor.textContent = theme.symbols[index];
      decor.style.setProperty("--decor-delay", `${index * 140}ms`);
    });
    wishTheme.textContent = wish.style || wish.theme;
    wishTitle.textContent = wish.title;
    wishMessage.textContent = wish.message;
    wishPersonalNote.hidden = !["personal_dua", "custom"].includes(wishCategory.value);
    wishCard.dir = creator.language === "ar" ? "rtl" : "ltr";
    wishRecipient.textContent = creator.language === "ar"
      ? `إلى ${creator.recipientName}`
      : creator.language === "ha"
        ? `Ga ${creator.recipientName}`
        : `For ${creator.recipientName}`;
    wishSender.textContent = creator.language === "ar"
      ? `من ${creator.senderName}`
      : creator.language === "ha"
        ? `Daga ${creator.senderName}`
        : `With warm wishes, ${creator.senderName}`;
    wishPosition.textContent = `${currentIndex + 1} of ${wishes.length}`;
    previousButton.disabled = currentIndex === 0 || Boolean(savedWish);
    nextButton.disabled = currentIndex === wishes.length - 1 || Boolean(savedWish);
    createLinkButton.disabled = Boolean(savedWish);
    editDetailsButton.disabled = Boolean(savedWish);
  }

  categoryButtons.forEach(button => {
    button.addEventListener("click", () => {
      selectedCategory = button.dataset.category;
      categoryButtons.forEach(option => {
        const selected = option === button;
        option.setAttribute("aria-pressed", String(selected));
      });
      continueButton.disabled = false;
    });
  });

  continueButton.addEventListener("click", () => {
    if (!selectedCategory) return;
    categoryText.textContent = `A New Year wish for your ${categoryLabels[selectedCategory].toLowerCase()}.`;
    categoryStep.hidden = true;
    namesStep.hidden = false;
    stepIndicator.textContent = "Step 2 of 3";
    document.querySelector("#sender-name").focus();
  });

  backButton.addEventListener("click", () => {
    namesStep.hidden = true;
    categoryStep.hidden = false;
    stepIndicator.textContent = "Step 1 of 3";
    continueButton.focus();
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!form.reportValidity() || !selectedCategory) return;

    const formData = new FormData(form);
    creator = {
      senderName: formData.get("senderName").trim(),
      recipientName: formData.get("recipientName").trim(),
      language: getLanguage()
    };
    generateButton.disabled = true;
    status.textContent = "Creating six personalized wishes...";

    try {
      const response = await fetch(`${window.NewYearApp.API_BASE}/api/wishes/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          senderName: creator.senderName,
          recipientName: creator.recipientName,
          recipientCategory: selectedCategory,
          wishCategory: wishCategory.value,
          customInstructions: customInstructions.value.trim(),
          language: creator.language
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Could not generate your wishes.");
      if (!Array.isArray(result.wishes) || result.wishes.length !== 6 ||
          result.wishes.some(wish =>
            typeof wish.title !== "string" ||
            typeof wish.theme !== "string" ||
            typeof wish.message !== "string"
          ) ||
          new Set(result.wishes.map(wish => wish.message.trim())).size !== 6 ||
          new Set(result.wishes.map(wish => wish.title.trim().toLowerCase())).size !== 6) {
        throw new Error("The server returned an invalid set of wishes.");
      }
      wishes = result.wishes;
      currentIndex = 0;
      savedWish = null;
      selectionStatus.textContent = result.source === "gemini"
        ? "Personalized wishes created with Gemini."
        : "Using built-in wishes; AI generation is unavailable or not configured.";
      createLinkButton.textContent = "Create a link for this wish";
      carouselIntro.textContent = `Six ${wishCategoryLabels[wishCategory.value].toLowerCase()} wishes for your ${categoryLabels[selectedCategory].toLowerCase()}. Choose one to create a shareable link.`;
      namesStep.hidden = true;
      carouselStep.hidden = false;
      shareActions.hidden = true;
      stepIndicator.textContent = "Step 3 of 3";
      updateWishCard();
    } catch (error) {
      status.textContent = error instanceof Error
        ? `Your wishes could not be generated. ${error.message}`
        : "Your wishes could not be generated. Please try again.";
    } finally {
      generateButton.disabled = false;
    }
  });

  function updateCustomInstructionsVisibility() {
    const show = ["custom", "personal_dua"].includes(wishCategory.value);
    customInstructionsField.hidden = !show;
    customInstructions.required = wishCategory.value === "custom";
  }

  wishCategory.addEventListener("change", updateCustomInstructionsVisibility);
  updateCustomInstructionsVisibility();

  function moveWish(offset) {
    if (savedWish || wishCard.classList.contains("is-changing")) return;
    const nextIndex = currentIndex + offset;
    if (nextIndex < 0 || nextIndex >= wishes.length) return;
    wishCard.classList.add("is-changing");
    setTimeout(() => {
      currentIndex = nextIndex;
      creationRequestId = null;
      updateWishCard();
      wishCard.classList.remove("is-changing");
    }, 160);
  }

  previousButton.addEventListener("click", () => moveWish(-1));
  nextButton.addEventListener("click", () => moveWish(1));
  wishCard.addEventListener("pointerdown", event => {
    pointerStartX = event.clientX;
    wishCard.setPointerCapture(event.pointerId);
  });
  wishCard.addEventListener("pointerup", event => {
    if (pointerStartX === null) return;
    const distance = event.clientX - pointerStartX;
    pointerStartX = null;
    if (distance > 50) moveWish(-1);
    if (distance < -50) moveWish(1);
  });
  wishCard.addEventListener("pointercancel", () => {
    pointerStartX = null;
  });

  editDetailsButton.addEventListener("click", () => {
    if (savedWish) return;
    creationRequestId = null;
    carouselStep.hidden = true;
    namesStep.hidden = false;
    stepIndicator.textContent = "Step 2 of 3";
    document.querySelector("#sender-name").focus();
  });

  createLinkButton.addEventListener("click", async () => {
    const wish = wishes[currentIndex];
    if (!wish || !creator || savedWish) return;
    createLinkButton.disabled = true;
    previousButton.disabled = true;
    nextButton.disabled = true;
    selectionStatus.textContent = "Saving your selected wish...";

    try {
      creationRequestId = creationRequestId || createRequestId();
      if (!creationRequestId) {
        throw new Error("Secure request identification is unavailable.");
      }
      const response = await fetch(`${window.NewYearApp.API_BASE}/api/wishes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          senderName: creator.senderName,
          recipientName: creator.recipientName,
          recipientCategory: selectedCategory,
          language: creator.language,
          wishCategory: wishCategory.value,
          personalMessage: "",
          requestId: creationRequestId,
          cardNumber: currentIndex + 1,
          generatedMessage: `${wish.title}\n${wish.message}`
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Could not save your selected wish.");
      if (!/^[a-f0-9]{32}$/.test(result.publicId || "")) {
        throw new Error("The server returned an invalid greeting link.");
      }

      savedWish = new URL(`/w/${result.publicId}`, location.origin).href;
      generatedLink.value = savedWish;
      openWishLink.href = savedWish;
      whatsappLink.href = `https://wa.me/?text=${encodeURIComponent(
        `${wish.message}\n\nOpen your New Year greeting:\n${savedWish}`
      )}`;
      selectionStatus.textContent = "";
      shareStatus.textContent = "Your selected wish is saved. Share its unique link or open the greeting.";
      shareActions.hidden = false;
      createLinkButton.textContent = "Link created";
      updateWishCard();
    } catch (error) {
      selectionStatus.textContent = error instanceof Error
        ? `The wish could not be saved. ${error.message}`
        : "The wish could not be saved. Please try again.";
      createLinkButton.disabled = false;
      previousButton.disabled = currentIndex === 0;
      nextButton.disabled = currentIndex === wishes.length - 1;
    }
  });

  copyLinkButton.addEventListener("click", async () => {
    if (!savedWish) return;
    try {
      await navigator.clipboard.writeText(savedWish);
      shareStatus.textContent = "Greeting link copied.";
    } catch {
      shareStatus.textContent = "Could not access the clipboard. Select and copy the link above.";
      generatedLink.focus();
      generatedLink.select();
    }
  });
})();
