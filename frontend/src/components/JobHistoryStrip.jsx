import StatusPill from "./StatusPill";
import { getJobTaskStats } from "../utils/jobStats";

export default function JobHistoryStrip({ recentJobs, activeJobFilter, loadingInitial, onSelectJob }) {
  return (
    <section className="bg-white border border-stone-200/90 rounded-2xl p-5 shadow-2xs">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3.5">
        <div>
          <h2 className="text-sm font-extrabold text-[#1C1C1C]">Scrape Jobs</h2>
          <p className="text-xs text-stone-500">Click any Scrape UUID card to filter restaurants and CSV export</p>
        </div>
        <button
          type="button"
          onClick={() => onSelectJob("all")}
          className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
            activeJobFilter === "all"
              ? "bg-[#E23744] text-white"
              : "bg-rose-50 text-[#E23744] hover:bg-rose-100"
          }`}
        >
          Show All ({recentJobs.length})
        </button>
      </div>

      <div className="flex gap-3 overflow-x-auto pb-1.5">
        {recentJobs.length === 0 ? (
          <div className="text-xs text-stone-400 py-2">
            {loadingInitial ? "Loading scrape jobs..." : "No scrape jobs recorded yet."}
          </div>
        ) : (
          recentJobs.map((j) => {
            const isSelected = j.scrap_uuid === activeJobFilter;
            const { completed, failed, total, completedPct, failedPct, hasTaskStats } =
              getJobTaskStats(j);
            return (
              <button
                key={j.scrap_uuid}
                type="button"
                onClick={() => onSelectJob(j.scrap_uuid)}
                className={`shrink-0 text-left px-4 py-3 rounded-xl border transition min-w-[270px] ${
                  isSelected
                    ? "bg-rose-50/70 border-[#E23744] ring-2 ring-rose-500/15"
                    : "bg-[#F8F8F8] border-stone-200 hover:bg-white hover:border-stone-300"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-xs text-[#1C1C1C] truncate max-w-[150px]">
                    {j.location || "Job"}
                  </span>
                  <StatusPill status={j.status} />
                </div>
                <div className="mt-2 flex items-center justify-between text-[11px] font-mono">
                  <span className="text-stone-500">#{j.scrap_uuid.slice(0, 8)}</span>
                  <span className="text-stone-700 font-semibold">
                    {j.total_discovered} found • {j.total_reviews} rev
                  </span>
                </div>
                {hasTaskStats && (
                  <div className="mt-2 space-y-1">
                    <div className="flex items-center justify-between gap-2 text-[11px] font-mono">
                      <span className="text-stone-600">
                        Tasks:{" "}
                        <strong className="text-[#24963F]">{completed.toLocaleString()}</strong>/
                        {total.toLocaleString()}
                      </span>
                      <span className={failed > 0 ? "text-[#E23744] font-bold" : "text-stone-400"}>
                        {failed.toLocaleString()} failed
                      </span>
                    </div>
                    {total > 0 && (
                      <div className="w-full h-1.5 rounded-full bg-stone-200 overflow-hidden flex">
                        <div
                          className="bg-[#24963F] h-full transition-all duration-500"
                          style={{ width: `${completedPct}%` }}
                        />
                        <div
                          className="bg-[#E23744] h-full transition-all duration-500"
                          style={{ width: `${failedPct}%` }}
                        />
                      </div>
                    )}
                  </div>
                )}
                {j.started_by_email && (
                  <div className="mt-1.5 text-[10px] text-stone-500 truncate">
                    Started by {j.started_by_email}
                  </div>
                )}
                {j.scrap_start_timing && (
                  <div className="mt-1 text-[10px] text-stone-400 font-mono">{j.scrap_start_timing}</div>
                )}
              </button>
            );
          })
        )}
      </div>
    </section>
  );
}
