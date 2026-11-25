from dart_ev.energy.battery_parse import _wh_to_kwh, parse_battery_totals, parse_tripinfo_rows


def test_wh_to_kwh():
    assert _wh_to_kwh("1500") == 1.5
    assert _wh_to_kwh(26800) == 26.8


def test_parse_battery_charge_drop(tmp_path):
    xml = tmp_path / "b.xml"
    xml.write_text(
        """<?xml version="1.0"?>
<battery-export>
  <timestep time="0">
    <vehicle id="v1" actualBatteryCapacity="1000" totalEnergyConsumed="0" totalEnergyRegenerated="0"/>
  </timestep>
  <timestep time="10">
    <vehicle id="v1" actualBatteryCapacity="850" totalEnergyConsumed="200" totalEnergyRegenerated="50"/>
  </timestep>
</battery-export>
""",
        encoding="utf-8",
    )
    totals = parse_battery_totals(xml)
    assert abs(totals["v1"] - 0.15) < 1e-9
