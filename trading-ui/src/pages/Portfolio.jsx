import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout";
import { scanMarket } from "../api/api";

const formatPrice = (value) => {
  const numeric = Number(value);
  return Number.isFinite(numeric) ? numeric.toFixed(2) : "-";
};

const signalBadgeClass = (signal) =>
  signal === "BUY"
    ? "bg-emerald-500/20 text-emerald-300 border border-emerald-400/40"
    : "bg-rose-500/20 text-rose-300 border border-rose-400/40";

const Portfolio = () => {
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState([]);
  const [timeframe, setTimeframe] = useState("5m");
  const [lastUpdated, setLastUpdated] = useState(null);
  const [scanDuration, setScanDuration] = useState(null);
  const [scanCountdown, setScanCountdown] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");

  const navigate = useNavigate();

  const runScan = async () => {
    try {
      setLoading(true);
      setErrorMessage("");

      // Scan a broader universe (300 stocks) for better coverage
      const response = await scanMarket(timeframe, 50, 10, 300);
      const payload = Array.isArray(response?.data) ? response.data : [];

      setResults(payload);
      setLastUpdated(new Date().toLocaleTimeString());
      if (payload.length > 0 && typeof payload[0].scan_duration === "number") {
        setScanDuration(payload[0].scan_duration);
      } else {
        setScanDuration(null);
      }
    } catch (error) {
      const message =
        error?.response?.data?.error || error?.message || "Market scan failed";
      setErrorMessage(message);
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runScan();
    const interval = setInterval(runScan, 60000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timeframe]);

  // 10-second visual countdown while a scan is running
  useEffect(() => {
    if (!loading) {
      setScanCountdown(null);
      return undefined;
    }

    // Start at 10 seconds for each new scan
    setScanCountdown(10);

    const id = setInterval(() => {
      setScanCountdown((prev) => {
        if (prev === null || prev <= 1) {
          clearInterval(id);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(id);
  }, [loading]);

  return (
    <Layout>
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">
            Live Market Sweep
          </p>
          <h1 className="text-3xl md:text-4xl font-extrabold leading-tight">
            Portfolio Scanner
          </h1>
          <p className="text-sm text-slate-400 mt-2">
            Top 10 setups | Penny filter applied (price {">="} 50) | Refresh 60s
          </p>
          {(lastUpdated || scanDuration !== null) && (
            <p className="text-sm text-slate-400 mt-1">
              {lastUpdated && <>Last updated {lastUpdated}</>}
              {lastUpdated && scanDuration !== null && " • "}
              {scanDuration !== null && <>Scan time {scanDuration.toFixed(2)}s</>}
            </p>
          )}
        </div>

        <div className="flex gap-3 items-center flex-wrap">
          <div className="flex items-center gap-2 bg-slate-800/70 border border-slate-700 px-3 py-2 rounded-xl">
            <span className="text-xs font-semibold text-slate-300">Timeframe</span>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value)}
              className="bg-black text-white font-semibold focus:outline-none border border-slate-600 rounded-lg px-2 py-1"
            >
              <option className="bg-black text-white" value="5m">
                5 Minute
              </option>
              <option className="bg-black text-white" value="15m">
                15 Minute
              </option>
            </select>
          </div>

          <button
            onClick={runScan}
            disabled={loading}
            className="bg-gradient-to-r from-emerald-400 to-cyan-400 text-slate-900 px-5 py-2 rounded-xl font-bold shadow-lg shadow-emerald-500/30 hover:opacity-90 transition disabled:opacity-60"
          >
            {loading ? "Scanning..." : "Run Scan"}
          </button>
        </div>
      </div>

      {loading && (
        <div className="mt-6 flex items-center gap-3 text-slate-200">
          <div className="h-5 w-5 rounded-full border-2 border-cyan-400 border-t-transparent animate-spin"></div>
          <span className="text-sm tracking-wide">
            Scanning market...
            {scanCountdown !== null && scanCountdown >= 0 &&
              ` (time left: ${scanCountdown}s)`}
          </span>
        </div>
      )}

      {errorMessage && (
        <div className="mt-6 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          {errorMessage}
        </div>
      )}

      {results.length > 0 && (
        <div className="mt-8 bg-slate-900/60 border border-slate-800 rounded-2xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-900/80 text-slate-300 uppercase tracking-wide text-xs">
                <tr>
                  <th className="text-left px-4 py-3">Stock</th>
                  <th className="text-left px-4 py-3">Signal</th>
                  <th className="text-left px-4 py-3">Mode</th>
                  <th className="text-right px-4 py-3">Price</th>
                  <th className="text-right px-4 py-3">Entry</th>
                  <th className="text-right px-4 py-3">Stop Loss</th>
                  <th className="text-right px-4 py-3">Target 1</th>
                  <th className="text-right px-4 py-3">Target 2</th>
                  <th className="text-right px-4 py-3">RR</th>
                  <th className="text-right px-4 py-3">Score</th>
                </tr>
              </thead>
              <tbody>
                {results.map((stock, index) => (
                  <tr
                    key={`${stock.symbol}-${index}`}
                    onClick={() => navigate(`/analyze/${stock.symbol}`)}
                    className="border-t border-slate-800/80 hover:bg-slate-800/40 cursor-pointer"
                  >
                    <td className="px-4 py-3 font-bold text-slate-100">
                      <div className="flex items-center gap-2">
                        <span>{stock.symbol}</span>
                        {index === 0 && (
                          <span className="text-[10px] uppercase tracking-wide bg-amber-300 text-slate-900 px-2 py-1 rounded-full">
                            Top Pick
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-1 rounded-full text-xs font-semibold ${signalBadgeClass(
                          stock.signal
                        )}`}
                      >
                        {stock.signal}
                      </span>
                    </td>
                    <td className="px-4 py-3 uppercase text-xs text-slate-300">
                      {stock.mode || "-"}
                    </td>
                    <td className="px-4 py-3 text-right">INR {formatPrice(stock.price)}</td>
                    <td className="px-4 py-3 text-right">{formatPrice(stock.entry)}</td>
                    <td className="px-4 py-3 text-right">{formatPrice(stock.stop_loss)}</td>
                    <td className="px-4 py-3 text-right">{formatPrice(stock.target1)}</td>
                    <td className="px-4 py-3 text-right">{formatPrice(stock.target2)}</td>
                    <td className="px-4 py-3 text-right">{formatPrice(stock.risk_reward)}</td>
                    <td className="px-4 py-3 text-right">{formatPrice(stock.score)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {results.length === 0 && !loading && !errorMessage && (
        <div className="mt-8 text-slate-400">No valid trade setups found.</div>
      )}
    </Layout>
  );
};

export default Portfolio;
