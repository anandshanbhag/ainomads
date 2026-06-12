import { createContext, useContext, useEffect, useState } from "react";

export const THEME_STORAGE_KEY = "hr_genie_theme";

export const THEMES = {
  light: "light",
  dark: "dark",
};

const ThemeContext = createContext(null);

export function getStoredTheme() {
  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === THEMES.dark || stored === THEMES.light) return stored;
  } catch {
    /* ignore */
  }
  return THEMES.light;
}

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(getStoredTheme);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  }, [theme]);

  function toggleTheme() {
    setTheme((current) => (current === THEMES.light ? THEMES.dark : THEMES.light));
  }

  return (
    <ThemeContext.Provider value={{ theme, setTheme, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within ThemeProvider");
  }
  return context;
}
