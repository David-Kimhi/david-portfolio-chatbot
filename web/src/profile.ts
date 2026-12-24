// Who this portfolio is about. Change these to make the app your own.
// A link left empty hides its button.
type Text = { en: string; he: string };

export const PROFILE = {
  name: { en: "David Kimhi", he: "דוד קמחי" },
  role: { en: "Software Engineer · Backend & Data", he: "מהנדס תוכנה · Backend ודאטה" },
  prompt: "david@portfolio:~$", // the small terminal-style tag next to the name
  cvUrl: "", // e.g. "/cv.pdf" or a Google Drive link
  contactUrl: "mailto:radakdk@gmail.com",
};

// The BROWSE menu. Each item either asks the chat a question or opens a link.
// "file" is the small grey name shown after the label (just for the look).
export type BrowseItem = {
  label: Text;
  file?: string;
  ask?: Text;
  href?: string;
  children?: BrowseItem[];
};

export const BROWSE: BrowseItem[] = [
  {
    label: { en: "About me", he: "עליי" },
    file: "about.md",
    ask: { en: "Who is David? Give a short introduction.", he: "מי זה דוד? תן הקדמה קצרה." },
  },
  {
    label: { en: "CV", he: "קורות חיים" },
    file: "cv.pdf",
    ...(PROFILE.cvUrl
      ? { href: PROFILE.cvUrl }
      : { ask: { en: "Summarize David's CV shortly", he: "סכם את קורות החיים של דוד בקצרה" } }),
  },
  {
    label: { en: "Projects", he: "פרויקטים" },
    children: [
      {
        label: { en: "Sport Scheduler", he: "Sport Scheduler" },
        ask: { en: "Tell me about the Sport Scheduler project", he: "ספר לי על הפרויקט Sport Scheduler" },
      },
      {
        label: { en: "SafePay Notifier", he: "SafePay Notifier" },
        ask: { en: "Tell me about the SafePay Notifier project", he: "ספר לי על הפרויקט SafePay Notifier" },
      },
      {
        label: { en: "This chatbot", he: "הצ׳אטבוט הזה" },
        ask: { en: "How was this portfolio chatbot built?", he: "איך נבנה הצ׳אטבוט הזה?" },
      },
    ],
  },
  {
    label: { en: "Posts", he: "פוסטים" },
    ask: { en: "What has David written about in his LinkedIn posts?", he: "על מה דוד כתב בפוסטים שלו בלינקדאין?" },
  },
  {
    label: { en: "Privacy", he: "פרטיות" },
    file: "privacy.md",
    ask: { en: "What is this chat's privacy policy?", he: "מה מדיניות הפרטיות של הצ׳אט הזה?" },
  },
  {
    label: { en: "Contact", he: "יצירת קשר" },
    file: "contact.sh",
    href: PROFILE.contactUrl,
  },
];
