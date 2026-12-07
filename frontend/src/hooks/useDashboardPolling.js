import { useCallback, useEffect, useState } from "react";
import { fetchDashboardStats } from "../api/dashboard";
import { startScrapeJob, terminateScrapeJob } from "../api/jobs";

export function useDashboardPolling({ activeJobFilter, setActiveJobFilter, tableSearch }) {
  const [dashboardData, setDashboardData] = useState(null);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [startingScrape, setStartingScrape] = useState(false);
  const [actionBusyId, setActionBusyId] = useState(null);
  const [notification, setNotification] = useState(null);

  const refreshStats = useCallback(async () => {
    try {
      const data = await fetchDashboardStats({
        jobId: activeJobFilter,
        search: tableSearch,
      });
      setDashboardData(data);
    } catch (err) {
      console.error("Failed to fetch dashboard stats:", err);
    } finally {
      setLoadingInitial(false);
    }
  }, [activeJobFilter, tableSearch]);

  useEffect(() => {
    refreshStats();
    const interval = setInterval(refreshStats, 3000);
    return () => clearInterval(interval);
  }, [refreshStats]);

  const workers = dashboardData?.workers || { workers_online: 0, active_tasks: 0 };
  const recentJobs = dashboardData?.recent_jobs || [];
  const rows = dashboardData?.rows || [];

  const activeJobs = recentJobs.filter((j) =>
    ["queued", "discovering", "processing"].includes((j.status || "").toLowerCase())
  );
  const hasActiveJob = activeJobs.length > 0;
  const activeJob = hasActiveJob ? activeJobs[0] : null;

  const selectedJob =
    activeJobFilter !== "all"
      ? recentJobs.find((j) => j.scrap_uuid === activeJobFilter) || null
      : activeJob || recentJobs[0] || null;

  const kpis = dashboardData?.kpis || {
    total_restaurants: 0,
    details_completed: 0,
    reviews_completed: 0,
    total_reviews_collected: 0,
  };

  const launchScrape = async (selectedLocation) => {
    if (!selectedLocation || hasActiveJob || startingScrape) return;
    setStartingScrape(true);
    setNotification(null);

    try {
      const data = await startScrapeJob(selectedLocation);
      if (data.started && data.job) {
        const newUuid = data.job.scrap_uuid;
        setActiveJobFilter(newUuid);
        setNotification({
          type: "success",
          message: `Snapshot "${data.job.location}" launched (UUID: ${newUuid.slice(0, 8)}).`,
        });
        await refreshStats();
      }
    } catch (err) {
      if (err.response?.status === 409 && err.response?.data?.conflict) {
        setNotification({
          type: "warning",
          message: err.response.data.message,
        });
        await refreshStats();
      } else {
        setNotification({
          type: "error",
          message: err.response?.data?.error || "Failed to start scrape job.",
        });
      }
    } finally {
      setStartingScrape(false);
    }
  };

  const terminateJob = async (scrapUuid) => {
    if (!scrapUuid) return;
    setActionBusyId(scrapUuid);
    setNotification(null);

    try {
      await terminateScrapeJob(scrapUuid);
      setNotification({
        type: "success",
        message: "Scrape terminated.",
      });
      await refreshStats();
    } catch (err) {
      setNotification({
        type: "error",
        message: err.response?.data?.error || "Unable to terminate scrape.",
      });
    } finally {
      setActionBusyId(null);
    }
  };

  return {
    loadingInitial,
    workers,
    recentJobs,
    rows,
    hasActiveJob,
    activeJob,
    selectedJob,
    kpis,
    startingScrape,
    actionBusyId,
    notification,
    setNotification,
    launchScrape,
    terminateJob,
  };
}
