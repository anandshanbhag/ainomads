import HrBrandLogo from "./HrBrandLogo.jsx";
import ThemeToggle from "./ThemeToggle.jsx";

export const HR_NAV_ITEMS = [
  { id: "home", label: "Home", icon: "🏠" },
  { id: "upload", label: "Policy Upload", icon: "📤" },
  { id: "tickets", label: "Tickets", icon: "🎫" },
];

export const EMPLOYEE_NAV_ITEMS = [{ id: "home", label: "Home", icon: "🏠" }];

function getInitials(name) {
  return (name || "?")
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export default function HrNavPanel({
  navItems = HR_NAV_ITEMS,
  ariaLabel = "HR admin navigation",
  currentPage,
  onNavigate,
  user,
  onLogout,
}) {
  return (
    <nav className="hr-nav-panel" aria-label={ariaLabel}>
      <div className="hr-nav-brand">
        <HrBrandLogo variant="nav" />
      </div>

      <ul className="hr-nav-list">
        {navItems.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              className={`hr-nav-link ${currentPage === item.id ? "hr-nav-link-active" : ""}`}
              onClick={() => onNavigate(item.id)}
              aria-current={currentPage === item.id ? "page" : undefined}
            >
              <span className="hr-nav-link-icon" aria-hidden="true">
                {item.icon}
              </span>
              {item.label}
            </button>
          </li>
        ))}
      </ul>

      <div className="hr-nav-footer">
        <ThemeToggle className="hr-nav-theme-toggle" />
        <div className="hr-nav-user">
          <span className="hr-nav-avatar">{getInitials(user.display_name)}</span>
          <div>
            <p className="hr-nav-user-name">{user.display_name}</p>
            <p className="hr-nav-user-email">{user.email}</p>
          </div>
        </div>
        <button type="button" className="logout-button hr-nav-logout" onClick={onLogout}>
          Sign out
        </button>
      </div>
    </nav>
  );
}
