import { useState } from "react";
import type { Lang } from "../i18n/strings";
import { t } from "../i18n/strings";
import { BROWSE, type BrowseItem } from "../profile";
import "./Browse.css";

type Props = {
  lang: Lang;
  disabled: boolean; // true while an answer is streaming
  onAsk: (question: string) => void;
};

// Left column on desktop, a sideways-scrolling strip on phones.
// Items come from BROWSE in profile.ts.
export function Browse({ lang, disabled, onAsk }: Props) {
  // Groups (like Projects) start open
  const [closed, setClosed] = useState<Record<string, boolean>>({});

  const renderItem = (item: BrowseItem, nested = false) => {
    const key = item.label.en;
    const label = (
      <>
        {item.label[lang]}
        {item.file && <span className="browse__file">{item.file}</span>}
      </>
    );
    const cls = `browse__item${nested ? " browse__item--nested" : ""}`;

    if (item.children) {
      const open = !closed[key];
      return (
        <li key={key} className="browse__group">
          <button
            type="button"
            className={cls}
            aria-expanded={open}
            onClick={() => setClosed((c) => ({ ...c, [key]: open }))}
          >
            <span aria-hidden="true">{open ? "▾ " : "▸ "}</span>
            {label}
          </button>
          {open && <ul>{item.children.map((child) => renderItem(child, true))}</ul>}
        </li>
      );
    }
    if (item.href) {
      const external = !item.href.startsWith("mailto:");
      return (
        <li key={key}>
          <a className={cls} href={item.href} {...(external ? { target: "_blank", rel: "noreferrer" } : {})}>
            {label}
          </a>
        </li>
      );
    }
    return (
      <li key={key}>
        <button
          type="button"
          className={cls}
          disabled={disabled}
          onClick={() => item.ask && onAsk(item.ask[lang])}
        >
          {label}
        </button>
      </li>
    );
  };

  return (
    <nav className="browse" aria-label={t("browse", lang)}>
      <div className="browse__title">{t("browse", lang)}</div>
      <ul>{BROWSE.map((item) => renderItem(item))}</ul>
    </nav>
  );
}
