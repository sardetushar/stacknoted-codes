# Hybrid manual search with LangChain

Compare the lexical, vector and fused rankings for an exact fault code and a paraphrased symptom. Both retrievers index the same three permitted HX20 passages. The HX10 passage shares the code but belongs to a different machine.

With Python 3.12 in a virtual environment, run from this directory:

```sh
python -m pip install -r requirements.txt
python hybrid_langchain.py
python -m unittest -v
```

The rapidbm25 integration implements the LangChain retriever interface. LangChain's in-memory vector store computes cosine similarity over fixed teaching vectors and its ensemble retriever fuses the ranks by passage ID. The fixture accepts two query texts, case-insensitively. It runs offline after installation and uses no model or API key.
