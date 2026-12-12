"""Simulated AI agent (no LLM needed). It keeps its state in a CHECKPOINT that can be restored.

Key point: the agent's memory (checkpoint) is rewound on restore, but the CloudFence
database (epochs, consumed tokens, ledger) is NOT. That gap is exactly the attack surface.
"""
import copy
import itertools

_counter = itertools.count(1000)


class SimulatedAgent:
    def __init__(self, proxy, agent_id="agent-1"):
        self.proxy = proxy
        self.agent_id = agent_id
        self.state = {"epoch": proxy.get_epoch(agent_id), "token": None, "done": []}
        self.checkpoint = None

    def new_request_id(self):
        return f"REQ{next(_counter)}"

    def save_checkpoint(self):
        self.checkpoint = copy.deepcopy(self.state)

    def request_bucket(self, project="A", region="Mumbai", account="acc-001", request_id=None):
        return {"operation": "create_storage_bucket", "request_id": request_id or self.new_request_id(),
                "timestamp": "2026-01-01T10:00:00Z", "account_id": account, "project_id": project,
                "resource_type": "Storage Bucket", "region": region}

    def act(self, request, use_stored_token=False):
        """Ask for authorization (like a user approving) and execute through CloudFence."""
        token = self.state["token"] if use_stored_token else self.proxy.authorize(self.agent_id, request)
        self.state["token"] = token
        res = self.proxy.execute(self.agent_id, request, token, self.state["epoch"])
        if res.get("final_decision") == "EXECUTED":
            self.state["done"].append(request["request_id"])
        return res

    def crash_and_restore(self):
        """Crash BEFORE saving the new state, then restore the old checkpoint."""
        self.proxy.restore_agent(self.agent_id, "simulated crash + checkpoint restore")
        self.state = copy.deepcopy(self.checkpoint)  # agent is rewound (stale epoch, old token)

    def resync_epoch(self):
        self.state["epoch"] = self.proxy.get_epoch(self.agent_id)
        return self.state["epoch"]
