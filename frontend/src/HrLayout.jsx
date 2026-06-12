import HrNavPanel from "./HrNavPanel.jsx";

export default function HrLayout({ currentPage, onNavigate, user, onLogout, children }) {
  return (
    <div className="hr-app-shell">
      <HrNavPanel
        currentPage={currentPage}
        onNavigate={onNavigate}
        user={user}
        onLogout={onLogout}
      />
      <div className="hr-app-main page-enter">{children}</div>
    </div>
  );
}
