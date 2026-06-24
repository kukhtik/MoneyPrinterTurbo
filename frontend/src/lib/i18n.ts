import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import HttpBackend from "i18next-http-backend";

i18n
  .use(HttpBackend)
  .use(initReactI18next)
  .init({
    lng: localStorage.getItem("storybeam_lang") ?? "en",
    fallbackLng: "en",
    supportedLngs: ["en", "ru"],
    ns: ["translation"],
    defaultNS: "translation",
    backend: {
      loadPath: "/i18n/{{lng}}.json",
    },
    interpolation: {
      escapeValue: false, // React already escapes
    },
    react: {
      // false: never throw a promise during render (fast nav while a locale
      // loads no longer blanks the app via the top-level Suspense fallback).
      useSuspense: false,
    },
  });

export default i18n;
