import { createChart } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

const LEVEL_STYLES = [
  { key: "resistance", title: "RESISTANCE", color: "#f59e0b" },
  { key: "support", title: "SUPPORT", color: "#60a5fa" },
  { key: "buy_trigger", title: "BUY TRIGGER", color: "#34d399" },
  { key: "sell_trigger", title: "SELL TRIGGER", color: "#f87171" },
  { key: "entry", title: "ENTRY", color: "#22c55e" },
  { key: "stop_loss", title: "STOP", color: "#ef4444" },
  { key: "target1", title: "TARGET 1", color: "#fbbf24" },
  { key: "target2", title: "TARGET 2", color: "#eab308" },
];

const ZONE_STYLE_MAP = {
  consolidation: {
    fill: "rgba(56, 189, 248, 0.16)",
    stroke: "#38bdf8",
    text: "#67e8f9",
  },
  breakoutBuy: {
    fill: "rgba(34, 197, 94, 0.18)",
    stroke: "#22c55e",
    text: "#86efac",
  },
  breakoutSell: {
    fill: "rgba(239, 68, 68, 0.18)",
    stroke: "#ef4444",
    text: "#fca5a5",
  },
  default: {
    fill: "rgba(148, 163, 184, 0.15)",
    stroke: "#94a3b8",
    text: "#cbd5e1",
  },
};

function toSeriesData(items = []) {
  return items
    .map((item) => {
      const timeValue = Number(item?.time);
      const value = Number(item?.value);
      if (!Number.isFinite(timeValue) || !Number.isFinite(value)) return null;
      return { time: Math.trunc(timeValue), value };
    })
    .filter(Boolean);
}

function toCandles(items = []) {
  return items
    .map((item) => {
      const timeValue = Number(item?.time);
      const open = Number(item?.open);
      const high = Number(item?.high);
      const low = Number(item?.low);
      const close = Number(item?.close);

      if (
        !Number.isFinite(timeValue) ||
        !Number.isFinite(open) ||
        !Number.isFinite(high) ||
        !Number.isFinite(low) ||
        !Number.isFinite(close)
      ) {
        return null;
      }

      return {
        time: Math.trunc(timeValue),
        open,
        high,
        low,
        close,
      };
    })
    .filter(Boolean);
}

function toHeikinAshi(candles = []) {
  if (!Array.isArray(candles) || candles.length === 0) return [];

  const heikin = [];
  let prevHaOpen = null;
  let prevHaClose = null;

  candles.forEach((candle) => {
    const { time, open, high, low, close } = candle;
    const haClose = (open + high + low + close) / 4;
    const haOpen =
      prevHaOpen === null || prevHaClose === null
        ? (open + close) / 2
        : (prevHaOpen + prevHaClose) / 2;
    const haHigh = Math.max(high, haOpen, haClose);
    const haLow = Math.min(low, haOpen, haClose);

    heikin.push({
      time,
      open: haOpen,
      high: haHigh,
      low: haLow,
      close: haClose,
    });

    prevHaOpen = haOpen;
    prevHaClose = haClose;
  });

  return heikin;
}

function normalizeZones(items = []) {
  return items
    .map((item, index) => {
      const startTime = Number(item?.start_time);
      const endTime = Number(item?.end_time);
      const high = Number(item?.high);
      const low = Number(item?.low);
      if (
        !Number.isFinite(startTime) ||
        !Number.isFinite(endTime) ||
        !Number.isFinite(high) ||
        !Number.isFinite(low)
      ) {
        return null;
      }

      const zoneHigh = Math.max(high, low);
      const zoneLow = Math.min(high, low);
      return {
        id:
          item?.id ||
          `${item?.type || "zone"}-${item?.direction || "na"}-${startTime}-${endTime}-${index}`,
        type: item?.type || "zone",
        direction: item?.direction || null,
        label: item?.label || "Zone",
        startTime: Math.trunc(Math.min(startTime, endTime)),
        endTime: Math.trunc(Math.max(startTime, endTime)),
        high: zoneHigh,
        low: zoneLow,
      };
    })
    .filter(Boolean);
}

function getZoneStyle(zone) {
  if (zone?.type === "consolidation") return ZONE_STYLE_MAP.consolidation;
  if (zone?.type === "breakout" && zone?.direction === "buy") {
    return ZONE_STYLE_MAP.breakoutBuy;
  }
  if (zone?.type === "breakout" && zone?.direction === "sell") {
    return ZONE_STYLE_MAP.breakoutSell;
  }
  return ZONE_STYLE_MAP.default;
}

export default function CandleChart({
  candles = [],
  ema20 = [],
  ema50 = [],
  vwap = [],
  levels = {},
  zones = [],
  height = 420,
  chartType = "heikinAshi",
}) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);
  const seriesRef = useRef(null);
  const priceLinesRef = useRef([]);
  const resizeObserverRef = useRef(null);
  const drawZonesRef = useRef(() => {});
  const visibleRangeHandlerRef = useRef(null);
  const zonesRef = useRef([]);
  const [zoneRects, setZoneRects] = useState([]);

  useEffect(() => {
    zonesRef.current = normalizeZones(zones);
    drawZonesRef.current();
  }, [zones]);

  useEffect(() => {
    if (!containerRef.current) return undefined;

    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth || 800,
      height,
      layout: {
        background: { color: "#020617" },
        textColor: "#cbd5e1",
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      rightPriceScale: {
        borderColor: "#334155",
      },
      timeScale: {
        borderColor: "#334155",
        timeVisible: true,
        secondsVisible: false,
      },
      crosshair: {
        vertLine: { color: "#475569" },
        horzLine: { color: "#475569" },
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#16a34a",
      borderUpColor: "#22c55e",
      wickUpColor: "#4ade80",
      downColor: "#dc2626",
      borderDownColor: "#ef4444",
      wickDownColor: "#f87171",
    });

    const ema20Series = chart.addLineSeries({
      color: "#22d3ee",
      lineWidth: 2,
      title: "EMA20",
    });
    const ema50Series = chart.addLineSeries({
      color: "#f97316",
      lineWidth: 2,
      title: "EMA50",
    });
    const vwapSeries = chart.addLineSeries({
      color: "#a78bfa",
      lineWidth: 2,
      title: "VWAP",
    });

    const drawZones = (seriesOverride) => {
      const currentChart = chartRef.current;
      const currentSeries = seriesOverride || seriesRef.current?.candleSeries;
      const container = containerRef.current;

      if (!currentChart || !currentSeries || !container) {
        setZoneRects([]);
        return;
      }

      const containerWidth = container.clientWidth || 0;
      const containerHeight = container.clientHeight || height;
      if (containerWidth <= 0 || containerHeight <= 0) {
        setZoneRects([]);
        return;
      }

      const nextRects = [];
      zonesRef.current.forEach((zone) => {
        const x1 = currentChart.timeScale().timeToCoordinate(zone.startTime);
        const x2 = currentChart.timeScale().timeToCoordinate(zone.endTime);
        const yHigh = currentSeries.priceToCoordinate(zone.high);
        const yLow = currentSeries.priceToCoordinate(zone.low);

        if (
          !Number.isFinite(x1) ||
          !Number.isFinite(x2) ||
          !Number.isFinite(yHigh) ||
          !Number.isFinite(yLow)
        ) {
          return;
        }

        let left = Math.min(x1, x2);
        let right = Math.max(x1, x2);
        let top = Math.min(yHigh, yLow);
        let bottom = Math.max(yHigh, yLow);

        if (right < 0 || left > containerWidth || bottom < 0 || top > containerHeight) {
          return;
        }

        left = Math.max(left, 0);
        right = Math.min(right, containerWidth);
        top = Math.max(top, 0);
        bottom = Math.min(bottom, containerHeight);

        const width = Math.max(right - left, 2);
        const rectHeight = Math.max(bottom - top, 2);
        const style = getZoneStyle(zone);

        nextRects.push({
          id: zone.id,
          label: zone.label,
          x: left,
          y: top,
          width,
          height: rectHeight,
          fill: style.fill,
          stroke: style.stroke,
          text: style.text,
        });
      });

      setZoneRects(nextRects);
    };

    chartRef.current = chart;
    seriesRef.current = { candleSeries, ema20Series, ema50Series, vwapSeries };
    drawZonesRef.current = drawZones;

    const onVisibleRangeChange = () => drawZones();
    chart.timeScale().subscribeVisibleTimeRangeChange(onVisibleRangeChange);
    visibleRangeHandlerRef.current = onVisibleRangeChange;

    if (typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver((entries) => {
        const entry = entries[0];
        if (!entry) return;
        chart.applyOptions({
          width: Math.max(Math.floor(entry.contentRect.width), 320),
          height,
        });
        chart.timeScale().fitContent();
        drawZones();
      });
      observer.observe(containerRef.current);
      resizeObserverRef.current = observer;
    }

    return () => {
      if (resizeObserverRef.current) {
        resizeObserverRef.current.disconnect();
      }
      if (visibleRangeHandlerRef.current) {
        chart.timeScale().unsubscribeVisibleTimeRangeChange(visibleRangeHandlerRef.current);
      }
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
      priceLinesRef.current = [];
      setZoneRects([]);
    };
  }, [height]);

  useEffect(() => {
    if (!seriesRef.current || !chartRef.current) return;

    const rawCandleData = toCandles(candles);
    const candleData =
      chartType === "heikinAshi" ? toHeikinAshi(rawCandleData) : rawCandleData;
    const ema20Data = toSeriesData(ema20);
    const ema50Data = toSeriesData(ema50);
    const vwapData = toSeriesData(vwap);

    const { candleSeries, ema20Series, ema50Series, vwapSeries } = seriesRef.current;

    candleSeries.setData(candleData);
    ema20Series.setData(ema20Data);
    ema50Series.setData(ema50Data);
    vwapSeries.setData(vwapData);

    priceLinesRef.current.forEach((line) => candleSeries.removePriceLine(line));
    priceLinesRef.current = [];

    LEVEL_STYLES.forEach((level) => {
      const price = Number(levels?.[level.key]);
      if (!Number.isFinite(price)) return;
      const line = candleSeries.createPriceLine({
        price,
        color: level.color,
        lineWidth: 2,
        axisLabelVisible: true,
        title: level.title,
      });
      priceLinesRef.current.push(line);
    });

    if (candleData.length > 0) {
      chartRef.current.timeScale().fitContent();
    }
    drawZonesRef.current(candleSeries);
  }, [candles, ema20, ema50, vwap, levels, chartType]);

  return (
    <div className="relative w-full" style={{ height: `${height}px` }}>
      <div ref={containerRef} className="w-full h-full" />
      <svg className="absolute inset-0 w-full h-full pointer-events-none">
        {zoneRects.map((zone) => (
          <g key={zone.id}>
            <rect
              x={zone.x}
              y={zone.y}
              width={zone.width}
              height={zone.height}
              fill={zone.fill}
              stroke={zone.stroke}
              strokeWidth="1"
              rx="2"
              ry="2"
            />
            <text
              x={zone.x + 6}
              y={zone.y + 13}
              fill={zone.text}
              fontSize="10"
              fontWeight="600"
            >
              {zone.label}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
