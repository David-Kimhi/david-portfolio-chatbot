import { useCallback, useEffect, useRef, useState } from "react";
import type { Lang } from "./i18n/strings";
import { t } from "./i18n/strings";
import {
  getStoredJwt,
  setStoredJwt,
  streamNdjson,
  RateLimitError,
} from "./api/client";
import { Header, type Theme } from "./components/Header";
import { AdminDrawer } from "./components/AdminDrawer";
import { Browse } from "./components/Browse";
import { ChatThread, type ChatMessage } from "./components/ChatThread";
import "./App.css";

export default function App() {
  // Global state
  const [lang, setLang] = useState<Lang>("en");
  const [settingsOpen, setSettingsOpen] = useState(false);
  // Light/dark: the visitor's saved choice, else their device setting
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = localStorage.getItem("theme");
    if (saved === "light" || saved === "dark") return saved;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });
  const [jwt, setJwt] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [translatingIndex, setTranslatingIndex] = useState<number | null>(null);

  // Conversation context — the blended embedding returned by the backend
  const contextEmbeddingRef = useRef<number[] | null>(null);
  // The last exchange, sent with the next question so "yes" makes sense
  const previousRef = useRef<{ question: string; answer_end: string; suggestion: string } | null>(null);
  // Grey suggested reply shown in the empty input
  const [suggestion, setSuggestion] = useState("");

  // Load saved JWT from sessionStorage on first render
  useEffect(() => {
    setJwt(getStoredJwt());
  }, []);

  // Apply the theme to <html> (index.css reads data-theme) and remember it
  const toggleTheme = useCallback(() => {
    setTheme((current) => {
      const next = current === "dark" ? "light" : "dark";
      localStorage.setItem("theme", next);
      return next;
    });
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  // Sync page lang/dir/title whenever language changes
  useEffect(() => {
    document.documentElement.lang = lang === "he" ? "he" : "en";
    document.documentElement.dir = lang === "he" ? "rtl" : "ltr";
    document.title = t("app_title", lang);
  }, [lang]);

  // Called when user submits a question
  const handleSend = useCallback(
    async (question: string) => {
      const q = question.trim();
      if (!q || isStreaming) return;

      // Append user message + empty assistant placeholder immediately
      setMessages((m) => [
        ...m,
        { role: "user", content: q },
        { role: "assistant", content: "", sources: [] },
      ]);
      setIsStreaming(true);
      setSuggestion("");

      let full = "";
      let nextSuggestion = "";
      let sources: Record<string, unknown>[] = [];

      try {
        for await (const ev of streamNdjson(
          "/api/ask/stream",
          {
            question: q,
            context_embedding: contextEmbeddingRef.current,
            previous: previousRef.current,
          },
          jwt,
        )) {
          if (ev.type === "chunk") full += ev.data;
          else if (ev.type === "sources") {
            sources = ev.data;
            nextSuggestion = ev.suggestion ?? "";
            if (ev.context_embedding) {
              contextEmbeddingRef.current = ev.context_embedding;
            }
          } else if (ev.type === "error") throw new Error(ev.data);

          // Update the last (assistant) message in real time
          setMessages((m) => {
            const next = [...m];
            const last = next[next.length - 1];
            if (last?.role === "assistant") {
              next[next.length - 1] = {
                ...last,
                content: full,
                sources: [...sources],
              };
            }
            return next;
          });
        }
        previousRef.current = { question: q, answer_end: full.slice(-600), suggestion: nextSuggestion };
        setSuggestion(nextSuggestion);
      } catch (err) {
        // Show a specific message for rate limiting, generic for everything else
        const msg = err instanceof RateLimitError
          ? t("rate_limited", lang)
          : t("stream_error", lang);
        setMessages((m) => {
          const next = [...m];
          const last = next[next.length - 1];
          if (last?.role === "assistant") {
            next[next.length - 1] = { ...last, content: msg, sources: [] };
          }
          return next;
        });
      } finally {
        setIsStreaming(false);
      }
    },
    [isStreaming, jwt, lang],
  );

  // Called when user clicks the translate button on an assistant message
  const handleTranslate = useCallback(
    async (messageIndex: number) => {
      const msg = messages[messageIndex];
      if (!msg || msg.role !== "assistant" || !msg.content.trim()) return;

      setTranslatingIndex(messageIndex);
      let full = "";
      try {
        // Stream translation from /api/translate/stream, target = current UI language
        for await (const ev of streamNdjson(
          "/api/translate/stream",
          { text: msg.content, target_lang: lang },
          jwt,
        )) {
          if (ev.type === "chunk") full += ev.data;
          else if (ev.type === "error") throw new Error(ev.data);
        }
        // Replace the message content with translated text
        setMessages((m) =>
          m.map((x, i) =>
            i === messageIndex ? { ...x, content: full || msg.content } : x,
          ),
        );
      } catch {
        setMessages((m) =>
          m.map((x, i) =>
            i === messageIndex ? { ...x, content: t("stream_error", lang) } : x,
          ),
        );
      } finally {
        setTranslatingIndex(null);
      }
    },
    [messages, lang, jwt],
  );

  // Persist JWT to sessionStorage whenever it changes
  const onJwtChange = (token: string | null) => {
    setJwt(token);
    setStoredJwt(token);
  };

  return (
    <div className="app">
      <Header
        lang={lang}
        onLangChange={setLang}
        theme={theme}
        onToggleTheme={toggleTheme}
        onOpenSettings={() => setSettingsOpen(true)}
      />
      <div className="app__body">
      <Browse lang={lang} disabled={isStreaming} onAsk={handleSend} />
      <main className="app__main">
        <ChatThread
          lang={lang}
          messages={messages}
          isStreaming={isStreaming}
          suggestion={suggestion}
          onSend={handleSend}
          onTranslate={handleTranslate}
          translatingIndex={translatingIndex}
          contextEmbeddingRef={contextEmbeddingRef}
        />
      </main>
      </div>
      {/* Slide-in admin panel for login + document ingestion */}
      <AdminDrawer
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        lang={lang}
        onLangChange={setLang}
        jwt={jwt}
        onJwtChange={onJwtChange}
      />
    </div>
  );
}
