"""Check tonight's file against the contract. The agent only ever reads the last file that passed."""
import shutil
import sys
from pathlib import Path

import yaml
from datacontract.data_contract import DataContract

CONTRACT = Path(__file__).with_name("contract.yaml")


def problems(file, contract=CONTRACT):
    """The checks this file fails, or an empty list."""
    terms = yaml.safe_load(Path(contract).read_text(encoding="utf-8"))
    terms["servers"][0]["path"] = str(file)
    run = DataContract(data_contract_str=yaml.safe_dump(terms, sort_keys=False)).test()
    failed = [f"{check.name}: {check.reason}" for check in run.checks if check.result != "passed"]
    if not failed and run.result != "passed":
        failed = [f"The test did not finish: {run.result}"]
    return failed


def deliver(file, last_good="last-good.csv"):
    """Take the file if it passes. If it doesn't, keep the old one and return what to tell people."""
    failed = problems(file)
    if failed:
        return "Tonight's file wasn't used. Answers come from the last one that passed.\n  " + "\n  ".join(failed)
    shutil.copyfile(file, last_good)
    return None


if __name__ == "__main__":
    message = deliver(sys.argv[1])
    print(message or "The file passed.")
    sys.exit(bool(message))
