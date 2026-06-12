import { useEffect, useState } from "react";
import EmployeeHome from "./EmployeeHome.jsx";
import EmployeeLayout from "./EmployeeLayout.jsx";
import HrHome from "./HrHome.jsx";
import HrLayout from "./HrLayout.jsx";
import HrTickets from "./HrTickets.jsx";
import HrUpload from "./HrUpload.jsx";
import Login from "./Login.jsx";

const AUTH_STORAGE_KEY = "hr_support_auth";

function loadStoredAuth() {
  try {
    const raw = sessionStorage.getItem(AUTH_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [auth, setAuth] = useState(loadStoredAuth);
  const [error, setError] = useState("");
  const [adminPage, setAdminPage] = useState("home");
  const [employeePage, setEmployeePage] = useState("home");

  useEffect(() => {
    if (!auth?.access_token) return;

    async function validateSession() {
      try {
        const response = await fetch("/api/auth/me", {
          headers: { Authorization: `Bearer ${auth.access_token}` },
        });
        if (!response.ok) {
          handleLogout();
        }
      } catch (err) {
        setError(err.message);
      }
    }
    validateSession();
  }, [auth?.access_token]);

  function handleLogin(data) {
    sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(data));
    setAuth(data);
    setError("");
  }

  function handleLogout() {
    sessionStorage.removeItem(AUTH_STORAGE_KEY);
    setAuth(null);
    setAdminPage("home");
    setEmployeePage("home");
    setError("");
  }

  if (!auth) {
    return <Login onLogin={handleLogin} />;
  }

  if (auth.user.role === "admin") {
    return (
      <>
        {error && <p className="error container">{error}</p>}
        <HrLayout
          currentPage={adminPage}
          onNavigate={setAdminPage}
          user={auth.user}
          onLogout={handleLogout}
        >
          {adminPage === "upload" ? (
            <HrUpload token={auth.access_token} />
          ) : adminPage === "tickets" ? (
            <HrTickets token={auth.access_token} />
          ) : (
            <HrHome user={auth.user} token={auth.access_token} onNavigate={setAdminPage} />
          )}
        </HrLayout>
      </>
    );
  }

  return (
    <>
      {error && <p className="error container">{error}</p>}
      <EmployeeLayout
        currentPage={employeePage}
        onNavigate={setEmployeePage}
        user={auth.user}
        onLogout={handleLogout}
      >
        <EmployeeHome user={auth.user} token={auth.access_token} />
      </EmployeeLayout>
    </>
  );
}
