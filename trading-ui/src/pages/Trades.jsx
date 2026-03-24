import { useEffect, useState } from "react";
import { getTrades } from "../api/api";
import toast from "react-hot-toast";
import Spinner from "../components/Spinner";
import Layout from "../components/Layout";

const decisionTone = (decision = "") => {
  if (decision.includes("BUY")) {
    return "bg-emerald-500/20 text-emerald-300 border border-emerald-400/40";
  }
  if (decision.includes("SELL")) {
    return "bg-rose-500/20 text-rose-300 border border-rose-400/40";
  }
  return "bg-slate-700 text-slate-200 border border-slate-600";
};

export default function Trades() {
  const [trades, setTrades] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchTrades();
  }, []);

  const fetchTrades = async () => {
    try {
      setLoading(true);
      const res = await getTrades();

      const list = res.data?.trades || [];
      const sorted = list.sort(
        (a, b) => new Date(b.timestamp) - new Date(a.timestamp)
      );

      setTrades(sorted);
    } catch (err) {
      toast.error("Error loading trades");
    } finally {
      setLoading(false);
    }
  };

  const filteredTrades = trades.filter((t) =>
    (t.stock || "").toLowerCase().includes(search.toLowerCase())
  );

  return (
    <Layout>
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">
            Executions
          </p>
          <h1 className="text-3xl md:text-4xl font-extrabold leading-tight">
            Trade History
          </h1>
        </div>
      </div>

      <div className="mt-6">
        <input
          type="text"
          placeholder="Search by stock..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400 w-full md:w-72"
        />
      </div>

      {loading && <Spinner />}

      {!loading && (
        <div className="mt-6 bg-slate-900/60 border border-slate-800 rounded-2xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-800/80 text-left text-slate-300">
                <tr>
                  <th className="px-4 py-3">Stock</th>
                  <th className="px-4 py-3">Decision</th>
                  <th className="px-4 py-3">Price</th>
                  <th className="px-4 py-3">Stop</th>
                  <th className="px-4 py-3">Target</th>
                  <th className="px-4 py-3">Confidence</th>
                  <th className="px-4 py-3">Time</th>
                </tr>
              </thead>
              <tbody>
                {filteredTrades.map((t) => (
                  <tr key={t.id} className="border-t border-slate-800 text-slate-200">
                    <td className="px-4 py-3 font-semibold">{t.stock}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-3 py-1 text-xs font-semibold rounded-full ${decisionTone(
                          t.decision
                        )}`}
                      >
                        {t.decision}
                      </span>
                    </td>
                    <td className="px-4 py-3">INR {t.price}</td>
                    <td className="px-4 py-3">{t.stop_loss || "-"}</td>
                    <td className="px-4 py-3">{t.target || "-"}</td>
                    <td className="px-4 py-3">{t.confidence}%</td>
                    <td className="px-4 py-3 text-slate-400">
                      {new Date(t.timestamp).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {filteredTrades.length === 0 && (
            <p className="px-4 py-4 text-sm text-slate-400">No trades found.</p>
          )}
        </div>
      )}
    </Layout>
  );
}
