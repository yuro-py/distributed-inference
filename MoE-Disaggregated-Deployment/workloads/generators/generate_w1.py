import json
import random
from pathlib import Path

from aiperf.dataset.loader.dag_jsonl import DagJsonlLoader

rng = random.Random(20261218)
OUTPUT = Path("workloads/w1/full.dag.jsonl")

def make_turn(tokens, *, max_tokens=48, spawn=None):
    turn = {
        "in_text_tokens": tokens,
        "max_tokens": max_tokens,
        "delay": rng.choice([50, 100, 150, 250, 350]),
    }
    if spawn is not None:
        turn["spawns"] = spawn
    return turn

records = []

for graph in range(4):
    root = f"w1-root-{graph:02d}"
    sub_a = f"w1-subagent-a-{graph:02d}"
    sub_b = f"w1-subagent-b-{graph:02d}"
    nested = f"w1-nested-{graph:02d}"

    # Root: two parallel subagents; continue working before joining.
    records.append({
        "session_id": root,
        "turns": [
            make_turn(4600, spawn=[
                {"children": [sub_a, sub_b], "join_at": 3}
            ]),
            make_turn(4600),
            make_turn(4600),
            make_turn(4600),
        ],
    })

    # Subagent A: launches a nested subagent and joins at turn 2.
    records.append({
        "session_id": sub_a,
        "turns": [
            make_turn(5600, spawn=[
                {"children": [nested], "join_at": 2}
            ]),
            make_turn(5600),
            make_turn(5600),
        ],
    })

    # Subagent B: independent parallel branch.
    records.append({
        "session_id": sub_b,
        "turns": [
            make_turn(5600),
            make_turn(5600),
            make_turn(5600),
        ],
    })

    # Nested child: independent session spawned by subagent A.
    records.append({
        "session_id": nested,
        "turns": [
            make_turn(5600),
            make_turn(5600),
            make_turn(5600),
        ],
    })

OUTPUT.write_text(
    "".join(json.dumps(record) + "\n" for record in records)
)

# Validate using the installed AIPerf loader.
loader = DagJsonlLoader(OUTPUT)
conversations = loader.load()

assert len(conversations) == 16
assert len(loader.root_session_ids()) == 4

total_turns = sum(len(c.turns) for c in conversations)
print(f"PASS: {OUTPUT}")
print(f"Graphs: 4")
print(f"Sessions: {len(conversations)}")
print(f"Root sessions: {len(loader.root_session_ids())}")
print(f"Total turns: {total_turns}")
print("Authored input budgets:")
for record in records:
    budget = sum(t["in_text_tokens"] for t in record["turns"])
    print(f"  {record['session_id']}: {budget:,} tokens")

print("DAG structure: root -> parallel A/B -> nested child under A")
print("Join points: root turn 3; subagent A turn 2")
