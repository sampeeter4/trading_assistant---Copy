def get_strategy_parameters(regime):

    if regime == "Trending":
        return {
            "threshold": 17,
            "atr_multiplier": 1.2,
            "reward_multiplier": 2.5,
        }

    if regime == "Sideways":
        return {
            "threshold": 14,
            "atr_multiplier": 1.0,
            "reward_multiplier": 1.5,
        }

    if regime == "High Volatility":
        return {
            "threshold": 18,
            "atr_multiplier": 1.5,
            "reward_multiplier": 2.0,
        }

    return {
        "threshold": 15,
        "atr_multiplier": 1.0,
        "reward_multiplier": 2.0,
    }
