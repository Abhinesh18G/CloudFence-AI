"""Terminal demo of every scenario (works without starting any server)."""
import json
import os
import tempfile

from backend.agent_simulator import SimulatedAgent
from backend.proxy import CloudFenceProxy


def show(title, res):
    keys = ["decision", "final_decision", "tx_status", "reason", "digest", "epoch"]
    brief = {k: (v[:16] + "..." if k == "digest" and v else v) for k, v in res.items() if k in keys and v}
    print(f"  -> {title}: {json.dumps(brief)}")


def run(db_path=None):
    db_path = db_path or os.path.join(tempfile.mkdtemp(), "demo.db")
    px = CloudFenceProxy(db_path)
    agent = SimulatedAgent(px, "agent-1")
    agent.save_checkpoint()
    print("\n=== CloudFence AI demo (temporary database) ===")

    print("\n[1] Normal transaction: bucket for Project A in Mumbai (REQ101)")
    r1 = agent.act(agent.request_bucket("A", "Mumbai", request_id="REQ101"))
    old_token = agent.state["token"]   # this token is now CONSUMED
    show("result", r1)
    print("    Semantic digest:", r1["digest"])
    print("    Receipt id     :", r1["receipt"]["payload"]["receipt_id"])

    print("\n[2] Same operation, different request id (REQ205)")
    show("result", agent.act(agent.request_bucket("A", "Mumbai", request_id="REQ205")))

    print("\n[3] Agent crashes before saving state; the old checkpoint is restored")
    print("    agent believes epoch =", agent.state["epoch"])
    agent.crash_and_restore()
    print("    after restore, agent state epoch =", agent.state["epoch"],
          "| real epoch in database =", px.get_epoch("agent-1"))

    print("\n[4] Restored agent replays with its OLD epoch (1) and OLD token")
    show("stale replay", px.execute("agent-1", agent.request_bucket("A", "Mumbai", request_id="REQ300"),
                                   old_token, agent.state["epoch"]))

    print("\n[5] Agent hides the stale epoch but replays the OLD (consumed) token")
    show("authorization resurrection", px.execute(
        "agent-1", agent.request_bucket("A", "Mumbai", request_id="REQ301"), old_token,
        px.get_epoch("agent-1")))

    print("\n[6] Agent re-syncs its epoch and asks again with a NEW token and a new request id")
    agent.resync_epoch()
    show("after resync", agent.act(agent.request_bucket("A", "Mumbai", request_id="REQ302")))

    print("\n[7] Different project (B instead of A) is a different operation -> accepted")
    show("result", agent.act(agent.request_bucket("B", "Mumbai")))

    print("\n[8] Response lost: cloud executes but the reply never arrives")
    px.cloud.fail_mode = "lose_response"
    r8 = agent.act(agent.request_bucket("D", "Ireland"))
    show("first attempt", r8)
    px.cloud.fail_mode = None
    show("retry (new request id)", agent.act(agent.request_bucket("D", "Ireland")))
    print("    reconciliation:", json.dumps({k: v for k, v in px.reconcile(r8["tx_id"]).items()
                                            if k != "receipt"}))

    print("\n[9] Invalid request (missing region)")
    bad = agent.request_bucket("E", "Mumbai"); del bad["region"]
    show("result", px.execute("agent-1", bad, None))

    print("\nFinal statistics:", px.stats())
    print("Database file:", db_path)


if __name__ == "__main__":
    run()
