import pandas as pd

from main import analyze


def scan_universe(stocks, capital=100000):

    results = []

    for stock in stocks:
        try:
            data = analyze(stock, capital=capital)
            if isinstance(data, dict) and "error" not in data:
                results.append(data)
        except Exception:
            continue

    df = pd.DataFrame(results)

    if df.empty:
        print("No valid stocks.")
        return df

    df = df[df["decision"] != "NO TRADE"]

    if df.empty:
        print("No actionable signals.")
        return df

    df.sort_values(by=["confidence_percent", "score"], ascending=False, inplace=True)

    return df


def allocate_portfolio(df, total_capital=100000, max_positions=3):

    if df is None or df.empty:
        return df

    top = df.head(max_positions).copy()

    capital_per_trade = total_capital / max_positions if max_positions > 0 else 0

    top["allocated_capital"] = capital_per_trade

    return top
