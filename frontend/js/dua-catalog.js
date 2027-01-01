(function () {
  const list = document.querySelector("#dua-list");
  const sourceNote = document.querySelector("#dua-source-note");
  if (!list || !sourceNote) return;

  const language = ["en", "ha", "ar"].includes(localStorage.getItem("ny-language"))
    ? localStorage.getItem("ny-language")
    : "en";
  const labels = {
    en: {
      title: "Verified Quranic duas",
      intro: "Read selected supplications with their Arabic text and concise English or Hausa meanings.",
      loading: "Loading the dua collection...",
      meaning: "Meaning in English",
      source: "Quran.com source",
      sourceNote: "Meanings are concise paraphrases, not a replacement for the linked full translations."
    },
    ha: {
      title: "Addu'o'in Alkur'ani da aka tabbatar",
      intro: "Karanta wasu addu'o'i tare da rubutun Larabci da ma'anarsu a Hausa ko Turanci.",
      loading: "Ana loda tarin addu'o'in...",
      meaning: "Ma'ana a Hausa",
      source: "Asali a Quran.com",
      sourceNote: "Ma'anonin taƙaitattun fassara ne; duba cikakkiyar fassarar da ke mahaɗin."
    },
    ar: {
      title: "أدعية قرآنية موثقة",
      intro: "أدعية مختارة مع نصها العربي ومراجع موثوقة.",
      loading: "جارٍ تحميل الأدعية...",
      meaning: "English meaning",
      source: "المصدر في Quran.com",
      sourceNote: "المعاني الإنجليزية والهوساوية صياغات موجزة؛ راجع الترجمة الكاملة في المصدر."
    }
  };
  const copy = labels[language];
  document.querySelector("#dua-title").textContent = copy.title;
  document.querySelector("#dua-intro").textContent = copy.intro;
  document.querySelector("#dua-status").textContent = copy.loading;
  document.querySelector(".dua-catalog").dir = language === "ar" ? "rtl" : "ltr";
  sourceNote.textContent = copy.sourceNote;

  fetch(`${window.NewYearApp.API_BASE}/api/duas`)
    .then(response => {
      if (!response.ok) throw new Error("Could not load the dua collection.");
      return response.json();
    })
    .then(result => {
      if (!Array.isArray(result.duas) || !result.duas.length) {
        throw new Error("The dua collection is empty.");
      }
      list.replaceChildren();
      result.duas.forEach(dua => {
        const article = document.createElement("article");
        article.className = "dua-item";

        const reference = document.createElement("h2");
        reference.textContent = dua.reference;

        const arabic = document.createElement("p");
        arabic.className = "dua-arabic";
        arabic.lang = "ar";
        arabic.dir = "rtl";
        arabic.textContent = dua.arabic;

        article.append(reference, arabic);
        if (language !== "ar" && dua.meanings && dua.meanings[language]) {
          const meaningLabel = document.createElement("h3");
          meaningLabel.textContent = copy.meaning;
          const meaning = document.createElement("p");
          meaning.className = "dua-meaning";
          meaning.lang = language;
          meaning.textContent = dua.meanings[language];
          article.append(meaningLabel, meaning);
        }

        const source = document.createElement("a");
        source.href = dua.source_url;
        source.target = "_blank";
        source.rel = "noopener noreferrer";
        source.textContent = copy.source;
        article.append(source);
        list.append(article);
      });
    })
    .catch(error => {
      list.replaceChildren();
      const message = document.createElement("p");
      message.className = "create-status";
      message.setAttribute("role", "status");
      message.textContent = error instanceof Error
        ? error.message
        : "Could not load the dua collection.";
      list.append(message);
    });
})();
