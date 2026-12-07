import apiClient from "./client";

export async function fetchCurrentUser() {
  const res = await apiClient.get("/auth/me/");
  return res.data;
}

export async function logoutSession() {
  await apiClient.get("/auth/google/logout/");
}
