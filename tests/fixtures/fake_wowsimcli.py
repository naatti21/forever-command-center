"""Stand-in for wowsimcli in tests: deterministic DPS from talents, one threshold and the seed."""
import json
import random
import sys

args = sys.argv[1:]
if args == ["version"]:
    print("v0.0.0-test")
    raise SystemExit(0)
request = json.load(open(args[args.index("--infile") + 1], encoding="utf-8"))
player = request["raid"]["parties"][0]["players"][0]
if player["talentsString"].startswith("9"):
    print("bad talents", file=sys.stderr)
    raise SystemExit(3)
variables = {v["name"]: v["value"].get("const", {}).get("val") for v in player.get("rotation", {}).get("valueVariables", [])}
energy = float(str(variables.get("Shifting Power energy ceiling", "53")).rstrip("s%"))
base = 800 + 3 * player["talentsString"].count("5") - 0.1 * (energy - 60) ** 2
bonus = (player.get("bonusStats") or {}).get("stats") or [0] * 40
base += 0.5 * bonus[1] + 0.25 * bonus[0] + 0.2 * bonus[14] + 0.8 * bonus[18] + 0.6 * bonus[17] + 0.4 * bonus[5]
options = request["simOptions"]
rng = random.Random(int(options["randomSeed"]))
values = [base + rng.gauss(0, 30) for _ in range(options["iterations"])]
unit = {"dps": {"avg": sum(values) / len(values), "allValues": values},
        "threat": {"allValues": [v * 1.5 for v in values]}, "dtps": {"allValues": [400.0 - 0.02 * bonus[27] - 0.3 * bonus[25]] * len(values)},
        "chanceOfDeath": 0}
if player.get("healingModel"):  # a healer: HPS from healing power, Intellect, Spirit and MP5
    heal = 500 + 0.4 * bonus[4] + 0.6 * bonus[3] + 0.3 * bonus[13] + 1.0 * bonus[31]
    unit["dps"] = {"avg": 0.0, "allValues": [0.0] * len(values)}
    unit["hps"] = {"allValues": [heal + v - base for v in values]}
result = {"raidMetrics": {"parties": [{"players": [unit]}]},
          "echo": {"duration": request["encounter"]["duration"], "equipment": player["equipment"]}}
json.dump(result, open(args[args.index("--outfile") + 1], "w", encoding="utf-8"))
