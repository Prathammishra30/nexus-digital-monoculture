import { Moon, Sun } from "lucide-react";

export function Wordmark() {
  return (
    <>
      <svg viewBox="0 0 44 44" fill="none" aria-hidden>
        <path
          fill="currentColor"
          d="M3 35V10l7-4 24 22v-9l7-5v21l-7 4L10 17v13z"
        />
        <path
          fill="currentColor"
          d="m16 7 7-4 9 8 9-5v5l-10 7zM3 39l10-7v-9l14 14-7 4-6-6-11 7z"
        />
      </svg>
      <span>NEXUS</span>
    </>
  );
}

export function ThemeSwitch() {
  return (
    <button
      className="plain themeSwitch"
      title="Switch light or dark theme"
      aria-label="Switch light or dark theme"
      onClick={() => document.dispatchEvent(new Event("nexus-theme"))}
    >
      <Sun />
      <Moon />
    </button>
  );
}
