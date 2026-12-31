"""Post-hoc exploratory boundary cases, excluded from the original score."""
import json
import evaluate
if __name__=="__main__":
    answers=json.loads((evaluate.ROOT/"reviewed-answers.json").read_text(encoding="utf-8"))
    evaluate.CASES["retry"]=[(["9"*5000,0],60),(["0"*5000+"1",0],1)]
    result={n:next(row for row in evaluate.score(a)["details"] if row["id"]=="retry") for n,a in answers.items() if n!="buggy_baseline"}
    print(json.dumps(result,indent=2))
