export default function LocationCommandDeck({
  searchContainerRef,
  locationQuery,
  searchResults,
  showDropdown,
  searchingLocations,
  resolvingLocation,
  selectedLocation,
  hasActiveJob,
  startingScrape,
  activeJobFilter,
  recentJobs,
  onQueryChange,
  onFocus,
  onLockLocation,
  onStartScrape,
  onJobFilterChange,
}) {
  return (
    <section className="bg-white border border-stone-200/90 rounded-2xl p-5 sm:p-6 shadow-xs">
      <div className="flex flex-col xl:flex-row xl:items-end gap-4">
        <div ref={searchContainerRef} className="relative flex-1">
          <label
            htmlFor="locationInput"
            className="block text-xs font-bold uppercase tracking-wider text-stone-500 mb-2"
          >
            1. Search & Lock Target Zomato Location
          </label>
          <div className="relative">
            <input
              id="locationInput"
              type="text"
              autoComplete="off"
              value={locationQuery}
              onChange={(e) => onQueryChange(e.target.value)}
              onFocus={onFocus}
              placeholder="Search city, area, or neighborhood (e.g. Hyderabad, Indiranagar)..."
              className="w-full bg-[#F8F8F8] border border-stone-300 focus:bg-white focus:border-[#E23744] focus:ring-3 focus:ring-rose-500/15 rounded-xl px-4 pr-24 py-3 text-sm text-[#1C1C1C] placeholder-stone-400 outline-none transition"
            />
            {searchingLocations && (
              <span className="absolute right-3.5 top-3.5 text-xs text-[#E23744] font-semibold">
                Searching...
              </span>
            )}
          </div>

          {showDropdown && (
            <div className="absolute left-0 right-0 mt-2 bg-white border border-stone-200 rounded-2xl shadow-2xl z-40 max-h-80 overflow-y-auto divide-y divide-stone-100">
              {searchResults.length === 0 ? (
                <div className="px-4 py-4 text-xs text-stone-500">No matching Zomato locations found.</div>
              ) : (
                searchResults.map((item, idx) => (
                  <button
                    key={`${item.place_id || item.entity_id || item.title}-${idx}`}
                    type="button"
                    onClick={() => onLockLocation(item)}
                    className="w-full text-left px-4 py-3 hover:bg-rose-50/60 transition flex items-center justify-between gap-3"
                  >
                    <div>
                      <div className="text-sm font-bold text-[#1C1C1C]">{item.title}</div>
                      <div className="text-xs text-stone-500">
                        {item.subtitle ||
                          (item.place_type === "GOOGLE_PLACE"
                            ? "Google Place • Click to resolve Zomato zone"
                            : "Click to resolve Zomato location")}
                      </div>
                    </div>
                    <span className="shrink-0 px-2.5 py-1 text-[11px] font-semibold rounded-lg bg-stone-100 border border-stone-200 text-stone-700">
                      {item.place_type === "GOOGLE_PLACE"
                        ? "Google Place"
                        : `${item.entity_type || "location"}${item.city_slug ? ` • /${item.city_slug}` : ""}`}
                    </span>
                  </button>
                ))
              )}
            </div>
          )}
        </div>

        <div className="w-full xl:w-auto">
          <button
            type="button"
            disabled={!selectedLocation || resolvingLocation || hasActiveJob || startingScrape}
            onClick={onStartScrape}
            className="w-full xl:w-auto px-8 py-3 rounded-xl font-bold text-sm bg-[#E23744] hover:bg-[#cb202d] disabled:bg-stone-200 disabled:text-stone-400 disabled:cursor-not-allowed text-white shadow-md shadow-rose-600/20 disabled:shadow-none transition"
          >
            {startingScrape ? "Launching..." : "Start Scrape"}
          </button>
        </div>
      </div>

      <div className="mt-4 pt-4 border-t border-stone-100 flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-xs">
        <div className="text-stone-500">
          {resolvingLocation ? (
            <span className="text-[#E23744] font-semibold">
              Resolving Zomato zone for <strong>{locationQuery}</strong>...
            </span>
          ) : selectedLocation ? (
            <div className="flex flex-wrap items-center gap-y-1">
              <span className="inline-flex items-center gap-1.5 font-semibold text-[#1C1C1C]">
                <span className="w-2 h-2 rounded-full bg-[#24963F]" />
                Locked Target: <strong>{selectedLocation.title}</strong>
              </span>
              {selectedLocation.entity_id && (
                <>
                  <span className="mx-2 text-stone-300">•</span>
                  <span className="font-mono text-stone-600">entity_id: {selectedLocation.entity_id}</span>
                </>
              )}
              {selectedLocation.lat != null && selectedLocation.lng != null && (
                <>
                  <span className="mx-2 text-stone-300">•</span>
                  <span className="font-mono text-stone-600">
                    ({Number(selectedLocation.lat).toFixed(4)}, {Number(selectedLocation.lng).toFixed(4)})
                  </span>
                </>
              )}
              {hasActiveJob ? (
                <span className="ml-2 text-amber-700 font-semibold">(Terminate active scrape to start)</span>
              ) : (
                <span className="ml-2 text-[#24963F] font-bold">Ready ✓</span>
              )}
            </div>
          ) : (
            "Select a location above to start a new ScrapeJob."
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <label htmlFor="runSelector" className="text-stone-500 font-semibold">
            Scrape UUID Scope:
          </label>
          <select
            id="runSelector"
            value={activeJobFilter}
            onChange={(e) => onJobFilterChange(e.target.value)}
            className="bg-[#F8F8F8] border border-stone-300 rounded-lg px-3 py-1.5 text-xs font-semibold text-[#1C1C1C] outline-none focus:border-[#E23744] max-w-xs"
          >
            <option value="all">All Scrape Jobs</option>
            {recentJobs.map((j) => (
              <option key={j.scrap_uuid} value={j.scrap_uuid}>
                {j.location || "Job"} ({j.scrap_uuid.slice(0, 8)} • {j.status})
              </option>
            ))}
          </select>
        </div>
      </div>
    </section>
  );
}
