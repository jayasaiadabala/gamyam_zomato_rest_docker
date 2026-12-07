import { useState } from "react";
import StatusPill from "./StatusPill";

function TaskErrorReason({ error }) {
  const [expanded, setExpanded] = useState(false);
  if (!error) return null;

  const text = String(error);
  const isLong = text.length > 100;

  return (
    <div className="mt-1.5 max-w-[240px]">
      <p
        title={text}
        className={`text-[11px] leading-snug text-[#E23744] bg-rose-50 border border-rose-200/80 rounded-lg px-2 py-1 break-words ${
          isLong && !expanded ? "line-clamp-2" : ""
        }`}
      >
        {text}
      </p>
      {isLong && (
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="mt-0.5 text-[10px] font-semibold text-stone-500 hover:text-[#E23744] cursor-pointer"
        >
          {expanded ? "Show less" : "Show full error"}
        </button>
      )}
    </div>
  );
}

export default function RestaurantsTable({ rows, tableSearch, loadingInitial, onSearchChange }) {
  return (
    <section className="bg-white border border-stone-200/90 rounded-2xl overflow-hidden shadow-xs">
      <div className="p-5 border-b border-stone-200/80 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-base font-extrabold text-[#1C1C1C]">Scraped Restaurants</h2>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-stone-100 text-stone-700">
              Showing {rows.length} {rows.length === 150 ? "(Top 150)" : ""}
            </span>
          </div>
          <p className="text-xs text-stone-500 mt-0.5">
            Live restaurant records linked to Scrape UUID and Restaurant UUID
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <input
            type="text"
            value={tableSearch}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search name, Zomato ID, address, cuisine..."
            className="bg-[#F8F8F8] border border-stone-300 focus:bg-white focus:border-[#E23744] rounded-xl px-3.5 py-2 text-xs text-[#1C1C1C] placeholder-stone-400 outline-none w-64"
          />
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-[#F8F8F8] border-b border-stone-200 text-[11px] font-extrabold uppercase tracking-wider text-stone-500">
              <th className="py-3.5 px-4">Zomato ID</th>
              <th className="py-3.5 px-4">Restaurant & Address</th>
              <th className="py-3.5 px-4">Cuisines & Cost/1</th>
              <th className="py-3.5 px-4">Ratings</th>
              <th className="py-3.5 px-4">Scrape UUID</th>
              <th className="py-3.5 px-4">Details Task</th>
              <th className="py-3.5 px-4">Reviews Task</th>
              <th className="py-3.5 px-4">Scrape Time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100 text-xs">
            {rows.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-14 text-center text-stone-400 font-medium">
                  {loadingInitial
                    ? "Loading restaurant data from PostgreSQL..."
                    : "No restaurants match the selected Scrape UUID or search filter."}
                </td>
              </tr>
            ) : (
              rows.map((r) => (
                <tr key={r.restaurant_uuid} className="hover:bg-rose-50/30 transition">
                  <td className="py-3.5 px-4 font-mono text-stone-500 whitespace-nowrap">
                    {r.zomato_id || "—"}
                  </td>

                  <td className="py-3.5 px-4 max-w-sm">
                    <div className="flex items-center gap-2.5">
                      {r.image_url && (
                        <img
                          src={r.image_url}
                          alt={r.name || "Restaurant"}
                          className="w-9 h-9 rounded-lg object-cover shrink-0 border border-stone-200"
                        />
                      )}
                      <div className="min-w-0">
                        <a
                          href={r.url}
                          target="_blank"
                          rel="noreferrer"
                          className="font-bold text-sm text-[#1C1C1C] hover:text-[#E23744] transition inline-flex items-center gap-1 truncate"
                        >
                          <span>{r.name || "—"}</span>
                          <span className="text-[11px] text-stone-400">↗</span>
                        </a>
                        {r.address && (
                          <div className="text-xs text-stone-500 truncate mt-0.5" title={r.address}>
                            {r.address}
                          </div>
                        )}
                        <div className="flex flex-wrap items-center gap-2 mt-1">
                          {r.mobile_number && (
                            <span className="text-[11px] text-stone-500 font-mono bg-stone-100 px-1.5 py-0.5 rounded">
                              {r.mobile_number}
                            </span>
                          )}
                          {r.distance && <span className="text-[11px] text-stone-500">{r.distance}</span>}
                        </div>
                      </div>
                    </div>
                  </td>

                  <td className="py-3.5 px-4 max-w-[240px]">
                    <div className="text-stone-700 font-medium truncate" title={r.cuisines}>
                      {r.cuisines || "—"}
                    </div>
                    <div className="text-xs text-stone-500 font-semibold mt-0.5">{r.cost_for_one || "—"}</div>
                  </td>

                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <div className="flex flex-col gap-1">
                      {r.dining_rating != null ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md bg-[#24963F] text-white font-bold text-[11px] w-fit">
                          <span>Dining {r.dining_rating}</span>
                          <span>★</span>
                          {r.dining_rating_count != null && (
                            <span className="font-normal opacity-90">({r.dining_rating_count})</span>
                          )}
                        </span>
                      ) : (
                        <span className="text-stone-400 text-[11px]">Dining —</span>
                      )}
                      {r.delivery_rating != null && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md bg-emerald-50 text-[#24963F] border border-emerald-200 font-bold text-[11px] w-fit">
                          <span>Delivery {r.delivery_rating}</span>
                          <span>★</span>
                          {r.delivery_rating_count != null && (
                            <span className="font-normal">({r.delivery_rating_count})</span>
                          )}
                        </span>
                      )}
                      {r.rating_subtitle && (
                        <span className="text-[10px] text-stone-400">{r.rating_subtitle}</span>
                      )}
                    </div>
                  </td>

                  <td
                    className="py-3.5 px-4 font-mono text-[11px] text-stone-500 whitespace-nowrap"
                    title={r.scrape_uuid}
                  >
                    #{r.scrape_uuid ? r.scrape_uuid.slice(0, 8) : "—"}
                  </td>

                  <td className="py-3.5 px-4 align-top">
                    <div className="whitespace-nowrap">
                      <StatusPill status={r.details_status} />
                    </div>
                    <TaskErrorReason error={r.details_error} />
                  </td>

                  <td className="py-3.5 px-4 align-top">
                    <div className="flex items-center gap-2 whitespace-nowrap">
                      <StatusPill status={r.reviews_status} />
                      <span className="text-[#1C1C1C] font-bold">{(r.reviews_collected || 0).toLocaleString()}</span>
                    </div>
                    <TaskErrorReason error={r.reviews_error} />
                  </td>

                  <td className="py-3.5 px-4 text-stone-500 whitespace-nowrap font-mono text-[11px]">
                    {r.scrape_time || "—"}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
