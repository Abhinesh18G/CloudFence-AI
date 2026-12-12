"""Regenerates the three PNG diagrams. Run: python diagrams/generate_diagrams.py (needs matplotlib)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = os.path.dirname(os.path.abspath(__file__))


def box(ax, x, y, w, h, text, color="#dbeafe", fs=10):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02",
                                fc=color, ec="#1e3a8a", lw=1.4))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs)


def arrow(ax, x1, y1, x2, y2, label=None, color="#111827", ls="-"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="->", color=color, lw=1.4, ls=ls))
    if label:
        ax.text((x1 + x2) / 2 + 0.1, (y1 + y2) / 2 + (0.3 if y1 == y2 else 0), label, fontsize=8, va="center", color=color)


def architecture():
    fig, ax = plt.subplots(figsize=(9, 13)); ax.set_xlim(0, 10); ax.set_ylim(-3.5, 22); ax.axis("off")
    ax.set_title("CloudFence AI - System Architecture", fontsize=15, weight="bold")
    steps = [("USER", "#fef3c7"), ("AI AGENT SIMULATOR\n(checkpoint / restore)", "#fef3c7"),
             ("CLOUD API (FastAPI)", "#dbeafe"), ("CLOUDFENCE PROXY", "#dbeafe"),
             ("SCHEMA CANONICALIZER\n(drop request_id, normalise)", "#bbf7d0"),
             ("SHA-256 DIGEST GENERATOR", "#bbf7d0"), ("EXECUTION EPOCH MANAGER\n(external, persistent)", "#bbf7d0"),
             ("AUTHORIZATION VERIFIER\n(HMAC, single-use nonce)", "#bbf7d0"),
             ("TRANSACTION LEDGER (SQLite)\nUNIQUE(agent, digest)", "#bbf7d0")]
    y = 21
    for i, (t, c) in enumerate(steps):
        box(ax, 5, y, 5.2, 1.3, t, c)
        if i < len(steps) - 1:
            arrow(ax, 5, y - 0.65, 5, y - 1.35)
        y -= 2.0
    yb = y + 2.0 - 1.2
    box(ax, 2.5, yb - 1.2, 3.8, 1.2, "NEW TRANSACTION", "#e0f2fe")
    box(ax, 7.6, yb - 1.2, 3.8, 1.2, "DUPLICATE / REPLAY / INVALID\n-> BLOCK + log attempt", "#fecaca")
    arrow(ax, 4.5, yb + 0.1, 2.9, yb - 0.6); arrow(ax, 5.5, yb + 0.1, 7.2, yb - 0.6)
    box(ax, 2.5, yb - 3.0, 3.8, 1.2, "MOCK CLOUD API\n(tx_ref lookup)", "#e0f2fe")
    box(ax, 2.5, yb - 4.7, 3.8, 1.2, "EXECUTION RECEIPT\n(HMAC-signed)", "#e0f2fe")
    arrow(ax, 2.5, yb - 1.8, 2.5, yb - 2.4); arrow(ax, 2.5, yb - 3.6, 2.5, yb - 4.1)
    box(ax, 5.6, yb - 6.5, 6.5, 1.2, "MONITORING DASHBOARD (Streamlit)", "#fde68a")
    arrow(ax, 2.5, yb - 5.3, 4.0, yb - 5.9); arrow(ax, 7.6, yb - 1.8, 7.0, yb - 5.9)
    fig.savefig(os.path.join(OUT, "architecture.png"), dpi=130, bbox_inches="tight"); plt.close(fig)


def sequence():
    names = ["AI Agent", "CloudFence\nProxy", "Epoch +\nAuth store", "Ledger\n(SQLite)", "Mock\nCloud"]
    xs = [1, 3.6, 6.2, 8.8, 11.4]
    fig, ax = plt.subplots(figsize=(15, 15)); ax.set_xlim(0, 12.6); ax.set_ylim(-4, 30); ax.axis("off")
    ax.set_title("CloudFence AI - Sequence: normal execution and rollback scenario", fontsize=14, weight="bold")
    for x, n in zip(xs, names):
        box(ax, x, 29, 1.9, 1.1, n, "#dbeafe", 9)
        ax.plot([x, x], [28.4, -3.5], color="#6b7280", lw=1, ls="--")
    y = 27.6
    def msg(a, b, text, color="#111827", ls="-"):
        nonlocal y
        arrow(ax, xs[a], y, xs[b], y, None, color, ls)
        ax.text((xs[a] + xs[b]) / 2, y + 0.25, text, ha="center", fontsize=8, color=color)
        y -= 0.95
    def note(text, color="#fef3c7"):
        nonlocal y
        ax.text(6.3, y, text, ha="center", va="center", fontsize=9, weight="bold",
                bbox=dict(boxstyle="round", fc=color, ec="#92400e"))
        y -= 1.1
    note("A. NORMAL EXECUTION", "#bbf7d0")
    msg(0, 1, "1 authorize(request REQ101)"); msg(1, 2, "issue token(agent, digest, epoch=1)")
    msg(2, 1, "token (HMAC, nonce)", ls="--"); msg(1, 0, "token", ls="--")
    msg(0, 1, "2 execute(request, token, epoch=1)")
    msg(1, 1, "canonicalize + SHA-256")
    msg(1, 3, "3 BEGIN IMMEDIATE: epoch ok, consume nonce, digest new, insert NEW")
    msg(3, 1, "reserved (tx_ref)", ls="--"); msg(1, 3, "NEW -> PENDING")
    msg(1, 4, "4 create(params, tx_ref)"); msg(4, 1, "resource_id", ls="--")
    msg(1, 3, "PENDING -> CONFIRMED + receipt"); msg(1, 0, "EXECUTED + signed receipt", ls="--")
    note("B. CRASH BEFORE AGENT SAVES STATE -> CHECKPOINT RESTORE", "#fecaca")
    msg(0, 2, "5 restore: epoch 1 -> 2 (kept OUTSIDE the agent)", "#b91c1c")
    msg(0, 1, "6 replay REQ205 with OLD token + epoch 1", "#b91c1c")
    msg(1, 2, "stale epoch? consumed token?"); msg(1, 0, "REJECTED_STALE_EPOCH / AUTH_CONSUMED", "#b91c1c", "--")
    msg(0, 1, "7 re-sync epoch=2, new token, request REQ205")
    msg(1, 3, "same digest already CONFIRMED?"); msg(3, 1, "yes (epoch 1)", ls="--")
    msg(1, 0, "BLOCKED_DUPLICATE (cloud never called)", "#b91c1c", "--")
    note("C. RESPONSE LOST -> UNKNOWN -> RECONCILIATION", "#fde68a")
    msg(1, 4, "8 create(params, tx_ref)"); msg(4, 1, "timeout (resource WAS created)", "#b91c1c", "--")
    msg(1, 3, "PENDING -> UNKNOWN"); msg(0, 1, "retry (new request id)")
    msg(1, 0, "BLOCKED_UNKNOWN_OUTCOME (no re-send)", "#b91c1c", "--")
    msg(1, 4, "9 lookup(tx_ref)"); msg(4, 1, "found resource_id", ls="--")
    msg(1, 3, "UNKNOWN -> CONFIRMED + receipt")
    fig.savefig(os.path.join(OUT, "sequence.png"), dpi=120, bbox_inches="tight"); plt.close(fig)


def workflow():
    fig, ax = plt.subplots(figsize=(11, 12)); ax.set_xlim(0, 12); ax.set_ylim(0, 24); ax.axis("off")
    ax.set_title("CloudFence AI - Verification Workflow (decision order)", fontsize=14, weight="bold")
    def dec(y, q, no_text, no_color="#fecaca"):
        box(ax, 4.5, y, 6.2, 1.5, q, "#fef9c3")
        box(ax, 10, y, 3.4, 1.3, no_text, no_color, 9)
        arrow(ax, 7.6, y, 8.3, y, "NO / FAIL" if no_color == "#fecaca" else "YES")
        ax.text(4.8, y - 1.2, "YES", fontsize=8)
    box(ax, 4.5, 23, 6.2, 1.1, "Request arrives (any request_id)", "#dbeafe")
    arrow(ax, 4.5, 22.45, 4.5, 21.5)
    dec(20.8, "1. Valid against registered schema?\n(no missing / unknown fields)", "REJECTED_INVALID")
    arrow(ax, 4.5, 20.05, 4.5, 19.1)
    box(ax, 4.5, 18.4, 6.2, 1.2, "2. Canonical JSON -> SHA-256 digest", "#bbf7d0")
    arrow(ax, 4.5, 17.8, 4.5, 16.9)
    dec(16.2, "3. Claimed epoch >= current epoch?", "REJECTED_STALE_EPOCH")
    arrow(ax, 4.5, 15.45, 4.5, 14.5)
    dec(13.8, "4. Token valid, unused, bound to\nthis agent + digest + epoch?", "REJECTED_AUTH")
    arrow(ax, 4.5, 13.05, 4.5, 12.1)
    dec(11.4, "5. Digest NOT already in ledger?\n(else CONFIRMED / UNKNOWN / PENDING)", "BLOCKED_DUPLICATE or\nBLOCKED_UNKNOWN_OUTCOME")
    ax.text(8.9, 11.4, "", fontsize=8)
    arrow(ax, 4.5, 10.65, 4.5, 9.7)
    box(ax, 4.5, 9.0, 6.2, 1.2, "6. Insert NEW, consume token\n(one atomic DB transaction)", "#bbf7d0")
    arrow(ax, 4.5, 8.4, 4.5, 7.5)
    box(ax, 4.5, 6.8, 6.2, 1.2, "7. PENDING -> call mock cloud", "#e0f2fe")
    arrow(ax, 4.5, 6.2, 1.5, 4.95); arrow(ax, 4.5, 6.2, 4.5, 4.95); arrow(ax, 4.5, 6.2, 7.5, 4.95)
    box(ax, 1.5, 4.3, 2.6, 1.2, "success\nCONFIRMED + receipt", "#bbf7d0", 9)
    box(ax, 4.5, 4.3, 2.6, 1.2, "definite error\nFAILED (retry ok)", "#fecaca", 9)
    box(ax, 7.5, 4.3, 2.6, 1.2, "timeout / lost\nUNKNOWN", "#fde68a", 9)
    arrow(ax, 7.5, 3.65, 7.5, 2.6)
    box(ax, 7.5, 1.9, 4.2, 1.2, "Reconcile via tx_ref lookup\n(never blind re-send)", "#fde68a", 9)
    fig.savefig(os.path.join(OUT, "workflow.png"), dpi=130, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    architecture(); sequence(); workflow(); print("diagrams written to", OUT)
