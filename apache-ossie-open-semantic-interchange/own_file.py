"""dbt writes target/osi_document.json by itself. Can a second dbt project use that file?"""
import json
import shutil
import tempfile
from pathlib import Path

from move import HERE, Project, run

SPINE = "models: [{name: time_spine, time_spine: {standard_granularity_column: date_day}, columns: [{name: date_day, granularity: day}]}]"


def second_project(folder, document, name):
    """The same SQL models with no metrics of their own. The metrics have to come from the Ossie file."""
    path = folder / name
    shutil.copytree(HERE / "dbt", path, ignore=shutil.ignore_patterns("target", "logs", ".user.yml", "revenue.yml"))
    (path / "models/time.yml").write_text(SPINE, encoding="utf-8")
    (path / "osi").mkdir()
    (path / "osi/shop.json").write_text(json.dumps(document), encoding="utf-8")
    return path


def attempt(*command, cwd, database):
    try:
        run(*command, cwd=cwd, database=database)
        return "worked"
    except RuntimeError as error:
        lines = [line.strip() for line in str(error).splitlines() if "ERROR:" in line or "does not match" in line]
        return lines[0] if lines else str(error)[-300:]


def check(folder):
    first = Project(folder / "first")
    document = json.loads((first.path / "target/osi_document.json").read_text(encoding="utf-8"))
    results = {"as dbt wrote it": attempt("dbt", "parse", cwd=second_project(folder, document, "a"), database=first.database)}
    for dataset in document["semantic_model"][0]["datasets"]:
        dataset["source"] = dataset["source"].replace('"', "")
    path = second_project(folder, document, "b")
    results["table name without quotation marks"] = attempt("dbt", "parse", cwd=path, database=first.database)
    results["then asking for revenue"] = attempt("mf", "query", "--metrics", "revenue", cwd=path, database=first.database)
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for step, result in check(Path(folder)).items():
            print(f"{step}: {result}")
