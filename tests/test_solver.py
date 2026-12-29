from datetime import timezone

import pandas as pd
import pytest

from railtemp.Montecarlo import SimuRun
from railtemp.ParameterValue import UniformParameterValue
from railtemp.railtemp import CNU, Rail, RailMaterial, WeatherData

PREVIOUS = 26.309628920009402
SUNLIT_AREA = 0.12311412073177597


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


def test_solver_stays_on_the_physical_branch():
    # These draws send the unbounded secant iteration to the negative Kelvin root.
    draws = iter([439, 439, 439, 450, 454.6967823328619])

    def specific_heat(temperature):
        return next(draws, 466.29762846829266)

    model = simulation(specific_heat)
    model.run_fixed_area(Trail_initial=PREVIOUS, Area=SUNLIT_AREA)

    # With the recorded heat capacity the roots are 27.032 and -1897.078 Celsius.
    assert model.result["specific_heat"].iloc[1] == 466.29762846829266
    assert model.result["Tr_simu"].iloc[1] == pytest.approx(27.03207684)


def test_specific_heat_is_sampled_once_per_step(monkeypatch):
    heat = UniformParameterValue(439, 487)
    draws = iter([466.29762846829266])
    monkeypatch.setattr(heat, "get_value", lambda: next(draws))
    run = SimuRun(simulation(heat))
    run.run(Trail_initial=PREVIOUS)

    assert run.result_df["specific_heat"].iloc[1] == 466.29762846829266
    assert run.get_summary()["parameters"]["mc_material_specific_heat"] == str(heat)


def test_heat_law_uses_the_solved_temperature_in_celsius():
    model = simulation(lambda temperature: 450 + temperature)
    model.run_fixed_area(Trail_initial=PREVIOUS, Area=SUNLIT_AREA)
    row = model.result.iloc[1]

    assert row["Tr_simu"] == pytest.approx(27.01825662)
    assert row["specific_heat"] == pytest.approx(450 + row["Tr_simu"])


def test_unlit_rail_at_ambient_temperature_stays_in_equilibrium():
    model = simulation(450)
    ambient = model.weather.Tamb.iloc[0]
    model.run_fixed_area(Trail_initial=ambient, Area=0)

    assert model.result["Tr_simu"].iloc[1] == pytest.approx(ambient)


def test_discontinuous_heat_does_not_create_a_spurious_solution():
    # Neither branch has a root in the temperature range where it applies.
    model = simulation(lambda temperature: 439 if temperature < 27.05 else 487)

    with pytest.raises(RuntimeError, match="index 1"):
        model.run_fixed_area(Trail_initial=PREVIOUS, Area=SUNLIT_AREA)
