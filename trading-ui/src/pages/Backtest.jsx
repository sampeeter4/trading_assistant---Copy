import { useMemo, useState } from "react";
import { runAutoBacktest } from "../api/api";
import toast from "react-hot-toast";
import Spinner from "../components/Spinner";
import Layout from "../components/Layout";

function formatDate(date) {
  return date.toISOString().slice(0, 10);
}

function getDefaultDates() {
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - 30);
  return {
    startDate: formatDate(start),
    endDate: formatDate(end),
  };
}

export default function Backtest() {
  const defaults = useMemo(() => getDefaultDates(), []);

  const [symbol, setSymbol] = useState("RELIANCE");
  const [interval, setInterval] = useState("5minute");
  const [startDate, setStartDate] = useState(defaults.startDate);
  const [endDate, setEndDate] = useState(defaults.endDate);
  const [capital, setCapital] = useState("100000");
  const [riskPercent, setRiskPercent] = useState("0.01");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleBacktest = async () => {
    if (!symbol.trim()) {
      toast.error("Symbol is required");
      return;
    }

    if (!startDate || !endDate) {
      toast.error("Start and end dates are required");
      return;
    }

    if (startDate > endDate) {
      toast.error("Start date must be before end date");
      return;
    }

    const parsedCapital = Number(capital);
    const parsedRiskPercent = Number(riskPercent);

    if (!Number.isFinite(parsedCapital) || parsedCapital <= 0) {
      toast.error("Capital must be a positive number");
      return;
    }

    if (!Number.isFinite(parsedRiskPercent) || parsedRiskPercent <= 0) {
      toast.error("Risk percent must be a positive decimal");
      return;
    }

    try {
      setLoading(true);
      const res = await runAutoBacktest({
        symbol: symbol.trim().toUpperCase(),
        interval,
        start_date: startDate,
        end_date: endDate,
        capital: parsedCapital,
        risk_percent: parsedRiskPercent,
      });

      if (res?.data?.error) {
        toast.error(res.data.error);
        setData(null);
        return;
      }

      setData(res.data);
    } catch {
      toast.error("Backtest failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Layout>
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">
            Strategy Validation
          </p>
          <h1 className="text-3xl md:text-4xl font-extrabold leading-tight">
            Backtest Engine
          </h1>
        </div>
      </div>

      <div className="mt-8 bg-slate-900/60 border border-slate-800 rounded-2xl p-4 md:p-5">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <input
            type="text"
            placeholder="Symbol or instrument key"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            className="px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />

          <select
            value={interval}
            onChange={(e) => setInterval(e.target.value)}
            className="px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          >
            <option value="1minute">1minute</option>
            <option value="5minute">5minute</option>
            <option value="15minute">15minute</option>
            <option value="30minute">30minute</option>
            <option value="day">day</option>
          </select>

          <input
            type="number"
            placeholder="Capital"
            value={capital}
            onChange={(e) => setCapital(e.target.value)}
            className="px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />

          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />

          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />

          <input
            type="number"
            step="0.001"
            placeholder="Risk Percent (decimal)"
            value={riskPercent}
            onChange={(e) => setRiskPercent(e.target.value)}
            className="px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />
        </div>

        <div className="mt-3">
          <button
            onClick={handleBacktest}
            disabled={loading}
            className="px-6 py-3 rounded-xl font-bold bg-gradient-to-r from-emerald-400 to-cyan-400 text-slate-900 shadow-lg shadow-emerald-500/30 hover:opacity-90 transition disabled:opacity-60"
          >
            {loading ? "Running..." : "Run Auto Backtest"}
          </button>
        </div>
      </div>

      {loading && <Spinner />}

      {data && !data.error && (
        <div className="mt-8 text-white">
          <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-4 gap-4 mb-6">
            <MetricCard title="Symbol" value={data.symbol} />
            <MetricCard title="Interval" value={data.interval} />
            <MetricCard title="Instrument" value={data.instrument_key || "-"} />
            <MetricCard title="Candles" value={data.candles_fetched} />
            <MetricCard title="Strategy Rows" value={data.strategy_rows} />
            <MetricCard title="Total Trades" value={data.total_trades} />
            <MetricCard title="Wins" value={data.wins} />
            <MetricCard title="Losses" value={data.losses} />
            <MetricCard title="Win Rate" value={`${data.win_rate}%`} />
            <MetricCard title="Expectancy (R)" value={data.expectancy_R} />
            <MetricCard title="Avg R Per Win" value={data.average_R_per_win} />
            <MetricCard title="Max Drawdown (R)" value={data.max_drawdown_R} />
            <MetricCard
              title="DD % Risk Unit"
              value={`${data.max_drawdown_percent_of_risk_unit}%`}
            />
          </div>

          <div className="bg-slate-900/60 border border-slate-800 p-6 rounded-2xl">
            <h2 className="text-lg font-bold mb-4">Trade Results</h2>
            {Array.isArray(data.results) && data.results.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead>
                    <tr className="text-slate-300 border-b border-slate-700">
                      <th className="text-left py-2 pr-4">#</th>
                      <th className="text-left py-2 pr-4">Signal</th>
                      <th className="text-left py-2 pr-4">Result</th>
                      <th className="text-left py-2 pr-4">Entry</th>
                      <th className="text-left py-2 pr-4">Stop</th>
                      <th className="text-left py-2 pr-4">Target2</th>
                      <th className="text-left py-2 pr-4">R</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.results.map((trade, index) => (
                      <tr key={index} className="border-b border-slate-800/70">
                        <td className="py-2 pr-4">{index + 1}</td>
                        <td className="py-2 pr-4">{trade.signal}</td>
                        <td
                          className={`py-2 pr-4 font-semibold ${
                            trade.result === "WIN" ? "text-emerald-300" : "text-rose-300"
                          }`}
                        >
                          {trade.result}
                        </td>
                        <td className="py-2 pr-4">{trade.entry}</td>
                        <td className="py-2 pr-4">{trade.stop_loss}</td>
                        <td className="py-2 pr-4">{trade.target2}</td>
                        <td className="py-2 pr-4">{trade.r_multiple}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-slate-400">No closed trades generated from this dataset.</p>
            )}
          </div>
        </div>
      )}
    </Layout>
  );
}

function MetricCard({ title, value }) {
  return (
    <div className="bg-slate-900/60 border border-slate-800 p-4 rounded-2xl">
      <p className="text-xs uppercase tracking-wide text-slate-400 mb-1">{title}</p>
      <h3 className="text-xl font-extrabold text-slate-100">{value}</h3>
    </div>
  );
}
