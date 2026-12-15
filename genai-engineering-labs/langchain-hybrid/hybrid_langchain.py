from langchain_classic.retrievers.ensemble import EnsembleRetriever
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from rapidbm25 import Tokenizer
from rapidbm25.integrations.langchain import BM25Retriever


# Passage ID, equipment family, manual text and a teaching vector.
manuals = [
    ("belt", "HX20", "E47 indicates belt tension out of range.", [0.0, 1.0]),
    ("thermal", "HX20", "Overheat protection stops the drive.", [1.0, 0.0]),
    ("cooling", "HX20", "Keep the cooling fans clean.", [0.7, 0.7]),
    ("legacy", "HX10", "E47 indicates a coolant sensor fault.", [1.0, 0.0]),
]


class FixtureEmbeddings(Embeddings):
    """Fixed coordinates make the cosine rankings reproducible offline."""

    def embed_documents(self, texts):
        by_text = {text: vector for _, _, text, vector in manuals}
        return [by_text[text] for text in texts]

    def embed_query(self, text):
        return {"e47": [1.0, 0.0], "halts when warm": [0.9, 0.1]}[text.lower()]


documents = [
    Document(id=key, page_content=text, metadata={"passage_id": key})
    for key, family, text, _ in manuals if family == "HX20"
]
lexical = BM25Retriever.from_documents(documents, k=3, tokenizer=Tokenizer(lowercase=True))
store = InMemoryVectorStore(FixtureEmbeddings())
store.add_documents(documents)
dense = store.as_retriever(search_kwargs={"k": 3})
hybrid = EnsembleRetriever(
    retrievers=[lexical, dense], weights=[0.5, 0.5], c=10, id_key="passage_id"
)


def passage_ids(retriever, query):
    return [doc.metadata["passage_id"] for doc in retriever.invoke(query)]


if __name__ == "__main__":
    for query in ("E47", "halts when warm"):
        print(query)
        for label, retriever in (("BM25", lexical), ("dense", dense), ("RRF", hybrid)):
            print(f"  {label} {passage_ids(retriever, query)}")
