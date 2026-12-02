// Compare the Cat character sheet through the upstream ComputeStats API.
package main

import (
	"encoding/json"
	"fmt"
	"log"
	"os"

	"github.com/wowsims/forever/sim"
	"github.com/wowsims/forever/sim/core"
	"github.com/wowsims/forever/sim/core/proto"
	"google.golang.org/protobuf/encoding/protojson"
)

type result struct {
	AddedStamina int     `json:"added_stamina"`
	Stamina      float64 `json:"stamina"`
	Health       float64 `json:"health"`
}

func main() {
	if len(os.Args) != 2 {
		log.Fatal("usage: health request.json")
	}
	source, err := os.ReadFile(os.Args[1])
	if err != nil {
		log.Fatal(err)
	}
	var request proto.RaidSimRequest
	if err := protojson.Unmarshal(source, &request); err != nil {
		log.Fatal(err)
	}
	sim.RegisterAll()
	player := request.Raid.Parties[0].Players[0]
	rows := make([]result, 0, 3)
	for _, added := range []int{0, 1, 10} {
		stats := make([]float64, len(proto.Stat_name))
		stats[proto.Stat_StatStamina] = float64(added)
		player.BonusStats = &proto.UnitStats{Stats: stats}
		response := core.ComputeStats(&proto.ComputeStatsRequest{
			Raid: request.Raid, Encounter: request.Encounter, SkipRotation: true,
		})
		if response.GetErrorResult() != "" {
			log.Fatal(response.GetErrorResult())
		}
		sheet := response.RaidStats.Parties[0].Players[0].FinalStats.Stats
		rows = append(rows, result{added, sheet[proto.Stat_StatStamina], sheet[proto.Stat_StatHealth]})
	}
	data, err := json.Marshal(rows)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(string(data))
}
