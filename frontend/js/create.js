(function () {
  const categoryStep = document.querySelector("#category-step");
  const namesStep = document.querySelector("#names-step");
  const stepIndicator = document.querySelector("#step-indicator");
  const categoryButtons = [...document.querySelectorAll(".category-choice")];
  const continueButton = document.querySelector("#continue-button");
  const backButton = document.querySelector("#back-button");
  const form = document.querySelector("#create-wish-form");
  const status = document.querySelector("#create-status");
  const submitButton = document.querySelector("#generate-button");
  const categoryText = document.querySelector("#chosen-category");
  let selectedCategory = null;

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

  const relationshipWishes = {
    family: "May the year ahead bring your family peace, closeness, and many moments to treasure.",
    loved_one: "May the year ahead bring you joy, warmth, and beautiful moments together.",
    father: "May the year ahead bring you health, peace, and the happiness you have given to others.",
    mother: "May the year ahead return your kindness with joy, comfort, and beautiful days.",
    friend: "May the year ahead bring new adventures, laughter, and more memories to share.",
    brother: "May the year ahead bring you strength, happiness, and exciting new opportunities.",
    sister: "May the year ahead bring you joy, confidence, and every opportunity to shine.",
    mentor: "May the year ahead bring you continued success and the appreciation you deserve.",
    teacher: "May the year ahead bring you fulfillment and the joy of seeing your work make a difference.",
    colleague: "May the year ahead bring rewarding opportunities and success in all you do.",
    general: "May the year ahead bring peace, purpose, and meaningful new beginnings."
  };

  function getLanguage() {
    const language = localStorage.getItem("ny-language");
    return ["en", "ha", "ar"].includes(language) ? language : "en";
  }

  function createMessage(sender, recipient, language) {
    if (language === "ha") {
      return `Barka da sabuwar shekara, ${recipient}! Allah ya sa 2027 ta kawo lafiya, albarka, zaman lafiya, da ci gaba mai amfani. Daga ${sender}.`;
    }
    if (language === "ar") {
      return `كل عام وأنت بخير يا ${recipient}! أتمنى أن يحمل عام 2027 السلام والبركة والفرح والنجاح. مع أطيب التمنيات، ${sender}.`;
    }
    return `Dear ${recipient}, ${relationshipWishes[selectedCategory]} Warm wishes, ${sender}.`;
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
    stepIndicator.textContent = "Step 2 of 2";
    document.querySelector("#sender-name").focus();
  });

  backButton.addEventListener("click", () => {
    namesStep.hidden = true;
    categoryStep.hidden = false;
    stepIndicator.textContent = "Step 1 of 2";
    continueButton.focus();
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!form.reportValidity() || !selectedCategory) return;

    const formData = new FormData(form);
    const senderName = formData.get("senderName").trim();
    const recipientName = formData.get("recipientName").trim();
    const language = getLanguage();
    submitButton.disabled = true;
    status.textContent = "Creating your greeting...";

    try {
      const response = await fetch(`${window.NewYearApp.API_BASE}/api/wishes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          senderName,
          recipientName,
          recipientCategory: selectedCategory,
          language,
          wishCategory: "blessings",
          personalMessage: "",
          generatedMessage: createMessage(senderName, recipientName, language)
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Could not save your greeting.");
      if (!/^[a-f0-9]{32}$/.test(result.publicId || "")) {
        throw new Error("The server returned an invalid greeting link.");
      }
      window.location.assign(`/w/${result.publicId}`);
    } catch (error) {
      status.textContent = error instanceof Error
        ? `Your greeting could not be saved. ${error.message}`
        : "Your greeting could not be saved. Please try again.";
      submitButton.disabled = false;
    }
  });
})();
