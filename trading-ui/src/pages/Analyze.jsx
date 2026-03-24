import { useState, useEffect } from "react";
import { getLiveAnalysis, getLiveChart, getLivePrice } from "../api/api";
import toast from "react-hot-toast";
import Spinner from "../components/Spinner";
import Layout from "../components/Layout";
import CandleChart from "../components/CandleChart";

export default function Analyze() {
  const [symbolInput, setSymbolInput] = useState("");
  const [symbol, setSymbol] = useState("");
  const [loading, setLoading] = useState(false);
  const [livePrice, setLivePrice] = useState(null);
  const [liveSignal, setLiveSignal] = useState(null);
  const [chartData, setChartData] = useState(null);
  const [chartError, setChartError] = useState("");
  const [chartType, setChartType] = useState("heikinAshi");
  const [errorMessage, setErrorMessage] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  useEffect(() => {
    if (!symbol) {
      setLivePrice(null);
      setLiveSignal(null);
      setChartData(null);
      setChartError("");
      setErrorMessage("");
      setLastUpdated(null);
      return;
    }

    let cancelled = false;

    const fetchLiveSignal = async (isInitial = false) => {
      try {
        if (isInitial) {
          setLoading(true);
        }

        const [chartResult, analysisResult, priceResult] = await Promise.allSettled([
          getLiveChart(symbol),
          getLiveAnalysis(symbol),
          getLivePrice(symbol),
        ]);

        if (!cancelled) {
          const chartPayload =
            chartResult.status === "fulfilled" ? chartResult.value?.data || {} : {};
          const analysisPayload =
            analysisResult.status === "fulfilled"
              ? analysisResult.value?.data || {}
              : {};
          const pricePayload =
            priceResult.status === "fulfilled" ? priceResult.value?.data || {} : {};

          if (chartPayload.error) {
            setChartData(null);
            setChartError(chartPayload.error);
          } else if (chartResult.status === "fulfilled") {
            setChartData(chartPayload);
            setChartError("");
          } else {
            setChartData(null);
            setChartError("Live chart unavailable");
          }

          setLivePrice(pricePayload.live_price ?? null);
          setLiveSignal({
            signal: analysisPayload.signal || "NO_TRADE",
            entry: analysisPayload.entry,
            stop_loss: analysisPayload.stop_loss,
            target1: analysisPayload.target1,
            target2: analysisPayload.target2,
            risk_reward: analysisPayload.risk_reward,
            buy_trigger: analysisPayload.buy_trigger,
            sell_trigger: analysisPayload.sell_trigger,
            message: analysisPayload.message,
            strategies_used: analysisPayload.strategies_used,
            strategy_points: analysisPayload.strategy_points,
          });

          if (
            analysisResult.status === "rejected" &&
            priceResult.status === "rejected"
          ) {
            setErrorMessage("Live data unavailable");
          } else if (analysisResult.status === "rejected") {
            setErrorMessage("Signal unavailable");
          } else if (priceResult.status === "rejected") {
            setErrorMessage("Live price unavailable");
          } else {
            setErrorMessage("");
          }

          setLastUpdated(new Date());
        }
      } catch (err) {
        if (!cancelled) {
          const message = err?.response?.data?.error || err?.message || "Live analysis unavailable";
          setErrorMessage(message);
          setLivePrice(null);
          setLiveSignal(null);
          setChartData(null);
          setChartError("Live chart unavailable");
          setLastUpdated(null);
        }
      } finally {
        if (!cancelled && isInitial) {
          setLoading(false);
        }
      }
    };

    fetchLiveSignal(true);
    const interval = setInterval(fetchLiveSignal, 15000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [symbol]);

  const handleStartMonitoring = () => {
    if (!symbolInput.trim()) {
      toast.error("Please enter a stock symbol");
      return;
    }

    setSymbol(symbolInput.trim().toUpperCase());
  };

  const noTradeMessage =
    liveSignal?.message || "No valid setup according to strategy conditions.";
  const isMarketClosed = noTradeMessage.toLowerCase().includes("market closed");
  const hasTriggerLevels =
    liveSignal?.buy_trigger !== undefined || liveSignal?.sell_trigger !== undefined;
  const formatTrigger = (value) => {
    if (value === null || value === undefined) return "-";
    const numeric = Number(value);
    return Number.isFinite(numeric) ? numeric.toFixed(2) : "-";
  };
  const chartLevels = {
    ...(chartData?.levels || {}),
    buy_trigger: chartData?.levels?.buy_trigger ?? liveSignal?.buy_trigger,
    sell_trigger: chartData?.levels?.sell_trigger ?? liveSignal?.sell_trigger,
    entry: chartData?.levels?.entry ?? liveSignal?.entry,
    stop_loss: chartData?.levels?.stop_loss ?? liveSignal?.stop_loss,
    target1: chartData?.levels?.target1 ?? liveSignal?.target1,
    target2: chartData?.levels?.target2 ?? liveSignal?.target2,
  };

  return (
    <Layout>
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">
            Single Stock Engine
          </p>
          <h1 className="text-3xl md:text-4xl font-extrabold leading-tight">
            Live Monitoring
          </h1>
        </div>
      </div>

      <div className="mt-8 bg-slate-900/60 border border-slate-800 rounded-2xl p-4 md:p-5">
        <div className="flex flex-col md:flex-row gap-3">
          <input
            type="text"
            placeholder="Enter stock (e.g. TCS)"
            value={symbolInput}
            onChange={(e) => setSymbolInput(e.target.value)}
            className="flex-1 px-4 py-3 rounded-xl bg-slate-800/70 border border-slate-700 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />
          <button
            onClick={handleStartMonitoring}
            disabled={loading}
            className="px-6 py-3 rounded-xl font-bold bg-gradient-to-r from-emerald-400 to-cyan-400 text-slate-900 shadow-lg shadow-emerald-500/30 hover:opacity-90 transition disabled:opacity-60"
          >
            {loading ? "Starting..." : "Start Monitoring"}
          </button>
        </div>
      </div>

      {loading && <Spinner />}

      {symbol && (
        <div className="mt-6 bg-slate-900/60 border border-slate-800 rounded-2xl p-5 md:p-6">
          <h2 className="text-2xl font-extrabold tracking-tight">{symbol}</h2>
          <div className="mt-4 bg-slate-800/80 border border-slate-700 rounded-xl p-4">
            <h3 className="text-sm uppercase tracking-wide text-slate-300">
              Live Monitoring
            </h3>
            <p className="mt-2 text-lg">
              Live Price:{" "}
              <span className="font-semibold">
                {livePrice !== null ? `INR ${livePrice}` : "-"}
              </span>
            </p>
            <div className="mt-4 border-t border-slate-700 pt-3">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h4 className="text-sm uppercase tracking-wide text-slate-300">
                  {chartType === "heikinAshi"
                    ? "Live Heikin Ashi Chart"
                    : "Live Candle Chart"}
                </h4>
                <div className="flex items-center gap-2">
                  <p className="text-xs text-slate-400">
                    {(chartData?.interval || "5minute").replace("minute", "m")} candles
                  </p>
                  <div className="inline-flex rounded-lg border border-slate-600 bg-slate-900/60 p-1">
                    <button
                      type="button"
                      onClick={() => setChartType("heikinAshi")}
                      className={`px-2 py-1 text-[11px] rounded-md transition ${
                        chartType === "heikinAshi"
                          ? "bg-cyan-500/30 text-cyan-200"
                          : "text-slate-300 hover:text-white"
                      }`}
                    >
                      Heikin Ashi
                    </button>
                    <button
                      type="button"
                      onClick={() => setChartType("candles")}
                      className={`px-2 py-1 text-[11px] rounded-md transition ${
                        chartType === "candles"
                          ? "bg-cyan-500/30 text-cyan-200"
                          : "text-slate-300 hover:text-white"
                      }`}
                    >
                      Candles
                    </button>
                  </div>
                </div>
              </div>
              {Array.isArray(chartData?.candles) && chartData.candles.length > 0 ? (
                <div className="mt-3 rounded-xl border border-slate-700 bg-slate-900/70 p-2">
                  <CandleChart
                    candles={chartData.candles}
                    ema20={chartData?.indicators?.ema20 || []}
                    ema50={chartData?.indicators?.ema50 || []}
                    vwap={chartData?.indicators?.vwap || []}
                    levels={chartLevels}
                    zones={chartData?.zones || []}
                    chartType={chartType}
                  />
                </div>
              ) : (
                <p className="mt-3 text-sm text-slate-400">
                  Live chart data unavailable.
                </p>
              )}
              <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-slate-300">
                <span className="px-2 py-1 rounded-md bg-cyan-900/40 border border-cyan-500/40">
                  EMA20
                </span>
                <span className="px-2 py-1 rounded-md bg-orange-900/40 border border-orange-500/40">
                  EMA50
                </span>
                <span className="px-2 py-1 rounded-md bg-violet-900/40 border border-violet-500/40">
                  VWAP
                </span>
                <span className="px-2 py-1 rounded-md bg-emerald-900/40 border border-emerald-500/40">
                  BUY Trigger
                </span>
                <span className="px-2 py-1 rounded-md bg-rose-900/40 border border-rose-500/40">
                  SELL Trigger
                </span>
                <span className="px-2 py-1 rounded-md bg-sky-900/40 border border-sky-500/40">
                  Consolidation Box
                </span>
                <span className="px-2 py-1 rounded-md bg-emerald-900/40 border border-emerald-500/40">
                  BUY Breakout Zone
                </span>
                <span className="px-2 py-1 rounded-md bg-rose-900/40 border border-rose-500/40">
                  SELL Breakout Zone
                </span>
              </div>
              {chartError && (
                <p className="mt-2 text-xs text-rose-300">Chart: {chartError}</p>
              )}
            </div>
            <div className="mt-4 border-t border-slate-700 pt-3">
              <h4 className="text-sm uppercase tracking-wide text-slate-300">
                Live Signal
              </h4>
              {liveSignal?.signal === "BUY" && (
                <div className="mt-4 p-4 rounded-xl bg-emerald-900/40 border border-emerald-500 text-sm space-y-1">
                  <h3 className="text-emerald-400 font-bold text-lg">BUY</h3>
                  <p>Entry: {liveSignal.entry ?? "-"}</p>
                  <p>Stop Loss: {liveSignal.stop_loss ?? "-"}</p>
                  <p>Target 1: {liveSignal.target1 ?? "-"}</p>
                  <p>Target 2: {liveSignal.target2 ?? "-"}</p>
                  <p>Risk Reward: 1:{liveSignal.risk_reward ?? "-"}</p>
                  {liveSignal.message && (
                    <p className="text-xs text-amber-300">{liveSignal.message}</p>
                  )}
                </div>
              )}
              {liveSignal?.signal === "SELL" && (
                <div className="mt-4 p-4 rounded-xl bg-rose-900/40 border border-rose-500 text-sm space-y-1">
                  <h3 className="text-rose-400 font-bold text-lg">SELL</h3>
                  <p>Entry: {liveSignal.entry ?? "-"}</p>
                  <p>Stop Loss: {liveSignal.stop_loss ?? "-"}</p>
                  <p>Target 1: {liveSignal.target1 ?? "-"}</p>
                  <p>Target 2: {liveSignal.target2 ?? "-"}</p>
                  <p>Risk Reward: 1:{liveSignal.risk_reward ?? "-"}</p>
                  {liveSignal.message && (
                    <p className="text-xs text-amber-300">{liveSignal.message}</p>
                  )}
                </div>
              )}
              {liveSignal?.signal === "NO_TRADE" && (
                <div className="mt-4 p-4 rounded-xl bg-gray-800 border border-gray-600">
                  <h3 className="text-gray-400 font-semibold">No Trade</h3>
                  <p
                    className={`text-sm ${
                      isMarketClosed ? "text-amber-300" : "text-gray-500"
                    }`}
                  >
                    {noTradeMessage}
                  </p>
                  {hasTriggerLevels && (
                    <div className="mt-3 rounded-lg border border-slate-600/70 bg-slate-900/50 p-3 text-xs space-y-1">
                      <p className="text-emerald-300">
                        BUY Trigger:{" "}
                        <span className="font-semibold">
                          {formatTrigger(liveSignal.buy_trigger)}
                        </span>
                      </p>
                      <p className="text-rose-300">
                        SELL Trigger:{" "}
                        <span className="font-semibold">
                          {formatTrigger(liveSignal.sell_trigger)}
                        </span>
                      </p>
                      <p className="text-slate-400">
                        Trade becomes valid only if price breaks these levels.
                      </p>
                    </div>
                  )}
                  {Array.isArray(liveSignal?.strategy_points) &&
                    liveSignal.strategy_points.length > 0 && (
                      <div className="mt-3">
                        <p className="text-xs uppercase tracking-wide text-slate-300">
                          Strategy Points
                        </p>
                        <div className="mt-2 space-y-1">
                          {liveSignal.strategy_points.map((point, idx) => (
                            <p key={`point-${idx}`} className="text-xs text-slate-400">
                              {idx + 1}. {point}
                            </p>
                          ))}
                        </div>
                      </div>
                    )}
                  {Array.isArray(liveSignal?.strategies_used) &&
                    liveSignal.strategies_used.length > 0 && (
                      <div className="mt-3">
                        <p className="text-xs uppercase tracking-wide text-slate-300">
                          Strategies Used
                        </p>
                        <div className="mt-2 space-y-1">
                          {liveSignal.strategies_used.map((name, idx) => (
                            <p key={`strategy-${idx}`} className="text-xs text-slate-400">
                              {idx + 1}. {name}
                            </p>
                          ))}
                        </div>
                      </div>
                    )}
                </div>
              )}
            </div>
            <p className="mt-2 text-slate-400">
              Last Updated: {lastUpdated ? lastUpdated.toLocaleTimeString() : "-"}
            </p>
            {errorMessage && (
              <p className="mt-3 text-sm text-rose-300">Error: {errorMessage}</p>
            )}
          </div>
        </div>
      )}
    </Layout>
  );
}
