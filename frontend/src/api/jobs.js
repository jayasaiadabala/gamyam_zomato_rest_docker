import apiClient from "./client";

export async function startScrapeJob(locationPayload) {
  const res = await apiClient.post("/api/scrape/start/", locationPayload);
  return res.data;
}

export async function terminateScrapeJob(jobId) {
  const res = await apiClient.post("/api/scrape/terminate/", {
    job_id: jobId,
  });
  return res.data;
}
