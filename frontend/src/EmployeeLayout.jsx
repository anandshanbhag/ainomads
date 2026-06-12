import HrNavPanel, { EMPLOYEE_NAV_ITEMS } from "./HrNavPanel.jsx";

export default function EmployeeLayout({ currentPage, onNavigate, user, onLogout, children }) {
  return (
    <div className="hr-app-shell">
      <HrNavPanel
        navItems={EMPLOYEE_NAV_ITEMS}
        ariaLabel="Employee navigation"
        currentPage={currentPage}
        onNavigate={onNavigate}
        user={user}
        onLogout={onLogout}
      />
      <div className="hr-app-main page-enter">{children}</div>
    </div>
  );
}
