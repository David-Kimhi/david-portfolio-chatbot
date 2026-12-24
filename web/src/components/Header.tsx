import type { Lang } from "../i18n/strings";
import { t } from "../i18n/strings";
import { PROFILE } from "../profile";
import "./Header.css";

export type Theme = "light" | "dark";

type Props = {
  lang: Lang;
  onLangChange: (lang: Lang) => void;
  theme: Theme;
  onToggleTheme: () => void;
  onOpenSettings: () => void;
};

export function Header({ lang, onLangChange, theme, onToggleTheme, onOpenSettings }: Props) {
  return (
    <header className="app-header">
      {/* Who this is, in plain words first; the terminal tag is small and last */}
      <div className="app-header__who">
        <h1 className="app-header__name">{PROFILE.name[lang]}</h1>
        <span className="app-header__role">{PROFILE.role[lang]}</span>
        <span className="app-header__prompt" dir="ltr">
          {PROFILE.prompt}
          <span className="blink-cursor" aria-hidden="true" />
        </span>
      </div>

      <div className="app-header__actions">
        {PROFILE.cvUrl && (
          <a className="app-header__btn app-header__btn--main" href={PROFILE.cvUrl} target="_blank" rel="noreferrer">
            {t("download_cv", lang)} ↓
          </a>
        )}
        {PROFILE.contactUrl && (
          <a className="app-header__btn" href={PROFILE.contactUrl} target="_blank" rel="noreferrer">
            {t("contact", lang)}
          </a>
        )}

        {/* Language: two small toggle buttons (wide screens) */}
        {(["en", "he"] as const).map((l) => (
          <button
            key={l}
            type="button"
            className="app-header__btn app-header__btn--small app-header__btn--wide-only"
            aria-pressed={lang === l}
            onClick={() => onLangChange(l)}
          >
            {l}
          </button>
        ))}

        {/* Phones: one button that switches to the other language */}
        <button
          type="button"
          className="app-header__btn app-header__btn--small app-header__btn--phone-only"
          onClick={() => onLangChange(lang === "en" ? "he" : "en")}
          lang={lang === "en" ? "he" : "en"}
        >
          {lang === "en" ? "עב" : "en"}
        </button>

        {/* Light / dark: shows the mode you would switch to */}
        <button
          type="button"
          className="app-header__btn app-header__btn--small"
          onClick={onToggleTheme}
          aria-label={t(theme === "dark" ? "theme_to_light" : "theme_to_dark", lang)}
          title={t(theme === "dark" ? "theme_to_light" : "theme_to_dark", lang)}
        >
          {theme === "dark" ? "☀" : "☾"}
        </button>

        {/* Gear: opens the settings / admin drawer */}
        <button
          type="button"
          className="app-header__btn app-header__btn--small"
          onClick={onOpenSettings}
          aria-label={t("settings", lang)}
          title={t("settings", lang)}
        >
          ⚙
        </button>
      </div>
    </header>
  );
}
