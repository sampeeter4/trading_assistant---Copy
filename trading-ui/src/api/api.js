import axios from "axios";

const API = axios.create({
  baseURL: "http://127.0.0.1:8000",
});

export const getTrades = () => API.get("/trades");

export const scanPortfolio = () => API.get("/scan");

export const scanMarket = (
  timeframe = "5m",
  minPrice = 50,
  limit = 10,
  universeSize = 300
) =>
  API.get("/scan-market", {
    params: {
      timeframe,
      min_price: minPrice,
      limit,
      universe_size: universeSize,
    },
  });

export const runBacktest = (symbol) =>
  API.get(`/backtest?stock=${symbol}`);

export const runStrategyBacktest = (payload) =>
  API.post("/run-backtest", payload);

export const runAutoBacktest = (payload) =>
  API.post("/run-backtest-auto", payload);

export const getLiveAnalysis = (symbol) =>
  API.get("/analyze-live", { params: { symbol } });

export const getLivePrice = (symbol) =>
  API.get(`/live-price/${symbol}`);

export const getLiveChart = (symbol) =>
  API.get(`/live-chart/${symbol}`);

export default API;
