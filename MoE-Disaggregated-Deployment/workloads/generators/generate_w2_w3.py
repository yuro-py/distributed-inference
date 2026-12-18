import json
from pathlib import Path
from transformers import AutoTokenizer
from aiperf.dataset.loader.dag_jsonl import DagJsonlLoader

MODEL = "ibm-granite/granite-4.0-h-tiny"
OUT = Path("workloads")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL, local_files_only=True
)

def common_prefix_length(sequences):
    n = min(map(len, sequences))
    for i in range(n):
        if any(s[i] != sequences[0][i] for s in sequences[1:]):
            return i
    return n

# W2: 3,200-token shared prefix + bounded unique suffixes.
prefix_source = (
    "The distributed inference system processes requests through "
    "multiple serving workers. Prefix caching reuses previously "
    "computed key value states when requests share identical context. "
) * 500

prefix_ids = tokenizer.encode(
    prefix_source, add_special_tokens=False
)[:3200]

prefix_text = tokenizer.decode(
    prefix_ids, skip_special_tokens=True
)

w2_records = []
w2_sequences = []

for i in range(64):
    suffix_unit = (
        f" Request identifier {i}. Analyze branch {i % 8}, "
        f"task {i % 13}, and its unique execution context."
    )
    suffix = suffix_unit * 30
    prompt = prefix_text + suffix
    ids = tokenizer.encode(prompt, add_special_tokens=False)

    w2_sequences.append(ids)
    w2_records.append({
        "session_id": f"w2-request-{i:03d}",
        "turns": [{
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 48,
        }],
    })

shared = common_prefix_length(w2_sequences)
shortest = min(map(len, w2_sequences))
ratio = shared / shortest

# Fail closed: never write an invalid W2 dataset.
assert ratio >= 0.75, (
    f"W2 invalid: shared prefix {ratio:.2%}, required >=75%. "
    f"Shared={shared}, shortest prompt={shortest}"
)

w2_path = OUT / "w2" / "shared_prefix.dag.jsonl"
w2_path.write_text(
    "".join(json.dumps(x) + "\n" for x in w2_records)
)

# W3: 128 independent requests, same dataset at all concurrency levels.
w3_records = [
    {
        "session_id": f"w3-request-{i:03d}",
        "turns": [{
            "in_text_tokens": 2048,
            "max_tokens": 64,
        }],
    }
    for i in range(128)
]

w3_path = OUT / "w3" / "concurrency_burst.dag.jsonl"
w3_path.write_text(
    "".join(json.dumps(x) + "\n" for x in w3_records)
)

for path, expected in ((w2_path, 64), (w3_path, 128)):
    loader = DagJsonlLoader(path)
    sessions = loader.load()
    assert len(sessions) == expected
    assert len(loader.root_session_ids()) == expected
    print(f"PASS: {path} ({len(sessions)} sessions)")

print(f"W2 common prefix: {shared:,} tokens")
print(f"W2 shortest prompt: {shortest:,} tokens")
print(f"W2 shared-prefix ratio: {ratio:.2%}")
print("W3: 128 requests, 2,048 input budget, 64 output tokens")
print("W3 concurrency levels: 1, 2, 4, 8, 16, 32")
