import { GOOGLE_LOGIN_URL } from "../config/env";

export default function LoginPage() {
  return (
    <div className="min-h-screen bg-[#F8F8F8] flex items-center justify-center px-4">
      <div className="w-full max-w-md bg-white border border-stone-200 rounded-2xl p-8 shadow-sm text-center space-y-5">
        <div className="w-12 h-12 mx-auto rounded-2xl bg-[#E23744] flex items-center justify-center shadow-md shadow-rose-600/20">
          <span className="text-white font-black italic text-2xl tracking-tighter">z</span>
        </div>
        <div className="space-y-1">
          <h1 className="text-xl font-extrabold text-[#1C1C1C]">Sign in to Zomato Intelligence</h1>
          <p className="text-xs text-stone-500">
            Sign in with your Google account to access the scraper dashboard.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            window.location.href = GOOGLE_LOGIN_URL;
          }}
          className="w-full py-3 px-4 rounded-xl bg-[#E23744] hover:bg-[#cb202d] text-white font-bold text-sm transition cursor-pointer"
        >
          Continue with Google
        </button>
      </div>
    </div>
  );
}
