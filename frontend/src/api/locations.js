import apiClient from "./client";

export async function searchLocations(query) {
  const res = await apiClient.get("/api/locations/search/", {
    params: { q: query },
  });
  return res.data;
}

export async function resolveLocation(locationPayload) {
  const res = await apiClient.post("/api/locations/resolve/", locationPayload);
  return res.data;
}
