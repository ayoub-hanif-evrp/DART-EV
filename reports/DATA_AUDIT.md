# DATA_AUDIT

```json
{
  "sumo": {
    "path": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\network\\casablanca_real.net.xml",
    "exists": true,
    "sha256": "819f3120d9f32eaa51b7e949b81511c5a638fa58105ef0fbbb96bc8e04c0e2c2",
    "expected_sha256": "819f3120d9f32eaa51b7e949b81511c5a638fa58105ef0fbbb96bc8e04c0e2c2",
    "sha256_match": true,
    "edge_count": 34841,
    "junction_count": 13336,
    "scenarios": {
      "normal": {
        "path": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\scenarios\\normal.sumocfg",
        "exists": true,
        "route_file": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\routes\\normal.rou.xml",
        "route_exists": true,
        "counts": {
          "flow": 0,
          "vehicle": 3600,
          "route": 3600
        }
      },
      "rush_hour": {
        "path": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\scenarios\\rush_hour.sumocfg",
        "exists": true,
        "route_file": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\routes\\rush_hour.rou.xml",
        "route_exists": true,
        "counts": {
          "flow": 0,
          "vehicle": 6000,
          "route": 6000
        }
      },
      "night": {
        "path": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\scenarios\\night.sumocfg",
        "exists": true,
        "route_file": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\routes\\night.rou.xml",
        "route_exists": true,
        "counts": {
          "flow": 0,
          "vehicle": 900,
          "route": 900
        }
      },
      "friday_prayer": {
        "path": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\scenarios\\friday_prayer.sumocfg",
        "exists": true,
        "route_file": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\routes\\friday_prayer.rou.xml",
        "route_exists": true,
        "counts": {
          "flow": 0,
          "vehicle": 1125,
          "route": 1125
        }
      },
      "ramadan_iftar": {
        "path": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\scenarios\\ramadan_iftar.sumocfg",
        "exists": true,
        "route_file": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_sumo\\extracted\\Casablanca-SUMO-v2.2\\routes\\ramadan_iftar.rou.xml",
        "route_exists": true,
        "counts": {
          "flow": 0,
          "vehicle": 6546,
          "route": 6546
        }
      }
    },
    "status": "ok"
  },
  "manifests": {
    "sumo": null,
    "traffic": null,
    "charging": {
      "name": "charging_inventory",
      "updated_utc": "2026-11-25T18:19:22Z",
      "url": "https://api.openchargemap.io/v3/poi/",
      "license": "OCM terms / ODbL OSM",
      "files": [],
      "status": "empty",
      "hint": "Set OCM_API_KEY or allow Overpass"
    }
  },
  "traffic_workbook": {
    "status": "ok",
    "workbook": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_traffic\\raw\\Dataset_for_traffic_analysis_in_Casablanca_Morocco.xlsx",
    "sheets": [
      {
        "sheet": "Summary",
        "status": "parsed",
        "rows": 15,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 0. Coordinates",
        "status": "parsed",
        "rows": 113,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 1. Population size in eac",
        "status": "parsed",
        "rows": 25,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 2. Number of Tram and Bus",
        "status": "parsed",
        "rows": 25,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 3. Type of roads",
        "status": "parsed",
        "rows": 25,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 4. Land use variables ",
        "status": "parsed",
        "rows": 25,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 5. Monday",
        "status": "parsed",
        "rows": 444,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 6. Tuesday",
        "status": "parsed",
        "rows": 444,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table 7. Wednesday",
        "status": "parsed",
        "rows": 444,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table. 8 Thursday",
        "status": "parsed",
        "rows": 444,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table. 9 Friday",
        "status": "parsed",
        "rows": 444,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table. 10 Saturday",
        "status": "parsed",
        "rows": 444,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      },
      {
        "sheet": "Table. 11 Sunday",
        "status": "parsed",
        "rows": 444,
        "tti_columns": [],
        "coordinate_columns": [],
        "od_columns": []
      }
    ],
    "row_count": 3336,
    "tidy_path": "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\datasets\\casablanca_traffic\\processed\\workbook_tidy.csv"
  },
  "charging_summary": {
    "status": "empty",
    "records": 0
  },
  "vehicle_profiles": {
    "profiles": [
      "dacia_spring_representative",
      "megane_etech_representative"
    ]
  },
  "G1_checks": {
    "five_scenarios_present": true,
    "network_file_present": true
  }
}
```