import json
import tiktoken
from graph_lab import compare, fixture, EXPECTED

if __name__ == "__main__":
    results = []
    for extras in (0, 24, 96, 240):
        files = fixture(extras)
        rows = compare(files, tiktoken.get_encoding("o200k_base"))
        results.append({"files":len(files),"variants":[{"method":n,"tokens":t,"relevant":h,"candidates":c} for n,t,h,c in rows]})
        assert rows[2][2] == len(EXPECTED)
    print(json.dumps(results, indent=2))
