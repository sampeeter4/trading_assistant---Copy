import asyncio
import time

from analysis_pipeline import analyze_stock


class PortfolioScanner:

    def __init__(self):

        # Example NSE Watchlist
        self.watchlist = [
            "TCS",
            "RELIANCE",
            "INFY",
            "HDFCBANK",
            "ICICIBANK",
            "LT",
            "SBIN",
            "AXISBANK",
            "ITC",
            "BHARTIARTL",
            "MARUTI",
            "ASIANPAINT",
        ]

        # Only show stocks above this probability
        self.minimum_probability = 60

        # Simple in-memory cache
        self.last_scan_time: float = 0.0
        self.cache: list[dict] = []

    # -------------------------------------------------
    # Async wrapper for analyze_stock
    # -------------------------------------------------
    async def analyze_symbol(self, symbol: str, timeframe: str = "5m"):

        loop = asyncio.get_event_loop()

        try:
            analysis = await loop.run_in_executor(
                None, analyze_stock, symbol, timeframe
            )

            if (
                analysis["decision"] != "NO TRADE"
                and analysis["probability"] >= self.minimum_probability
            ):
                return {
                    "symbol": analysis["symbol"],
                    "price": analysis["price"],
                    "probability": analysis["probability"],
                    "decision": analysis["decision"],
                }

        except Exception as e:
            print(f"Error scanning {symbol}: {e}")

        return None

    # -------------------------------------------------
    # Async Scan Function with simple caching
    # -------------------------------------------------
    async def scan(self, timeframe: str = "5m"):

        current_time = time.time()

        # Return cached results if last scan was within 60 seconds
        cache_key = timeframe

        if (
            current_time - self.last_scan_time < 60
            and self.cache
            and self.cache.get("timeframe") == cache_key
        ):
            return self.cache["results"]

        tasks = [self.analyze_symbol(symbol, timeframe) for symbol in self.watchlist]

        results = await asyncio.gather(*tasks)

        # Remove None results
        filtered = [r for r in results if r is not None]

        # Sort by probability
        filtered.sort(key=lambda x: x["probability"], reverse=True)

        top_results = filtered[:10]

        # Update cache
        self.cache = {"timeframe": cache_key, "results": top_results}
        self.last_scan_time = current_time

        return top_results
