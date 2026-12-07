export default function NotificationBanner({ notification, onDismiss }) {
  if (!notification) return null;

  const tone =
    notification.type === "error"
      ? "bg-rose-50 border-rose-300 text-[#B91C1C]"
      : notification.type === "warning"
      ? "bg-amber-50 border-amber-300 text-amber-900"
      : "bg-emerald-50 border-emerald-300 text-[#166534]";

  return (
    <div
      className={`rounded-xl px-4 py-3 text-xs font-semibold flex items-center justify-between gap-3 border shadow-xs ${tone}`}
    >
      <span>{notification.message}</span>
      <button
        type="button"
        onClick={onDismiss}
        className="text-stone-500 hover:text-stone-900 font-bold px-2"
      >
        ✕
      </button>
    </div>
  );
}
