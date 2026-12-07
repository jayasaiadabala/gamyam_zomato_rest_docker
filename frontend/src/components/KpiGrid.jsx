import StatusPill from "./StatusPill";
import { getJobTaskStats } from "../utils/jobStats";

export default function KpiGrid({ kpis, selectedJob }) {
  const totalRestaurants = kpis.total_restaurants || 0;
  const detailsPct = totalRestaurants
    ? Math.min(100, Math.round(((kpis.details_completed || 0) / totalRestaurants) * 100))
    : 0;
  const reviewsPct = totalRestaurants
    ? Math.min(100, Math.round(((kpis.reviews_completed || 0) / totalRestaurants) * 100))
    : 0;
  const { completed, failed, total, hasTaskStats } = getJobTaskStats(selectedJob);

  return (
    <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
      <div className="bg-white border border-stone-200/90 rounded-2xl p-5 shadow-2xs flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
              1. Restaurants Discovered
            </span>
            {selectedJob ? (
              <StatusPill status={selectedJob.status} />
            ) : (
              <span className="px-2 py-0.5 rounded-md text-[10px] font-bold bg-stone-100 text-stone-500">
                IDLE
              </span>
            )}
          </div>
          <div className="mt-3 text-3xl font-extrabold text-[#1C1C1C] tracking-tight">
            {totalRestaurants.toLocaleString()}
          </div>
        </div>
        <p className="mt-3 text-xs text-stone-500">
          {selectedJob
            ? `Job total_discovered: ${(selectedJob.total_discovered || 0).toLocaleString()}`
            : "Start a scrape to discover restaurants"}
        </p>
      </div>

      <div className="bg-white border border-stone-200/90 rounded-2xl p-5 shadow-2xs flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
              2. Details Completed
            </span>
            <span className="text-xs font-extrabold text-sky-600">{detailsPct}%</span>
          </div>
          <div className="mt-3 text-3xl font-extrabold text-[#1C1C1C] tracking-tight">
            {(kpis.details_completed || 0).toLocaleString()}
          </div>
        </div>
        <div className="mt-3 space-y-1.5">
          <div className="w-full bg-stone-100 rounded-full h-2 overflow-hidden">
            <div className="bg-sky-500 h-2 rounded-full transition-all duration-500" style={{ width: `${detailsPct}%` }} />
          </div>
          <p className="text-[11px] text-stone-400">Restaurant details tasks completed</p>
        </div>
      </div>

      <div className="bg-white border border-stone-200/90 rounded-2xl p-5 shadow-2xs flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
              3. Reviews Tasks Done
            </span>
            <span className="text-xs font-extrabold text-[#24963F]">{reviewsPct}%</span>
          </div>
          <div className="mt-3 text-3xl font-extrabold text-[#24963F] tracking-tight">
            {(kpis.reviews_completed || 0).toLocaleString()}
          </div>
        </div>
        <div className="mt-3 space-y-1.5">
          <div className="w-full bg-stone-100 rounded-full h-2 overflow-hidden">
            <div className="bg-[#24963F] h-2 rounded-full transition-all duration-500" style={{ width: `${reviewsPct}%` }} />
          </div>
          <p className="text-[11px] text-stone-400">
            Completed restaurants: {(selectedJob?.total_completed || 0).toLocaleString()}
          </p>
          {selectedJob && hasTaskStats && (
            <p className="text-[11px] text-stone-500 font-mono">
              Tasks: <strong className="text-[#24963F]">{completed.toLocaleString()}</strong>/
              {total.toLocaleString()} done •{" "}
              <span className={failed > 0 ? "text-[#E23744] font-bold" : "text-stone-400"}>
                {failed.toLocaleString()} failed
              </span>
            </p>
          )}
        </div>
      </div>

      <div className="bg-white border border-stone-200/90 rounded-2xl p-5 shadow-2xs flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
              4. Reviews Collected
            </span>
          </div>
          <div className="mt-3 text-3xl font-extrabold text-[#E23744] tracking-tight">
            {(kpis.total_reviews_collected || 0).toLocaleString()}
          </div>
        </div>
        <p className="mt-3 text-[11px] text-stone-400">Linked via scrape_uuid & restaurant_uuid</p>
      </div>
    </section>
  );
}
