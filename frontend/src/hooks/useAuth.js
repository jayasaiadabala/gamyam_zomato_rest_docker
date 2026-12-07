import { useEffect, useState } from "react";
import { fetchCurrentUser, logoutSession } from "../api/auth";

export function useAuth() {
  const [authLoading, setAuthLoading] = useState(true);
  const [authUser, setAuthUser] = useState(null);

  useEffect(() => {
    fetchCurrentUser()
      .then((data) => {
        setAuthUser(data.authenticated ? data.user : null);
      })
      .catch(() => {
        setAuthUser(null);
      })
      .finally(() => {
        setAuthLoading(false);
      });
  }, []);

  const logout = async () => {
    setAuthUser(null);
    try {
      await logoutSession();
    } catch (err) {
      console.error("Failed to disconnect session:", err);
    }
  };

  return { authLoading, authUser, logout };
}
