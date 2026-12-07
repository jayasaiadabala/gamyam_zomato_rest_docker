import { useState } from "react";
import ActiveJobBanner from "../components/ActiveJobBanner";
import AppHeader from "../components/AppHeader";
import FailedTasksSection from "../components/FailedTasksSection";
import JobHistoryStrip from "../components/JobHistoryStrip";
import KpiGrid from "../components/KpiGrid";
import LocationCommandDeck from "../components/LocationCommandDeck";
import NotificationBanner from "../components/NotificationBanner";
import RestaurantsTable from "../components/RestaurantsTable";
import { useDashboardPolling } from "../hooks/useDashboardPolling";
import { useLocationSearch } from "../hooks/useLocationSearch";

export default function DashboardPage({ user, onLogout }) {
  const [activeJobFilter, setActiveJobFilter] = useState("all");
  const [tableSearch, setTableSearch] = useState("");

  const {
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
  } = useDashboardPolling({ activeJobFilter, setActiveJobFilter, tableSearch });

  const locationSearch = useLocationSearch(setNotification);

  return (
    <div className="min-h-screen bg-[#F8F8F8] text-[#1C1C1C] flex flex-col">
      <AppHeader
        user={user}
        workers={workers}
        activeJobFilter={activeJobFilter}
        onLogout={onLogout}
      />

      <main className="w-full px-4 sm:px-6 lg:px-10 py-6 space-y-6 flex-1">
        <NotificationBanner notification={notification} onDismiss={() => setNotification(null)} />

        <ActiveJobBanner
          activeJob={activeJob}
          actionBusyId={actionBusyId}
          onTerminate={terminateJob}
        />

        <LocationCommandDeck
          searchContainerRef={locationSearch.searchContainerRef}
          locationQuery={locationSearch.locationQuery}
          searchResults={locationSearch.searchResults}
          showDropdown={locationSearch.showDropdown}
          searchingLocations={locationSearch.searchingLocations}
          resolvingLocation={locationSearch.resolvingLocation}
          selectedLocation={locationSearch.selectedLocation}
          hasActiveJob={hasActiveJob}
          startingScrape={startingScrape}
          activeJobFilter={activeJobFilter}
          recentJobs={recentJobs}
          onQueryChange={locationSearch.handleQueryChange}
          onFocus={locationSearch.handleFocus}
          onLockLocation={locationSearch.lockLocation}
          onStartScrape={() => launchScrape(locationSearch.selectedLocation)}
          onJobFilterChange={setActiveJobFilter}
        />

        <KpiGrid kpis={kpis} selectedJob={selectedJob} />

        <JobHistoryStrip
          recentJobs={recentJobs}
          activeJobFilter={activeJobFilter}
          loadingInitial={loadingInitial}
          onSelectJob={setActiveJobFilter}
        />

        <FailedTasksSection selectedJob={selectedJob} />

        <RestaurantsTable
          rows={rows}
          tableSearch={tableSearch}
          loadingInitial={loadingInitial}
          onSearchChange={setTableSearch}
        />
      </main>
    </div>
  );
}
