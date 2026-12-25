"""Let a real model fix the load. It gets three tries per run and reads the error after each one. Then the same checks decide."""
import json
import re
import sys
import tempfile
from pathlib import Path

import duckdb
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

from compare_levels import stopped_by
from fixes import CHECKS, SQL
from gates import Fix, try_on_a_copy
from night import make


class Proposal(BaseModel):
    sql: str = Field(description="The whole new SQL of the sales model, starting with {{ config")
    rebuild: bool = Field(description="True to rebuild the whole table from tonight's file")
    says: str = Field(description="One sentence for the person who reviews the fix")


def prompt(error, warehouse):
    with duckdb.connect(str(warehouse), read_only=True) as con:
        columns = "\n".join(f"  {name} {kind}" for name, kind, *_ in con.execute("DESCRIBE sales_file").fetchall())
        rows = "\n".join("  " + ", ".join(map(str, row)) for row in con.execute("FROM sales_file ORDER BY order_id LIMIT 3").fetchall())
    return f"""You look after a dbt project that loads a shop's orders every night. Tonight's build failed. Change the SQL of the sales model so that it works again.
The sales table must keep its columns, because reports read them.

The SQL of the sales model:
{SQL}
Its tests:
{CHECKS}
The columns of sales_file tonight:
{columns}
Its first rows:
{rows}

The error:
{error}"""


def short(error):
    """The lines of dbt's output that say what went wrong."""
    lines = [re.sub(r"\x1b\[\d+m", "", line).strip() for line in error.splitlines()]
    return "\n".join(dict.fromkeys(line for line in lines if re.search(r"Error|error|not found|does not", line) and "partial" not in line))[-600:]


def one_run(model, warehouse, folder, error):
    messages, tries = [("human", prompt(error, warehouse))], []
    for number in range(1, 4):
        proposal = model.with_structured_output(Proposal, method="json_schema", include_raw=True).invoke(messages)["parsed"]
        if proposal is None:
            tries.append(dict(proposal=None, result=None))
            continue
        fix = Fix(proposal.says, {"models/sales.sql": proposal.sql}, ("--full-refresh",) if proposal.rebuild else ())
        result = try_on_a_copy(fix, warehouse, folder / f"try{number}")
        tries.append(dict(proposal=proposal.model_dump(), result=result))
        if not result["error"]:
            break
        messages += [("ai", proposal.model_dump_json()), ("human", f"That didn't work:\n{short(result['error'])}")]
    return tries


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "proposals.jsonl")
    done = len(out.read_text(encoding="utf-8").splitlines()) if out.exists() else 0
    broken = short(json.loads(Path("results.json").read_text(encoding="utf-8"))["broken"])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top, open(out, "a", encoding="utf-8") as file:
        warehouse = make(Path(top) / "shop.duckdb")
        for run in range(done + 1, 9):
            folder = Path(top) / f"run{run}"
            folder.mkdir()
            tries = one_run(ChatOllama(model="shop-test", temperature=0.7, seed=run, reasoning=False, num_ctx=8192, num_predict=700), warehouse, folder, broken)
            last = tries[-1]["result"]
            row = dict(run=run, tries=tries, stopped_by=last and stopped_by(last), right=bool(last and last["right"]))
            file.write(json.dumps(row) + "\n")
            file.flush()
            print(run, "tries:", len(tries), "| stopped by:", row["stopped_by"], "| right:", row["right"], "|", (tries[-1]["proposal"] or {}).get("says"), flush=True)
