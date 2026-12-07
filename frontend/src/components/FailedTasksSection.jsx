import { getJobTaskStats } from "../utils/jobStats";

export default function FailedTasksSection({ selectedJob }) {
  const { failedList } = getJobTaskStats(selectedJob);
  if (!selectedJob || failedList.length === 0) return null;

  return (
    <section className="bg-white border border-rose-200/90 rounded-2xl p-5 shadow-2xs">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div>
          <h2 className="text-sm font-extrabold text-[#1C1C1C]">
            Failed Tasks ({failedList.length})
          </h2>
          <p className="text-xs text-stone-500">
            Failure reasons reported on job #{selectedJob.scrap_uuid.slice(0, 8)}
          </p>
        </div>
      </div>

      <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
        {failedList.map((task, idx) => {
          const label =
            task.name ||
            task.restaurant_name ||
            task.zomato_id ||
            task.restaurant_uuid ||
            `Task #${idx + 1}`;
          return (
            <div
              key={task.restaurant_uuid || task.id || idx}
              className="rounded-xl bg-rose-50/70 border border-rose-200/80 px-3.5 py-2.5 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold text-[#1C1C1C]">{label}</span>
                {task.zomato_id && (
                  <span className="font-mono text-[11px] text-stone-500">ID: {task.zomato_id}</span>
                )}
              </div>
              {task.details_error && (
                <div className="mt-1 text-[11px] text-[#E23744] break-words">
                  <strong className="font-semibold">Details error:</strong> {task.details_error}
                </div>
              )}
              {task.reviews_error && (
                <div className="mt-1 text-[11px] text-[#E23744] break-words">
                  <strong className="font-semibold">Reviews error:</strong> {task.reviews_error}
                </div>
              )}
              {!task.details_error && !task.reviews_error && (task.error || task.failure_reason) && (
                <div className="mt-1 text-[11px] text-[#E23744] break-words">
                  {task.error || task.failure_reason}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
