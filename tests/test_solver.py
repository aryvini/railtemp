from datetime import timezone

import pandas as pd

from railtemp.Montecarlo import SimuRun
from railtemp.ParameterValue import UniformParameterValue
from railtemp.railtemp import CNU, Rail, RailMaterial, WeatherData

PREVIOUS = 26.309628920009402


def simulation(specific_heat):
    # The 10:30 to 10:45 step of the run attached to #23.
    steel = RailMaterial(
        density=7985.744341759506,
        solar_absort=0.8755433037269807,
        emissivity=0.8595733836399396,
        specific_heat=specific_heat,
    )
    rail = Rail(
        name="UIC54",
        azimuth=93,
        lat=41.482628,
        long=-7.183741,
        elev=220,
        cross_area=0.007106868762573473,
        convection_area=0.40064909343939814,
        radiation_area=0.3492677076948124,
        ambient_emissivity=0.5476051853664888,
        material=steel,
    )
    dates = pd.date_range("2020-08-16 10:30", periods=2, freq="15min")
    weather = WeatherData(
        solar_radiation=pd.Series(335.77343333333334, index=dates),
        ambient_temperature=pd.Series(24.181627226811372, index=dates),
        wind_velocity=pd.Series(1.2522897263030854, index=dates),
        timezone=timezone.utc,
    )
    return CNU(rail, weather)


def test_specific_heat_is_sampled_once_per_step(monkeypatch):
    heat = UniformParameterValue(439, 487)
    draws = iter([466.29762846829266])
    monkeypatch.setattr(heat, "get_value", lambda: next(draws))
    run = SimuRun(simulation(heat))
    run.run(Trail_initial=PREVIOUS)

    assert run.result_df["specific_heat"].iloc[1] == 466.29762846829266
    assert run.get_summary()["parameters"]["mc_material_specific_heat"] == str(heat)
