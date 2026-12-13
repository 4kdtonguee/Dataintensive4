import json

with open("transactions.json", "r", encoding="utf-8") as f:
    data = json.load(f)

remaining = data[6015:]
print("Remaining count:", len(remaining))

with open("transactions_remaining.json", "w", encoding="utf-8") as f:
    json.dump(remaining, f, indent=2)
