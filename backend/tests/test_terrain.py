from conftest import make_night

from paala import advisor, frost, terrain


def test_pooling_only_for_fields_lower_than_surroundings():
    assert terrain.pooling_from(300, [340] * 8)["pooling_c"] == 0.8      # 40 m hollow
    assert terrain.pooling_from(300, [305] * 8)["pooling_c"] == 0.0      # too shallow to matter
    assert terrain.pooling_from(300, [260] * 8)["pooling_c"] == 0.0      # on a rise: never "safer"
    assert terrain.pooling_from(100, [600] * 8)["pooling_c"] == terrain.MAX_POOLING_C


def test_ring_points_are_about_3_km_away():
    for la, lo in terrain._ring(27.6, 75.1):
        assert 2.5 < ((la - 27.6) ** 2 * 111 ** 2 + (lo - 75.1) ** 2 * (111 * 0.886) ** 2) ** 0.5 < 3.5


def test_pooling_counts_on_clear_calm_nights_only():
    temps = [6, 5, 4, 3.5, 3, 3, 3, 3.2, 3.5, 4, 5, 6, 8]
    clear = make_night(temps, cloud=0, wind=2)
    cloudy = make_night(temps, cloud=100, wind=20)
    base_clear = frost.assess(clear, 0.0).min_leaf_c
    assert frost.assess(clear, 0.0, pooling_c=2.0).min_leaf_c < base_clear - 1.0
    base_cloudy = frost.assess(cloudy, 0.0).min_leaf_c
    assert abs(frost.assess(cloudy, 0.0, pooling_c=2.0).min_leaf_c - base_cloudy) < 0.3


def test_advisory_reports_terrain_when_it_matters():
    night = make_night([6, 5, 4, 3.5, 3, 3, 3, 3.2, 3.5, 4, 5, 6, 8])
    land = terrain.pooling_from(300, [360] * 8)
    flat = advisor.advise(advisor.FieldRequest(lat=27.6, lon=75.1, crop="mustard"), night)
    low = advisor.advise(advisor.FieldRequest(lat=27.6, lon=75.1, crop="mustard", terrain=land), night)
    assert flat.terrain is None and low.terrain["lower_by_m"] == 60
    assert low.min_leaf_c < flat.min_leaf_c and low.probability >= flat.probability
