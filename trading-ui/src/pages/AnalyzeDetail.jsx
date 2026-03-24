import { useParams } from "react-router-dom";
import { useState, useEffect } from "react";
import { getLivePrice } from "../api/api";
import Layout from "../components/Layout";
import Spinner from "../components/Spinner";

const AnalyzeDetail = () => {
  const { symbol } = useParams();
  const [loading, setLoading] = useState(true);
  const [livePrice, setLivePrice] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  useEffect(() => {
    if (!symbol) {
      setLoading(false);
      return;
    }

    let cancelled = false;

    const fetchLivePrice = async (isInitial = false) => {
      try {
        if (isInitial) {
          setLoading(true);
        }

        const res = await getLivePrice(symbol.toUpperCase());
        const price = res?.data?.live_price;

        if (price === undefined || price === null) {
          throw new Error(res?.data?.error || "No live price data");
        }

        if (!cancelled) {
          setLivePrice(price);
          setErrorMessage("");
          setLastUpdated(new Date());
        }
      } catch (err) {
        if (!cancelled) {
          const message =
            err?.response?.data?.error ||
            err?.message ||
            "Live price unavailable";
          setErrorMessage(message);
          setLivePrice(null);
          setLastUpdated(null);
        }
      } finally {
        if (!cancelled && isInitial) {
          setLoading(false);
        }
      }
    };

    fetchLivePrice(true);
    const interval = setInterval(fetchLivePrice, 5000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [symbol]);

  if (loading) {
    return (
      <Layout>
        <div className="py-12">
          <Spinner />
        </div>
      </Layout>
    );
  }

  if (!symbol) {
    return (
      <Layout>
        <div className="mt-6 bg-rose-500/10 border border-rose-400/40 text-rose-200 px-4 py-3 rounded-xl">
          Invalid symbol.
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">
            Live Monitoring
          </p>
          <h1 className="text-3xl md:text-4xl font-extrabold leading-tight">
            {symbol.toUpperCase()}
          </h1>
        </div>
      </div>

      <div className="mt-6 bg-slate-900/60 border border-slate-800 rounded-2xl p-5 md:p-6">
        <h2 className="text-sm uppercase tracking-wide text-slate-300">
          Live Monitoring
        </h2>
        <p className="mt-3 text-lg">
          Live Price:{" "}
          <span className="font-semibold">
            {livePrice !== null ? `INR ${livePrice}` : "-"}
          </span>
        </p>
        <p className="mt-2 text-slate-400">
          Last Updated: {lastUpdated ? lastUpdated.toLocaleTimeString() : "-"}
        </p>
        {errorMessage && (
          <p className="mt-3 text-sm text-rose-300">Error: {errorMessage}</p>
        )}
      </div>
    </Layout>
  );
};

export default AnalyzeDetail;
