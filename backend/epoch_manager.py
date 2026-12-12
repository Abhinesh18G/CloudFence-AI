"""Contribution 3: External Execution Epoch Manager (software-based).

The epoch lives in the DATABASE, not in the agent's checkpoint. Restoring a checkpoint
rewinds the agent, but it cannot rewind this table. NOTE: this is a software prototype;
it provides NO hardware attestation.
"""
from database.database import utc_now


def get_epoch(conn, agent_id: str) -> int:
    """Return the current epoch, creating epoch 1 the first time we see the agent."""
    row = conn.execute("SELECT epoch FROM epochs WHERE agent_id=?", (agent_id,)).fetchone()
    if row:
        return row["epoch"]
    conn.execute("INSERT OR IGNORE INTO epochs(agent_id, epoch, updated_at) VALUES (?,1,?)",
                 (agent_id, utc_now()))
    conn.execute("INSERT INTO epoch_events(agent_id, epoch, reason, created_at) VALUES (?,1,'initial',?)",
                 (agent_id, utc_now()))
    return conn.execute("SELECT epoch FROM epochs WHERE agent_id=?", (agent_id,)).fetchone()["epoch"]


def register_restore(conn, agent_id: str, reason: str = "checkpoint_restore") -> int:
    """Called when the agent is restored. Increments the epoch atomically."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        current = get_epoch(conn, agent_id)
        new = current + 1
        conn.execute("UPDATE epochs SET epoch=?, updated_at=? WHERE agent_id=?",
                     (new, utc_now(), agent_id))
        conn.execute("INSERT INTO epoch_events(agent_id, epoch, reason, created_at) VALUES (?,?,?,?)",
                     (agent_id, new, reason, utc_now()))
        conn.execute("COMMIT")
        return new
    except Exception:
        conn.execute("ROLLBACK")
        raise


def try_overwrite_epoch(conn, agent_id: str, checkpoint_epoch: int) -> int:
    """Simulates an OLD checkpoint trying to push its (older) epoch back in.
    The write only succeeds if it is strictly larger: epochs are monotonic."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        current = get_epoch(conn, agent_id)
        if checkpoint_epoch > current:
            conn.execute("UPDATE epochs SET epoch=?, updated_at=? WHERE agent_id=?",
                         (checkpoint_epoch, utc_now(), agent_id))
            current = checkpoint_epoch
        conn.execute("COMMIT")
        return current
    except Exception:
        conn.execute("ROLLBACK")
        raise


def is_stale(conn, agent_id: str, claimed_epoch: int) -> bool:
    return claimed_epoch is not None and claimed_epoch < get_epoch(conn, agent_id)
