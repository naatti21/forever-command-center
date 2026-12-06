// Export the locked engine's character-sheet stats for the Bear templates.
package main

import (
	"encoding/json"
	"log"
	"math"
	"os"

	"github.com/wowsims/forever/sim"
	"github.com/wowsims/forever/sim/core"
	"github.com/wowsims/forever/sim/core/proto"
	"google.golang.org/protobuf/encoding/protojson"
)

type sheet struct {
	Health    float64 `json:"health"`
	Stamina   float64 `json:"stamina"`
	Armor     float64 `json:"armor"`
	DodgePct  float64 `json:"dodge_sheet_percent"`
	CritPct   float64 `json:"melee_crit_sheet_percent"`
	BossLevel int32   `json:"attacker_level"`
	Reduction float64 `json:"physical_armor_reduction"`
	EHP       float64 `json:"landed_physical_ehp"`
}

func main() {
	if len(os.Args) != 2 {
		log.Fatal("usage: bear_sheet input.json")
	}
	data, err := os.ReadFile(os.Args[1])
	if err != nil {
		log.Fatal(err)
	}
	var requests map[string]json.RawMessage
	if err := json.Unmarshal(data, &requests); err != nil {
		log.Fatal(err)
	}
	sim.RegisterAll()
	results := make(map[string]sheet, len(requests))
	for name, raw := range requests {
		var request proto.RaidSimRequest
		if err := (protojson.UnmarshalOptions{DiscardUnknown: true}).Unmarshal(raw, &request); err != nil {
			log.Fatalf("%s: %v", name, err)
		}
		response := core.ComputeStats(&proto.ComputeStatsRequest{
			Raid: request.Raid, Encounter: request.Encounter, SkipRotation: true,
		})
		if response.GetErrorResult() != "" {
			log.Fatalf("%s: %s", name, response.GetErrorResult())
		}
		stats := response.RaidStats.Parties[0].Players[0].FinalStats
		armor := stats.Stats[proto.Stat_StatArmor]
		health := stats.Stats[proto.Stat_StatHealth]
		level := request.Encounter.Targets[0].Level
		reduction := math.Min(.75, armor/(armor+400+85*float64(level)))
		results[name] = sheet{
			Health: health, Stamina: stats.Stats[proto.Stat_StatStamina], Armor: armor,
			DodgePct:  stats.PseudoStats[proto.PseudoStat_PseudoStatDodgePercent],
			CritPct:   stats.PseudoStats[proto.PseudoStat_PseudoStatMeleeCritPercent],
			BossLevel: level, Reduction: reduction, EHP: health / (1 - reduction),
		}
	}
	encoder := json.NewEncoder(os.Stdout)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(results); err != nil {
		log.Fatal(err)
	}
}
