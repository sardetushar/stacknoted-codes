"""Optional, explicitly requested invocation of an installed/authenticated coding tool.
Uses synthetic prompt only. CLI calls may consume a subscription allowance. Review the returned code offline before evaluating it.
"""
import argparse,json,shutil,subprocess,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool",choices=["codex","claude"])
    parser.add_argument("--out",type=Path,required=True,help="new private result directory")
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    tool=shutil.which(args.tool)
    if not tool:raise SystemExit("Tool unavailable")
    prompt=(ROOT/"prompt.txt").read_text(encoding="utf-8")
    if args.tool=="codex":cmd=[tool,"exec","--ignore-user-config","--no-read-memories","--no-subagents","--web-search","disabled","--sandbox","read-only","--skip-git-repo-check","--ephemeral","--json","-o",str(out/"answer.txt"),"-"]
    else:cmd=[tool,"-p","--output-format","json","--tools","","--no-session-persistence","--setting-sources","","--strict-mcp-config"]
    start=time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="stacknoted-repair-") as work:
        result=subprocess.run(cmd,input=prompt,encoding="utf-8",errors="replace",cwd=work,capture_output=True,timeout=240)
    meta={"tool":args.tool,"exit_code":result.returncode,"wall_seconds":round(time.perf_counter()-start,3)}
    (out/"stdout.txt").write_text(result.stdout,encoding="utf-8")
    (out/"stderr.txt").write_text(result.stderr,encoding="utf-8")
    (out/"run.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    print(meta)
if __name__=="__main__":main()
