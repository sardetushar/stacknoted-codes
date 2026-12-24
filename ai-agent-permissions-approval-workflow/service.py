"""The change service. It checks the approval itself, so every caller meets the same rule."""
from approvals import level


class ChangeService:
    def __init__(self, approvals):
        self.replicas, self.approvals, self.writes = {"staging": 2, "production": 6}, approvals, 0

    def get(self, environment):
        return self.replicas[environment]

    def set(self, environment, replicas, approval=None):
        args = {"environment": environment, "replicas": replicas}
        need = level("set_replicas", args)
        if need == "deny":
            return "REFUSED: not allowed"
        if need == "ask":
            result = self.approvals.use(approval, "set_replicas", args, self.get(environment))
            if result != "ok":
                return f"REFUSED: {result}"
        self.replicas[environment], self.writes = replicas, self.writes + 1
        return f"{environment} set to {replicas}"
