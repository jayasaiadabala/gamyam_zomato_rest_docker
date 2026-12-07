export function getJobTaskStats(job) {
  if (!job) {
    return {
      completed: 0,
      failed: 0,
      total: 0,
      completedPct: 0,
      failedPct: 0,
      hasTaskStats: false,
      failedList: [],
    };
  }

  const hasTaskStats =
    job.total_tasks != null ||
    job.completed_tasks != null ||
    job.failed_tasks_count != null ||
    job.failed_tasks != null;

  const total = Math.max(0, Number(job.total_tasks ?? 0) || 0);
  const completed = Math.max(0, Number(job.completed_tasks ?? 0) || 0);
  const failedList = Array.isArray(job.failed_tasks) ? job.failed_tasks : [];
  const failedRaw =
    job.failed_tasks_count != null
      ? job.failed_tasks_count
      : Array.isArray(job.failed_tasks)
        ? job.failed_tasks.length
        : (job.failed_tasks ?? 0);
  const failed = Math.max(0, Number(failedRaw) || 0);

  const completedPct = total > 0 ? Math.min(100, (completed / total) * 100) : 0;
  const failedPct = total > 0 ? Math.min(100 - completedPct, (failed / total) * 100) : 0;

  return {
    completed,
    failed,
    total,
    completedPct,
    failedPct,
    hasTaskStats,
    failedList,
  };
}
