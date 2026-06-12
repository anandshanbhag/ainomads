import { THEMES, useTheme } from "./ThemeContext.jsx";

function SunIcon() {
  return (
    <svg className="theme-toggle-icon" viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" strokeWidth="2" />
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"
      />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg className="theme-toggle-icon" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M20 14.5A8.5 8.5 0 0 1 9.5 4 7 7 0 1 0 20 14.5Z"
      />
    </svg>
  );
}

export default function ThemeToggle({ className = "" }) {
  const { theme, setTheme } = useTheme();
  const isDark = theme === THEMES.dark;

  return (
    <div className={`theme-toggle ${className}`.trim()} role="group" aria-label="Theme">
      <span
        className="theme-toggle-indicator"
        aria-hidden="true"
        data-active={isDark ? "dark" : "light"}
      />
      <button
        type="button"
        className={`theme-toggle-option ${!isDark ? "theme-toggle-option-active" : ""}`}
        onClick={() => setTheme(THEMES.light)}
        aria-pressed={!isDark}
        aria-label="Light theme"
        title="Light theme"
      >
        <SunIcon />
      </button>
      <button
        type="button"
        className={`theme-toggle-option ${isDark ? "theme-toggle-option-active" : ""}`}
        onClick={() => setTheme(THEMES.dark)}
        aria-pressed={isDark}
        aria-label="Dark theme"
        title="Dark theme"
      >
        <MoonIcon />
      </button>
    </div>
  );
}
