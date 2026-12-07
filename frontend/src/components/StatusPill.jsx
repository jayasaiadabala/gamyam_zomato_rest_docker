export default function StatusPill({ status }) {
  const normalized = (status || "pending").toLowerCase();
  const styles = {
    completed: "bg-emerald-50 text-[#24963F] border-emerald-200",
    running: "bg-sky-50 text-sky-700 border-sky-200",
    in_progress: "bg-sky-50 text-sky-700 border-sky-200",
    discovering: "bg-sky-50 text-sky-700 border-sky-200",
    processing: "bg-sky-50 text-sky-700 border-sky-200",
    queued: "bg-indigo-50 text-indigo-700 border-indigo-200",
    pending: "bg-stone-100 text-stone-600 border-stone-200",
    retrying: "bg-amber-50 text-amber-700 border-amber-200",
    terminated: "bg-orange-50 text-orange-700 border-orange-200",
    failed: "bg-rose-50 text-[#E23744] border-rose-200",
  };
  const dotColors = {
    completed: "bg-[#24963F]",
    running: "bg-sky-500 animate-pulse",
    in_progress: "bg-sky-500 animate-pulse",
    discovering: "bg-sky-500 animate-pulse",
    processing: "bg-sky-500 animate-pulse",
    queued: "bg-indigo-500",
    pending: "bg-stone-400",
    retrying: "bg-amber-500",
    terminated: "bg-orange-500",
    failed: "bg-[#E23744]",
  };

  const cls = styles[normalized] || "bg-stone-100 text-stone-600 border-stone-200";
  const dot = dotColors[normalized] || "bg-stone-400";

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold border whitespace-nowrap capitalize ${cls}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dot}`} />
      {normalized.replace("_", " ")}
    </span>
  );
}
