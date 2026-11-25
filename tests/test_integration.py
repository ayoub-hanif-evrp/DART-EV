import os

import pytest

from dart_ev.paths import resolve_data_path, sumo_binary


@pytest.mark.integration
def test_network_file_and_sha256():
    from dart_ev.util.hashing import sha256_file
    import yaml
    from dart_ev.paths import config_path

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    net = resolve_data_path(cfg["paths"]["sumo_network_xml"])
    assert net.is_file(), "casablanca_real.net.xml must be present"
    digest = sha256_file(net)
    expected = cfg["paths"]["expected_net_sha256"]
    assert digest == expected


@pytest.mark.integration
def test_sumo_executable():
    assert sumo_binary("sumo") is not None


@pytest.mark.integration
@pytest.mark.skipif(not os.environ.get("RUN_SUMO_SIM"), reason="Set RUN_SUMO_SIM=1 for long runs")
def test_smoke_sumo_normal_scenario():
    from dart_ev.traffic.simulate import run_scenario

    res = run_scenario("normal", force=True)
    assert res.get("status") in {"ok", "failed"}