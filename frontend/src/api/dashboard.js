import { API_BASE_URL } from "../config/env";
import apiClient from "./client";

export async function fetchDashboardStats({ jobId = "all", search = "" }) {
  const res = await apiClient.get("/api/dashboard/stats/", {
    params: {
      job_id: jobId,
      search: search.trim(),
    },
  });
  return res.data;
}

export function buildExportCsvUrl(jobId = "all") {
  const params = new URLSearchParams();
  if (jobId && jobId !== "all") {
    params.set("job_id", jobId);
  }
  const query = params.toString();
  return `${API_BASE_URL}/api/export/csv/${query ? `?${query}` : ""}`;
}
