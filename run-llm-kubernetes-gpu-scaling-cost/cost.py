"""python cost.py : cost per million output tokens, and how many full-length conversations fit in GPU memory."""
GIB = 1024 ** 3


def per_million(price_per_hour, tokens_per_second, busy):
    """busy: share of the paid hours in which the GPU really produces tokens at that rate."""
    return price_per_hour / (tokens_per_second * 3600 * busy) * 1_000_000


def busy_to_match(price_per_hour, tokens_per_second, api_price_per_million):
    """The share of the day a self-hosted GPU must be busy to cost the same as an API."""
    return price_per_hour / (tokens_per_second * 3600 * api_price_per_million / 1_000_000)


def conversations(gpu_gib, parameters, layers, kv_heads, head_dim, context, share=0.9, overhead_gib=1.5, bytes_per_value=2):
    weights = parameters * bytes_per_value / GIB
    per_token = 2 * layers * kv_heads * head_dim * bytes_per_value  # one key and one value per layer
    left = gpu_gib * share - weights - overhead_gib
    return round(weights, 1), per_token, round(per_token * context / GIB, 2), round(left, 1), max(0, round(left / (per_token * context / GIB), 1))


if __name__ == "__main__":
    print("Cost per million output tokens at $3.673 an hour")
    print("tokens/s ", *[f"{busy:>7.0%}" for busy in (1, .5, .25, .1)])
    for speed in (500, 1000, 2000):
        print(f"{speed:>8} ", *[f"{per_million(3.673, speed, busy):>7.2f}" for busy in (1, .5, .25, .1)])
    print("\nBusy share needed to match an API at $2 per million, 1000 tokens/s:", f"{busy_to_match(3.673, 1000, 2):.0%}")
    print("\nQwen3-8B, 8192 tokens: weights GiB, bytes per token, GiB per conversation, GiB left, conversations")
    for gpu in (16, 24, 80):
        print(gpu, "GB:", *conversations(gpu, 8_190_735_360, 36, 8, 128, 8192))
