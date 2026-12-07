import { useAuth } from "./hooks/useAuth";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";

export default function App() {
  const { authLoading, authUser, logout } = useAuth();

  if (authLoading) {
    return (
      <div className="min-h-screen bg-[#F8F8F8] flex items-center justify-center text-sm font-semibold text-stone-500">
        Checking session...
      </div>
    );
  }

  if (!authUser) {
    return <LoginPage />;
  }

  return <DashboardPage user={authUser} onLogout={logout} />;
}
