import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App.tsx";
import { PrivacyPage } from "./privacy/PrivacyPage";
import "./index.css";

// Mount the React app into the #root div in index.html
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {window.location.pathname === "/privacy" ? <PrivacyPage /> : <App />}
  </StrictMode>,
);
