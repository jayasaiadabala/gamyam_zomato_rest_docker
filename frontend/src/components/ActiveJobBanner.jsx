import { getJobTaskStats } from "../utils/jobStats";

export default function ActiveJobBanner({ activeJob, actionBusyId, onTerminate }) {
  if (!activeJob) return null;

  const { completed, failed, total, completedPct, failedPct, hasTaskStats } =
    getJobTaskStats(activeJob);

  return (
    <div className="rounded-2xl bg-gradient-to-r from-[#1C1C1C] via-[#282828] to-[#1C1C1C] text-white p-5 shadow-lg border border-stone-800">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5 flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 px-3 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-[#E23744] text-white">
              <span className="w-1.5 h-1.5 rounded-full bg-white animate-ping" />
              Live Scrape {activeJob.status}
            </span>
            <span className="text-xs text-stone-300">Discovery & extraction running in real time</span>
          </div>
          <div className="text-lg font-extrabold text-white flex items-center gap-2">
            <span>{activeJob.location || "Untitled Location"}</span>
          </div>
          <div className="text-xs text-stone-400 font-mono">
            Scrape UUID: <span className="text-stone-200">{activeJob.scrap_uuid}</span>
            {activeJob.scrap_start_timing && (
              <>
                {" "}
                • Started: <span className="text-stone-200">{activeJob.scrap_start_timing}</span>
              </>
            )}
          </div>
          {hasTaskStats && (
            <div className="pt-1 space-y-1.5 max-w-md">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-mono">
                <span className="text-stone-300">
                  Tasks:{" "}
                  <strong className="text-emerald-400">{completed.toLocaleString()}</strong> /{" "}
                  <strong className="text-white">{total.toLocaleString()}</strong> completed
                </span>
                <span className={failed > 0 ? "text-rose-400 font-semibold" : "text-stone-400"}>
                  {failed.toLocaleString()} failed
                </span>
              </div>
              {total > 0 && (
                <div className="w-full h-1.5 rounded-full bg-stone-700 overflow-hidden flex">
                  <div
                    className="bg-emerald-500 h-full transition-all duration-500"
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
        </div>

        <button
          type="button"
          disabled={actionBusyId === activeJob.scrap_uuid}
          onClick={() => onTerminate(activeJob.scrap_uuid)}
          className="shrink-0 px-5 py-2.5 rounded-xl bg-[#E23744] hover:bg-[#c92f3b] disabled:opacity-50 text-white font-extrabold text-xs shadow-md transition flex items-center gap-2"
        >
          <span>{actionBusyId === activeJob.scrap_uuid ? "Terminating..." : "Terminate Scrape"}</span>
        </button>
      </div>
    </div>
  );
}
