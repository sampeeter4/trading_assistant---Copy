import { Link, useLocation } from "react-router-dom";

export default function Navbar() {
  const location = useLocation();

  const isActive = (path) =>
    path === "/analyze"
      ? location.pathname === "/analyze" ||
        location.pathname.startsWith("/analyze/")
      : location.pathname === path;

  const linkStyle = (path) =>
    `px-3 py-2 rounded-xl border text-sm font-semibold transition ${
      isActive(path)
        ? "bg-emerald-400 text-slate-900 border-emerald-300 shadow-[0_8px_30px_-12px_rgba(16,185,129,0.7)]"
        : "text-slate-300 border-transparent hover:border-slate-700 hover:bg-slate-800/80 hover:text-white"
    }`;

  return (
    <nav className="sticky top-0 z-50 border-b border-slate-800/90 bg-slate-950/95 backdrop-blur">
      <div className="max-w-7xl mx-auto px-4 py-4 md:px-6 flex flex-wrap justify-between items-center gap-3">
        <h1 className="text-xl font-black tracking-tight text-transparent bg-clip-text bg-gradient-to-r from-emerald-300 to-cyan-300">
          Quant Trading System
        </h1>

        <div className="flex flex-wrap items-center gap-2">
          <Link to="/analyze" className={linkStyle("/analyze")}>
            Live Monitor
          </Link>
          <Link to="/portfolio" className={linkStyle("/portfolio")}>
            Portfolio
          </Link>
          <Link to="/trades" className={linkStyle("/trades")}>
            Trades
          </Link>
          <Link to="/backtest" className={linkStyle("/backtest")}>
            Backtest
          </Link>
        </div>
      </div>
    </nav>
  );
}
