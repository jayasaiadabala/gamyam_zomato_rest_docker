import { useState } from "react";
import { buildExportCsvUrl } from "../api/dashboard";

export default function AppHeader({ user, workers, activeJobFilter, onLogout }) {
  const [loggingOut, setLoggingOut] = useState(false);

  const displayName =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.email ||
    "Signed In User";
  const initials = displayName
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const csvHref = buildExportCsvUrl(activeJobFilter);
  const csvLabel =
    activeJobFilter !== "all" ? `Export CSV (${activeJobFilter.slice(0, 8)})` : "Export All CSV";

  const handleLogoutClick = () => {
    if (loggingOut) return;
    setLoggingOut(true);
    if (onLogout) onLogout();
  };

  return (
    <header className="sticky top-0 z-30 bg-white border-b border-stone-200/90 shadow-xs">
      <div className="w-full px-4 sm:px-6 lg:px-10 py-3.5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-2xl bg-[#E23744] flex items-center justify-center shadow-md shadow-rose-600/20">
            <span className="text-white font-black italic text-2xl tracking-tighter">z</span>
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-lg sm:text-xl font-extrabold tracking-tight text-[#1C1C1C]">
                zomato <span className="font-semibold text-stone-500">Data Intelligence</span>
              </h1>
              <span className="hidden md:inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-50 text-[#E23744] border border-rose-200">
                DRF Snapshot Engine
              </span>
            </div>
            <p className="text-xs text-stone-500">
              PostgreSQL • Queue (<span className="font-mono text-stone-700">zomato_scraper_queue</span>) • UUID Linked Tables
              {user?.email ? ` • ${user.email}` : ""}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <div className="flex items-center gap-3 px-4 py-2 rounded-xl bg-stone-50 border border-stone-200">
            <div className="flex items-center gap-2">
              <span className="relative flex h-2.5 w-2.5">
                {workers.workers_online > 0 && (
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                )}
                <span
                  className={`relative inline-flex rounded-full h-2.5 w-2.5 ${
                    workers.workers_online > 0 ? "bg-[#24963F]" : "bg-[#E23744]"
                  }`}
                />
              </span>
              <span className="text-stone-600 font-medium">
                Workers: <strong className="text-[#1C1C1C] font-bold">{workers.workers_online}</strong>
              </span>
            </div>
            <span className="text-stone-300">|</span>
            <span className="text-stone-600 font-medium">
              Active Tasks: <strong className="text-[#E23744] font-bold">{workers.active_tasks}</strong>
            </span>
          </div>

          <a
            href={csvHref}
            className="px-4 py-2 rounded-xl bg-[#24963F] hover:bg-[#1e7e34] text-white font-bold shadow-sm transition flex items-center gap-2"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2.2" viewBox="0 0 24 24">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5m0 0l5-5m-5 5V3"
              />
            </svg>
            <span>{csvLabel}</span>
          </a>

          <div className="flex items-center gap-2.5 pl-2 border-l border-stone-200">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-stone-50 border border-stone-200">
              <span className="w-6 h-6 rounded-full bg-[#1C1C1C] text-white text-[10px] font-bold flex items-center justify-center shrink-0">
                {initials}
              </span>
              <div className="leading-tight max-w-[160px]">
                <div className="text-xs font-bold text-[#1C1C1C] truncate">{displayName}</div>
                {user?.email && <div className="text-[10px] text-stone-500 truncate">{user.email}</div>}
              </div>
            </div>

            <button
              type="button"
              onClick={handleLogoutClick}
              disabled={loggingOut}
              className="px-3.5 py-2 rounded-xl bg-stone-100 hover:bg-rose-50 hover:text-[#E23744] hover:border-rose-200 border border-stone-200 text-stone-700 font-bold transition disabled:opacity-50 cursor-pointer"
            >
              {loggingOut ? "Signing out..." : "Logout"}
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
