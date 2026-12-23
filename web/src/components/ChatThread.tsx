import { useRef, useEffect, useState, type MutableRefObject } from "react";
import Markdown from "react-markdown";
import type { Lang } from "../i18n/strings";
import { t, PRESET_QUESTIONS } from "../i18n/strings";
import { detectLanguage } from "../utils/detectLanguage";
import { fetchRelevance } from "../api/client";
import "./ChatThread.css";

export type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  sources?: Record<string, unknown>[];
};

type Props = {
  lang: Lang;
  messages: ChatMessage[];
  isStreaming: boolean;
  suggestion: string; // grey suggested reply, "" when there is none
  onSend: (text: string) => void;
  onTranslate: (messageIndex: number) => void;
  translatingIndex: number | null;
  contextEmbeddingRef: MutableRefObject<number[] | null>;
};

export function ChatThread({
  lang,
  messages,
  isStreaming,
  suggestion,
  onSend,
  onTranslate,
  translatingIndex,
  contextEmbeddingRef,
}: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const [input, setInput] = useState("");
  const [relevanceScore, setRelevanceScore] = useState<number | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout>>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  // Debounced relevance scoring — fires 300ms after the user stops typing
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    const text = input.trim();
    if (text.length < 3) {
      setRelevanceScore(null);
      return;
    }
    debounceRef.current = setTimeout(() => {
      fetchRelevance(text, contextEmbeddingRef.current)
        // Only read the conversation context here. Writing it back would mix
        // half-typed text into the context of the next question.
        .then((r) => setRelevanceScore(r.score))
        .catch(() => setRelevanceScore(null));
    }, 300);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [input, contextEmbeddingRef]);

  const presets = PRESET_QUESTIONS[lang];
  const lastIdx = messages.length - 1;

  const MAX_CHARS = 200;
  const charsLeft = MAX_CHARS - input.length;
  const isOverLimit = charsLeft < 0;

  // On-topic meter: 8 blocks. Scores run about 0.05–0.30, so 0.30 fills all of them.
  const METER_BLOCKS = 8;
  const filledBlocks =
    relevanceScore === null
      ? 0
      : Math.max(1, Math.min(METER_BLOCKS, Math.round((relevanceScore / 0.3) * METER_BLOCKS)));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = input.trim() || suggestion; // Enter on an empty line accepts the suggestion
    if (!q || isStreaming || isOverLimit) return;
    setInput("");
    setRelevanceScore(null);
    onSend(q);
  };

  return (
    <div className="chat-thread">
      {/* Message list — or centered preset cards when the chat is empty */}
      <div className="chat-thread__messages">
        {messages.length === 0 ? (
          <div className="chat-thread__presets-wrap">
            <div className="chat-thread__presets" role="list">
              {presets.map((q) => (
                <button
                  key={q}
                  type="button"
                  className="chat-thread__chip"
                  disabled={isStreaming}
                  onClick={() => !isStreaming && onSend(q)}
                >
                  <span aria-hidden="true">▸ </span>
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, idx) => (
          <div
            key={idx}
            className={`chat-thread__msg chat-thread__msg--${msg.role}`}
          >
            <div className="chat-thread__bubble">
              {msg.role === "user" ? (
                <p className="chat-thread__user-text">
                  <span className="chat-thread__sign" aria-hidden="true">❯ </span>
                  {msg.content}
                </p>
              ) : (
                <>
                  {msg.content ? (
                    // Render assistant text as Markdown
                    // While streaming, CSS adds a blinking block at the end of the text
                    <div className={`chat-thread__md${isStreaming && idx === lastIdx ? " chat-thread__md--streaming" : ""}`}>
                      <Markdown>{msg.content}</Markdown>
                    </div>
                  ) : isStreaming && idx === lastIdx ? (
                    // Show "Thinking…" while waiting for the first chunk
                    <p className="chat-thread__thinking">{t("thinking", lang)}</p>
                  ) : null}

                  {/* Sources: a small box with numbered titles, as in the design */}
                  {msg.sources && msg.sources.length > 0 && (
                    <div className="chat-thread__sources">
                      <div>{t("sources", lang)}</div>
                      <ol>
                        {msg.sources.map((s, i) => {
                          const title = (s.title as string) || "Source";
                          const url = s.url as string | undefined;
                          return (
                            <li key={i}>
                              <span className="chat-thread__source-num">[{i + 1}]</span>{" "}
                              {url?.trim() ? (
                                <a href={url} target="_blank" rel="noreferrer">{title}</a>
                              ) : (
                                title
                              )}
                            </li>
                          );
                        })}
                      </ol>
                    </div>
                  )}

                  {/* Translate button — only shown when message language differs from UI language */}
                  {msg.role === "assistant" &&
                    msg.content &&
                    !(isStreaming && idx === lastIdx) &&
                    translatingIndex !== idx && (
                      <div className="chat-thread__actions">
                        {(() => {
                          const dl = detectLanguage(msg.content);
                          const show =
                            dl !== "unknown" && dl !== lang;
                          if (!show) return null;
                          return (
                            <button
                              type="button"
                              className="chat-thread__translate"
                              onClick={() => onTranslate(idx)}
                            >
                              {t("translate_button", lang)}
                            </button>
                          );
                        })()}
                      </div>
                    )}

                  {/* "Thinking…" spinner while translation is in progress */}
                  {translatingIndex === idx && (
                    <p className="chat-thread__thinking">{t("thinking", lang)}</p>
                  )}
                </>
              )}
            </div>
          </div>
          ))
        )}
        {/* Invisible anchor — scrolled into view after each update */}
        <div ref={bottomRef} />
      </div>

      {/* Text input + send button */}
      <form className="chat-thread__composer" onSubmit={handleSubmit}>
        <span className="chat-thread__sign" aria-hidden="true">❯</span>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            // Tab puts the suggestion in the line, ready to edit
            if (e.key === "Tab" && !e.shiftKey && !input && suggestion) {
              e.preventDefault();
              setInput(suggestion);
            }
          }}
          placeholder={suggestion || t("chat_placeholder", lang)}
          disabled={isStreaming}
          aria-label={t("chat_placeholder", lang)}
          aria-describedby="suggestion-hint"
        />
        <span id="suggestion-hint" className="chat-thread__hint">
          {!input && suggestion && <>
            <span className="visually-hidden">{suggestion}. </span>
            {t("suggestion_hint", lang)}
          </>}
        </span>

        {/* On-topic meter: always shown; fills in the accent colour while you type */}
        <span className="chat-thread__meter" title={t("on_topic_hint", lang)}>
          {t("on_topic", lang)}{" "}
          <span className="chat-thread__meter-on">{"▮".repeat(filledBlocks)}</span>
          {"▯".repeat(METER_BLOCKS - filledBlocks)}
          <span className="visually-hidden">
            {" "}{filledBlocks}/{METER_BLOCKS}
          </span>
        </span>

        {/* Characters left: only shown near the limit */}
        {charsLeft <= 40 && (
          <span className={`chat-thread__count${isOverLimit ? " chat-thread__count--over" : ""}`}>
            {charsLeft} {t("chars_left", lang)}
          </span>
        )}

        <button type="submit" disabled={isStreaming || !(input.trim() || suggestion) || isOverLimit}>
          {t("send", lang)} ⏎
        </button>
      </form>
    </div>
  );
}
