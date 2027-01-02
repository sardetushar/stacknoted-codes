"""Save a message in one process, end it abruptly, then look from a new one."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from memory_lab import EchoModel

CONFIG = {"configurable": {"thread_id": "sam-1"}}


def step(kind, path, action):
    def work(saver):
        agent = create_agent(EchoModel(), tools=[], checkpointer=saver)
        if action == "write":
            agent.invoke({"messages": [{"role": "user", "content": "Project code is ORION."}]}, CONFIG)
            os._exit(0)  # No clean shutdown, as in a crash or a killed container.
        print(json.dumps(len(agent.get_state(CONFIG).values.get("messages", []))))

    if kind == "memory":
        work(InMemorySaver())
    else:
        with SqliteSaver.from_conn_string(path) as saver:
            work(saver)


def messages_after_restart(kind):
    with TemporaryDirectory() as folder:
        path = str(Path(folder) / "threads.sqlite")
        for action in ("write", "read"):
            done = subprocess.run([sys.executable, __file__, kind, path, action],
                                  capture_output=True, text=True, check=True)
        return json.loads(done.stdout)


if __name__ == "__main__":
    if len(sys.argv) == 4:
        step(*sys.argv[1:])
    else:
        for kind in ("memory", "sqlite"):
            print(kind, "messages after restart:", messages_after_restart(kind))
