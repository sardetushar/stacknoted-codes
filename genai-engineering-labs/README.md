# Five GenAI engineering labs

From this directory, use Python 3.11 or later. The examples use the standard library and fictional data. They run offline.

```sh
python -m unittest -v
```

| Concept | Run | Expected observation |
| --- | --- | --- |
| Durable agent context | `python release_checkpoint.py` | A stale approval blocks the release. An authorised retry recovers the receipt. |
| KV cache and prefix reuse | `python prefix_cache.py` | An early prefix edit reduces the number of reusable blocks. |
| Model routing | `python model_routing.py` | An escalation consumes two calls. A validator can accept a wrong answer. |
| Hybrid RAG | `python hybrid_retrieval.py` | Toy BM25 and RRF combine keyword and fixed dense ranks. |
| Reranking | `python reranking_window.py` | A relevant passage can move up when it reaches the shortlist. |
| Structured output consumption | `python procurement_contract.py` | A valid JSON quote can fail an evidence or approval check. |
| Constrained decoding | `python constrained_enum.py` | The legal characters restrict the response while allowing a wrong decision. |

The five main scripts match the snippets in the StackNoted guides. Tests compare their displayed output and exercise their boundaries separately.

## Scope of the fixtures

For an implementation of the hybrid example using LangChain retrievers, vector search and rank fusion, see [Hybrid manual search with LangChain](langchain-hybrid/README.md). Its Python dependencies and tests are isolated from the standard-library examples.

- The release action and its receipt share one temporary SQLite file. The example simulates revision binding and retry recovery. It has no external deployment or approval system.
- The cache counts synthetic tokens and full blocks. It measures no hardware latency. The eviction test clears the toy cache explicitly.
- Model responses, cost units and timings in the routing lab are scripted.
- The hybrid lab uses hand-selected dense ranks and reranking scores. No embedding model or neural reranker runs.
- The decoder works with characters and scripted scores. The quote checker validates synthetic proposals and places no orders.
