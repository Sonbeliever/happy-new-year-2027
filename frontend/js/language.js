(function () {
  const translations = {
    en: {
      heroTitle: "HAPPY NEW YEAR",
      heroSubtitle: "May the coming year open doors to peace, purpose, and meaningful growth.",
      createWish: "Create Your New Year Wish",
      explore: "Explore 2027",
      wishHeading: "Create a Personalized Wish"
    },
    ha: {
      heroTitle: "BARKA DA SABON SHEKARA",
      heroSubtitle: "Allah ya bamu zaman lafiya, manufa, da ci gaba mai amfani a wannan sabuwar shekara.",
      createWish: "Rubuta Sako na Sabon Shekara",
      explore: "Bincika 2027",
      wishHeading: "Rubuta Sako na Musamman"
    },
    ar: {
      heroTitle: "كل عام وأنتم بخير",
      heroSubtitle: "أتمنى أن يفتح العام القادم أبواب السلام والهدف والنمو المشرق.",
      createWish: "إنشاء تهنئة العام الجديد",
      explore: "استكشف عام 2027",
      wishHeading: "إنشاء تهنئة شخصية"
    }
  };

  const selector = document.querySelector("#language-select");
  const wishLanguage = document.querySelector("#wish-language");

  function applyLanguage(language) {
    const text = translations[language] || translations.en;
    document.querySelectorAll("[data-i18n]").forEach(element => {
      const key = element.dataset.i18n;
      if (text[key]) element.textContent = text[key];
    });
    document.documentElement.lang = language;
    document.body.dir = language === "ar" ? "rtl" : "ltr";
    if (wishLanguage) wishLanguage.value = language;
    localStorage.setItem("ny-language", language);
  }

  selector?.addEventListener("change", event => applyLanguage(event.target.value));
  const saved = localStorage.getItem("ny-language");
  if (saved && translations[saved]) {
    if (selector) selector.value = saved;
    applyLanguage(saved);
  }
})();
