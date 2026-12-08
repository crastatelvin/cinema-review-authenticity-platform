"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Language = "en" | "hi";

const STRINGS: Record<Language, Record<string, string>> = {
  en: {
    "nav.home": "Home",
    "nav.dashboard": "Dashboard",
    "nav.new": "New analysis",
    "nav.compare": "Compare",
    "nav.settings": "Settings",
    "nav.methodology": "Methodology",
    "nav.benchmark": "Benchmark",
    "nav.status": "Status",
    "nav.signin": "Sign in",
    "home.title": "Is this film's review buzz real?",
    "home.lead": "Search an Indian or global title, or paste a review page URL. Cineverity collects cross-platform reviews, measures coordination and manipulation signals, and returns an explainable risk score per platform and per review.",
    "home.placeholder": "e.g. Jawan, or https://www.bookmyshow.com/movies/...",
    "home.analyze": "Analyze",
    "home.starting": "Starting…",
    "home.try": "Try:",
    "home.pick": "Which film did you mean?",
    "home.eyebrow": "Review Authenticity Intelligence",
    "home.stats.signals": "signals S1–S12",
    "home.stats.ci": "confidence interval on every score",
    "home.stats.sources": "platforms in the source planner",
    "home.stats.lang": "UI languages, EN & हिंदी",
    "home.how.eyebrow": "How it works",
    "home.how.title": "From a title to evidence",
    "home.step1.t": "Resolve",
    "home.step1.d": "Name or URL becomes a canonical film — poster, year, language — with a confirm step when ambiguous.",
    "home.step2.t": "Collect",
    "home.step2.d": "Per-source fetches with coverage recorded. Blocked sources are disclosed, never silently dropped.",
    "home.step3.t": "Score",
    "home.step3.d": "Per-review signals roll up to per-platform and overall risk — divergence is a signal, not a penalty.",
    "home.step4.t": "Explain",
    "home.step4.d": "Every number traces to stored reviews, evidence spans, and a bootstrap confidence interval.",
    "home.signals.eyebrow": "Signal taxonomy",
    "home.signals.title": "Twelve lenses on authenticity",
    "home.cta.title": "Start with a title you already suspect",
    "home.cta.lead": "The first analysis takes under a minute. Coverage and confidence travel with every score.",
    "home.cta.start": "Start an analysis",
    "home.cta.method": "Read the methodology",
    "dashboard.title": "Dashboard",
    "dashboard.empty": "No runs yet. Start your first analysis.",
    "dashboard.new_run": "New analysis",
    "login.title": "Sign in",
    "login.email": "Email address",
    "login.send": "Send magic link",
    "login.sent": "Check your inbox for the sign-in link.",
    "login.token": "Sign-in token",
    "login.verify": "Verify & sign in",
    "login.devhint": "On a development deployment the token is returned in the response and shown here so you can sign in without email.",
    "common.loading": "Loading…",
    "common.error": "Something went wrong",
    "dashboard.risk": "Risk",
    "dashboard.band": "Band",
    "dashboard.coverage": "Coverage",
    "dashboard.created": "Created",
    "dashboard.view": "View",
    "wizard.title": "New analysis",
    "wizard.lead": "Enter a movie name or review-page URL. We will resolve the title, preview the source plan, then start the run.",
    "wizard.plan": "Source plan preview",
    "wizard.launch": "Start analysis",
    "compare.title": "Compare runs",
    "compare.lead": "Enter up to five run IDs (comma-separated), e.g. 12, 7.",
    "compare.load": "Load comparison",
    "compare.delta": "Δ vs first",
    "settings.title": "Settings",
    "settings.orgs": "Organizations",
    "settings.keys": "API keys",
    "settings.keyname": "Key name",
    "settings.create": "Create key",
    "settings.created": "Copy this key now — it is shown only once.",
    "settings.revoke": "Revoke",
    "settings.signinfirst": "Sign in to manage organizations and API keys.",
  },
  hi: {
    "nav.home": "होम",
    "nav.dashboard": "डैशबोर्ड",
    "nav.new": "नया विश्लेषण",
    "nav.compare": "तुलना करें",
    "nav.settings": "सेटिंग्स",
    "nav.methodology": "कार्यप्रणाली",
    "nav.benchmark": "बेंचमार्क",
    "nav.status": "स्थिति",
    "nav.signin": "साइन इन करें",
    "home.title": "क्या इस फिल्म की समीक्षाओं का शोर असली है?",
    "home.lead": "भारतीय या वैश्विक फिल्म का नाम खोजें, या समीक्षा पृष्ठ का URL डालें। Cineverity क्रॉस-प्लेटफ़ॉर्म समीक्षाएँ इकट्ठा करता है, समन्वय और हेरफेर के संकेत मापता है, और प्रति प्लेटफ़ॉर्म व प्रति समीक्षा समझाया जा सकने वाला जोखिम स्कोर देता है।",
    "home.placeholder": "जैसे: Jawan, या https://www.bookmyshow.com/movies/...",
    "home.analyze": "विश्लेषण करें",
    "home.starting": "शुरू हो रहा है…",
    "home.try": "आज़माएँ:",
    "home.pick": "आपका मतलब कौन सी फिल्म से है?",
    "home.eyebrow": "समीक्षा प्रामाणिकता बुद्धिमत्ता",
    "home.stats.signals": "संकेत S1–S12",
    "home.stats.ci": "हर स्कोर के साथ विश्वास अंतराल",
    "home.stats.sources": "स्रोत योजनाकार में प्लेटफ़ॉर्म",
    "home.stats.lang": "UI भाषाएँ, EN और हिंदी",
    "home.how.eyebrow": "यह कैसे काम करता है",
    "home.how.title": "शीर्षक से साक्ष्य तक",
    "home.step1.t": "हल करें",
    "home.step1.d": "नाम या URL एक कैनोनिकल फिल्म बनता है — पोस्टर, वर्ष, भाषा — अस्पष्टता पर पुष्टि चरण के साथ।",
    "home.step2.t": "इकट्ठा करें",
    "home.step2.d": "प्रति-स्रोत फ़ेच, कवरेज दर्ज। अवरोधित स्रोत छिपाए नहीं जाते, घोषित किए जाते हैं।",
    "home.step3.t": "स्कोर करें",
    "home.step3.d": "प्रति-समीक्षा संकेत प्रति-प्लेटफ़ॉर्म और समग्र जोखिम में बदलते हैं — विचलन एक संकेत है, दंड नहीं।",
    "home.step4.t": "समझाएँ",
    "home.step4.d": "हर संख्या संग्रहीत समीक्षाओं, साक्ष्य अंशों और बूटस्ट्रैप विश्वास अंतराल तक जाती है।",
    "home.signals.eyebrow": "संकेत वर्गीकरण",
    "home.signals.title": "प्रामाणिकता पर बारह दृष्टियाँ",
    "home.cta.title": "किसी ऐसे शीर्षक से शुरू करें जिस पर आपको संदेह है",
    "home.cta.lead": "पहला विश्लेषण एक मिनट से कम समय लेता है। कवरेज और विश्वास हर स्कोर के साथ चलते हैं।",
    "home.cta.start": "विश्लेषण शुरू करें",
    "home.cta.method": "कार्यप्रणाली पढ़ें",
    "dashboard.title": "डैशबोर्ड",
    "dashboard.empty": "अभी कोई रन नहीं है। पहला विश्लेषण शुरू करें।",
    "dashboard.new_run": "नया विश्लेषण",
    "login.title": "साइन इन करें",
    "login.email": "ईमेल पता",
    "login.send": "मैजिक लिंक भेजें",
    "login.sent": "साइन-इन लिंक के लिए अपना इनबॉक्स देखें।",
    "login.token": "साइन-इन टोकन",
    "login.verify": "सत्यापित करें और साइन इन करें",
    "login.devhint": "विकास तैनाती पर टोकन प्रतिक्रिया में लौटाया जाता है और ईमेल के बिना साइन इन करने के लिए यहाँ दिखाया जाता है।",
    "common.loading": "लोड हो रहा है…",
    "common.error": "कुछ गलत हो गया",
    "dashboard.risk": "जोखिम",
    "dashboard.band": "बैंड",
    "dashboard.coverage": "कवरेज",
    "dashboard.created": "बनाया गया",
    "dashboard.view": "देखें",
    "wizard.title": "नया विश्लेषण",
    "wizard.lead": "फिल्म का नाम या समीक्षा-पृष्ठ URL डालें। हम शीर्षक हल करेंगे, स्रोत योजना का पूर्वावलोकन दिखाएँगे, फिर रन शुरू करेंगे।",
    "wizard.plan": "स्रोत योजना पूर्वावलोकन",
    "wizard.launch": "विश्लेषण शुरू करें",
    "compare.title": "रन तुलना करें",
    "compare.lead": "पाँच तक रन ID डालें (अल्पविराम से अलग), जैसे 12, 7।",
    "compare.load": "तुलना लोड करें",
    "compare.delta": "पहले से Δ",
    "settings.title": "सेटिंग्स",
    "settings.orgs": "संगठन",
    "settings.keys": "API कुंजियाँ",
    "settings.keyname": "कुंजी का नाम",
    "settings.create": "कुंजी बनाएँ",
    "settings.created": "इस कुंजी को अभी कॉपी करें — यह केवल एक बार दिखाई जाती है।",
    "settings.revoke": "रद्द करें",
    "settings.signinfirst": "संगठन और API कुंजियाँ प्रबंधित करने के लिए साइन इन करें।",
  },
};

const LanguageContext = createContext<{ lang: Language; t: (key: string) => string; toggle: () => void }>({
  lang: "en",
  t: (key: string) => STRINGS.en[key] ?? key,
  toggle: () => {},
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Language>("en");

  useEffect(() => {
    const saved = window.localStorage.getItem("cineverity-lang");
    if (saved === "hi" || saved === "en") setLang(saved);
  }, []);

  const toggle = () => {
    setLang((prev) => {
      const next = prev === "en" ? "hi" : "en";
      window.localStorage.setItem("cineverity-lang", next);
      return next;
    });
  };

  const t = (key: string) => STRINGS[lang][key] ?? STRINGS.en[key] ?? key;
  return <LanguageContext.Provider value={{ lang, t, toggle }}>{children}</LanguageContext.Provider>;
}

export function useI18n() {
  return useContext(LanguageContext);
}
