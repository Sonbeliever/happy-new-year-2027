THEMES = {
    "en": [
        "Heartfelt blessings",
        "Guidance and protection",
        "Success and beneficial knowledge",
        "Health and halal provision",
        "Family, happiness and peace",
        "Inspiration and personal growth",
    ],
    "ha": [
        "Alheri da albarka",
        "Shiriya da kariya",
        "Nasara da ilimi mai amfani",
        "Lafiya da arzikin halal",
        "Iyali, farin ciki da zaman lafiya",
        "Kwazo da ci gaban kai",
    ],
    "ar": [
        "البركات الصادقة",
        "الهداية والحماية",
        "النجاح والعلم النافع",
        "الصحة والرزق الحلال",
        "الأسرة والسعادة والسلام",
        "الإلهام والنمو الشخصي",
    ],
}

THEME_MESSAGES = {
    "en": [
        "May 2027 bring you steady blessings, grateful moments, and new reasons to smile.",
        "May you find clarity in your decisions, feel safe and supported through challenges, and move forward with confidence.",
        "May curiosity lead you to useful knowledge, and may your efforts open doors to success.",
        "May you enjoy good health, balanced days, and halal provision to pursue what matters to you.",
        "May your home and closest relationships be filled with understanding, laughter, and peace.",
        "May your plans grow through steady discipline, patient effort, healthy habits, and the courage to begin again.",
    ],
    "ha": [
        "Ina yi muku fatan samun alheri, godiya, da sababbin dalilan farin ciki a 2027.",
        "Ina yi muku fatan samun shiriya da kariya, goyon baya a lokacin kalubale, da kwarin gwiwar ci gaba.",
        "Ina yi muku fatan samun ilimi mai amfani da nasara sakamakon kokarinku.",
        "Ina yi muku fatan samun lafiya, daidaito, da arzikin halal don cimma abubuwan da suka dame ku.",
        "Ina yi muku fatan samun fahimtar juna, dariya, da zaman lafiya a cikin iyali da dangantakarku.",
        "Ina yi muku fatan cimma tsare-tsarenku ta hanyar jajircewa, hakuri, kyawawan halaye, da karfin guiwar sake farawa.",
    ],
    "ar": [
        "أتمنى لك في عام 2027 الخير ولحظات تستحق الامتنان وأسبابًا جديدة للفرح.",
        "أتمنى لك الهداية والحماية والدعم عند التحديات والثقة في خطواتك.",
        "أتمنى أن يقودك الفضول إلى علم نافع وأن تفتح جهودك أبواب النجاح.",
        "أتمنى لك صحة جيدة وأيامًا متوازنة ورزقًا حلالًا يعينك على ما تهتم به.",
        "أتمنى أن تمتلئ أسرتك وعلاقاتك القريبة بالتفاهم والضحك والسلام.",
        "أتمنى أن تنمو خططك بالانضباط والصبر والعادات الطيبة والشجاعة للبدء من جديد.",
    ],
}

RELATIONSHIP_NOTES = {
    "en": {
        "family": "I am grateful for the warmth we share.",
        "loved_one": "Your presence adds so much joy to my life.",
        "father": "I appreciate your wisdom and steady support.",
        "mother": "Your care and kindness mean so much to me.",
        "friend": "I treasure the laughter and memories we share.",
        "brother": "I am glad to have you as my brother.",
        "sister": "I am grateful for the joy and kindness you bring.",
        "mentor": "Your guidance has helped me grow.",
        "teacher": "Thank you for the knowledge and encouragement you share.",
        "colleague": "I value your teamwork and support.",
        "general": "I am glad to celebrate this new year with you.",
    },
    "ha": {
        "family": "Ina godiya da soyayya da zumuncin da muke rabawa.",
        "loved_one": "Kasancewarku a rayuwata yana kawo min farin ciki.",
        "father": "Ina godiya da hikimarku da goyon bayanku.",
        "mother": "Kulawa da alherinku suna da muhimmanci a gare ni.",
        "friend": "Ina daraja dariya da kyawawan abubuwan da muke rabawa.",
        "brother": "Ina farin cikin kasancewa tare da kai.",
        "sister": "Ina godiya da farin ciki da kirkin da kike kawowa.",
        "mentor": "Jagorancinku ya taimaka min in ci gaba.",
        "teacher": "Na gode da ilimi da karfafawar da kuke bayarwa.",
        "colleague": "Ina daraja hadin kai da taimakonku.",
        "general": "Ina farin cikin taya ku murnar sabuwar shekara.",
    },
    "ar": {
        "family": "أقدّر الروابط الدافئة التي تجمعنا.",
        "loved_one": "وجودك في حياتي يضيف إليها الكثير من الفرح.",
        "father": "أقدّر حكمتك ودعمك الثابت.",
        "mother": "أقدّر رعايتك ولطفك كثيرًا.",
        "friend": "أعتز بالضحكات والذكريات التي نتشاركها.",
        "brother": "يسعدني أنك أخي.",
        "sister": "أقدّر الفرح واللطف اللذين تضيفهما إلى حياتي.",
        "mentor": "لقد ساعدني توجيهك على النمو.",
        "teacher": "أشكرك على المعرفة والتشجيع اللذين تقدمهما.",
        "colleague": "أقدّر تعاونك ودعمك.",
        "general": "يسعدني أن أشاركك الاحتفال بالعام الجديد.",
    },
}

GREETINGS = {
    "en": "Dear",
    "ha": "Ga",
    "ar": "إلى",
}

CLOSINGS = {
    "en": "With warm wishes",
    "ha": "Da fatan alheri",
    "ar": "مع أطيب التمنيات",
}


def generate_wishes(sender, recipient, recipient_category, language):
    relationship_note = RELATIONSHIP_NOTES[language][recipient_category]
    return [
        {
            "id": f"{language}-{index + 1}",
            "theme": theme,
            "message": (
                f"{GREETINGS[language]} {recipient}, {relationship_note} "
                f"{theme_message} {CLOSINGS[language]}, {sender}."
            ),
        }
        for index, (theme, theme_message) in enumerate(
            zip(THEMES[language], THEME_MESSAGES[language])
        )
    ]
