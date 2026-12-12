# Methodology and Algorithm

## Algorithm (verification path)
```
INPUT: request, agent_id, token, claimed_epoch
1. canon  <- canonicalize(request)            # reject invalid / ambiguous (no side effects)
2. digest <- SHA256(canon.canonical_json)
3. BEGIN IMMEDIATE                           # single writer in the database
4.   epoch <- current epoch of agent_id
5.   if claimed_epoch < epoch: REJECT_STALE_EPOCH
6.   token check: exists, HMAC valid, status ISSUED, agent/digest/epoch match,
7.                UPDATE status=CONSUMED WHERE status=ISSUED   (compare-and-set)
8.   row <- ledger[agent_id, digest]
9.   if row exists:  FAILED -> retry allowed (row -> NEW)
10.                  else give the token back, BLOCK (DUPLICATE or UNKNOWN_OUTCOME)
11.  INSERT ledger row NEW (UNIQUE(agent_id,digest))
12. COMMIT
13. NEW -> PENDING (committed) ; call cloud with tx_ref
14. success -> CONFIRMED + signed receipt | error -> FAILED | timeout -> UNKNOWN
```
## Canonicalization steps
validate operation -> reject unknown fields (ambiguous) -> require every effect field -> normalize (lower-case ids, region aliases such as "Mumbai" -> `ap-south-1`, resource aliases, decimal amounts to 2 places, upper-case currency) -> `json.dumps(sort_keys=True, separators=(",",":"))`.

## Transaction states
`NEW -> PENDING -> CONFIRMED | FAILED | UNKNOWN`, `UNKNOWN -> CONFIRMED | FAILED`, `FAILED -> NEW` (retry with a fresh authorization). Anything else raises `InvalidTransition`.

## Why UNKNOWN exists
If the cloud executed the operation but the reply was lost (timeout), the agent cannot know. Retrying could duplicate it; giving up could lose it. CloudFence stores UNKNOWN, blocks re-sends, and asks the cloud "do you have a resource with tx_ref X?" (reconciliation). Found -> CONFIRMED; not found -> FAILED; lookup down -> stays UNKNOWN. This requires the external service to support lookup by reference; the mock cloud does.

## Design decisions worth explaining in a viva
* A blocked duplicate gives the token back (it did not cause an effect).
* Authorization is checked before the duplicate check so replayed consumed tokens are always reported.
* Tokens expire when the epoch changes (a restore invalidates unused tokens).
* Two operations that are *intentionally identical* (create the same bucket twice) are treated as duplicates: a known limitation (see report).
