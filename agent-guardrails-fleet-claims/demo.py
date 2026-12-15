"""Run the guarded workflow using a deterministic stand-in for a model."""
from pathlib import Path
from tempfile import TemporaryDirectory

from guardrails import Denied, Principal, initialize, invoke, prepare_prompt, present


def main():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "claims.sqlite"
        initialize(path)
        principal = Principal(
            "fleet-a", "handler-a", frozenset({"claims:read", "reviews:create"})
        )
        prompt = prepare_prompt(
            "Queue CLM-017 for review. Contact: fleet@example.invalid",
            intent="queue_review", injection_signal="clear", safety_signal="clear",
        )
        print(prompt)
        # A fixed proposal stands in for generation from the prepared prompt.
        proposal = {
            "tool": "queue_review",
            "args": {
                "claim": "CLM-017", "approval_ref": "approval-17",
                "request_key": "request-17",
            },
        }
        first = invoke(path, principal, proposal, allowed={"queue_review"}, now=100)
        retry = invoke(path, principal, proposal, allowed={"queue_review"}, now=201)
        print(f"Review IDs from first call and retry: {first.review_id}, {retry.review_id}")
        draft = {**retry.facts(), "state": "payment_sent"}
        text, accepted = present(retry, draft, safety_signal="clear")
        print(f"Accepted model draft: {accepted}")
        print(text)
        try:
            invoke(path, principal, {"tool": "delete_claim", "args": {}},
                   allowed={"queue_review"}, now=100)
        except Denied as error:
            print(f"Rejected proposal: {error}")


if __name__ == "__main__":
    main()
