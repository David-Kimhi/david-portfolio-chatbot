import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { t, type Lang } from "../i18n/strings";
import en from "./en.md?raw"; // the bot answers privacy questions from this same file
import he from "./he.md?raw";
import "./PrivacyPage.css";

const TEXT: Record<Lang, string> = { en, he };

// The page at /privacy. /privacy?lang=he opens it in Hebrew.
export function PrivacyPage() {
  const [lang, setLang] = useState<Lang>(
    new URLSearchParams(window.location.search).get("lang") === "he" ? "he" : "en",
  );

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "he" ? "rtl" : "ltr";
    document.title = t("privacy", lang);
    const theme = localStorage.getItem("theme");
    if (theme) document.documentElement.dataset.theme = theme;
  }, [lang]);

  // Every "## question" starts a section: first line is the question, the rest is the answer
  const [intro, ...sections] = TEXT[lang].split(/^## /m);
  const questions = sections.map((s) => {
    const [question, ...answer] = s.split("\n");
    return { question, answer: answer.join("\n") };
  });

  return (
    <main className="privacy">
      <nav className="privacy__top">
        <a href="/">{t("back_to_chat", lang)}</a>
        <button type="button" onClick={() => setLang(lang === "he" ? "en" : "he")}>
          {lang === "he" ? "English" : "עברית"}
        </button>
      </nav>
      <h1>{t("privacy", lang)}</h1>
      <Markdown>{intro}</Markdown>
      <ol className="privacy__index">
        {questions.map((q, i) => (
          <li key={i}><a href={`#q${i + 1}`}>{q.question}</a></li>
        ))}
      </ol>
      {questions.map((q, i) => (
        <section key={i} id={`q${i + 1}`}>
          <h2>{q.question}</h2>
          <Markdown>{q.answer}</Markdown>
        </section>
      ))}
    </main>
  );
}
