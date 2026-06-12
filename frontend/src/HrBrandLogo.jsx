import logoLightSrc from "../resources/hr-portal-icon.png";
import logoDarkSrc from "../resources/hr-portal-icon-dark.png";
import { THEMES, useTheme } from "./ThemeContext.jsx";

const VARIANT_CLASS = {
  login: "hr-brand-logo hr-brand-logo-login",
  nav: "hr-brand-logo hr-brand-logo-nav",
  chat: "hr-brand-logo hr-brand-logo-chat",
  header: "hr-brand-logo hr-brand-logo-header",
};

export default function HrBrandLogo({ variant = "login", className = "" }) {
  const { theme } = useTheme();
  const baseClass = VARIANT_CLASS[variant] || VARIANT_CLASS.login;
  const classes = className ? `${baseClass} ${className}` : baseClass;
  const logoSrc = theme === THEMES.dark ? logoDarkSrc : logoLightSrc;

  return (
    <img
      src={logoSrc}
      alt="HR Genie — Your AI companion for HR policies and compliance"
      className={classes}
    />
  );
}
