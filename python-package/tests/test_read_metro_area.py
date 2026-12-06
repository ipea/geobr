import warnings

import duckdb
import geopandas as gpd
import pyarrow as pa
import pytest
from shapely.geometry import Point

from geobr import read_metro_area
from tests.conftest import patch_module_attr, write_geom_parquet


def test_read_metro_area():

    gdf = read_metro_area(year=2024, code_state="AP")
    assert isinstance(gdf, gpd.GeoDataFrame)
    assert not gdf.empty

    with pytest.raises(Exception):
        read_metro_area(year=9999999)


def _mock_metro_parquet(tmp_path, monkeypatch, data, filename="metroarea.parquet"):
    n_rows = len(data["code_muni"])
    path = write_geom_parquet(
        tmp_path / filename,
        data,
        geometry=[Point(i, i) for i in range(n_rows)],
    )
    patch_module_attr(monkeypatch, "geobr.utils", "download_parquet", lambda *a, **kw: path)
    return path


def test_unique_municipalities_emit_no_warning(tmp_path, monkeypatch, duckdb_conn):
    _mock_metro_parquet(
        tmp_path,
        monkeypatch,
        {
            "code_muni": [3304557.0, 3303302.0],
            "name_muni": ["Rio de Janeiro", "Niterói"],
            "name_metro": ["RM Rio de Janeiro", "RM Rio de Janeiro"],
            "subdivision": ["Sub A", "Sub B"],
            "abbrev_state": ["RJ", "RJ"],
            "code_state": [33.0, 33.0],
        },
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        gdf = read_metro_area(year=2024)
    assert [w for w in caught if issubclass(w.category, UserWarning)] == []
    assert len(gdf) == 2


def test_warns_on_same_metro_multiple_subdivisions(tmp_path, monkeypatch, duckdb_conn):
    _mock_metro_parquet(
        tmp_path,
        monkeypatch,
        {
            "code_muni": [3550308.0] * 5,
            "name_muni": ["São Paulo"] * 5,
            "name_metro": ["Recorte Metropolitano de São Paulo"] * 5,
            "subdivision": [f"Sub-região {i}" for i in range(1, 6)],
            "abbrev_state": ["SP"] * 5,
            "code_state": [35.0] * 5,
        },
    )
    with pytest.warns(
        UserWarning,
        match="1 municipality appears more than once.*multiple subdivisions",
    ):
        gdf = read_metro_area(year=2024)
    assert len(gdf) == 5


def test_warns_without_subdivision_column(tmp_path, monkeypatch, duckdb_conn):
    _mock_metro_parquet(
        tmp_path,
        monkeypatch,
        {
            "code_muni": [3302007.0, 3302007.0],
            "name_muni": ["Itaguaí", "Itaguaí"],
            "name_metro": ["Rm Rio de Janeiro", "Rm Rio de Janeiro"],
            "abbrev_state": ["RJ", "RJ"],
            "code_state": [33.0, 33.0],
        },
    )
    with pytest.warns(UserWarning, match="within the same metropolitan area") as rec:
        read_metro_area(year=2024)
    assert "subdivisions" not in str(rec[0].message)


def test_warns_on_multi_metro_overlaps(tmp_path, monkeypatch, duckdb_conn):
    _mock_metro_parquet(
        tmp_path,
        monkeypatch,
        {
            "code_muni": [4201307.0, 4201307.0, 4202057.0, 4202057.0],
            "name_muni": ["Araquari", "Araquari", "Balneário Barra do Sul", "Balneário Barra do Sul"],
            "name_metro": ["RM A", "RM B", "RM A", "RM B"],
            "subdivision": ["Núcleo"] * 4,
            "abbrev_state": ["SC"] * 4,
            "code_state": [42.0] * 4,
        },
    )
    with pytest.warns(
        UserWarning,
        match="2 municipalities appear more than once.*across multiple metropolitan areas",
    ):
        gdf = read_metro_area(year=2024)
    assert len(gdf) == 4


def test_warns_on_combined_same_and_multi_metro(tmp_path, monkeypatch, duckdb_conn):
    _mock_metro_parquet(
        tmp_path,
        monkeypatch,
        {
            "code_muni": [3550308.0, 3550308.0, 4201307.0, 4201307.0],
            "name_muni": ["São Paulo", "São Paulo", "Araquari", "Araquari"],
            "name_metro": ["RM SP", "RM SP", "RM A", "RM B"],
            "subdivision": ["Sub 1", "Sub 2", "Sub X", "Sub X"],
            "abbrev_state": ["SP", "SP", "SC", "SC"],
            "code_state": [35.0, 35.0, 42.0, 42.0],
        },
    )
    with pytest.warns(
        UserWarning,
        match="1 within the same metropolitan area.*1 across multiple metropolitan areas",
    ):
        read_metro_area(year=2024)


def test_ignores_null_code_muni_without_warning(tmp_path, monkeypatch, duckdb_conn):
    _mock_metro_parquet(
        tmp_path,
        monkeypatch,
        {
            "code_muni": [float("nan"), float("nan"), 3304557.0],
            "name_muni": ["A", "B", "Rio de Janeiro"],
            "name_metro": ["RM A", "RM A", "RM A"],
            "abbrev_state": ["RJ", "RJ", "RJ"],
            "code_state": [33.0, 33.0, 33.0],
        },
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        gdf = read_metro_area(year=2024)
    assert [w for w in caught if issubclass(w.category, UserWarning)] == []
    assert len(gdf) == 3


@pytest.mark.parametrize(
    "output_mode,expected_type",
    [
        ("gpd", gpd.GeoDataFrame),
        ("arrow", pa.Table),
        ("duckdb", duckdb.DuckDBPyRelation),
    ],
)
def test_warns_across_all_output_modes(
    tmp_path, monkeypatch, duckdb_conn, output_mode, expected_type
):
    _mock_metro_parquet(
        tmp_path,
        monkeypatch,
        {
            "code_muni": [3550308.0, 3550308.0],
            "name_muni": ["São Paulo", "São Paulo"],
            "name_metro": ["RM SP", "RM SP"],
            "subdivision": ["Sub 1", "Sub 2"],
            "abbrev_state": ["SP", "SP"],
            "code_state": [35.0, 35.0],
        },
    )
    with pytest.warns(UserWarning, match="more than once"):
        res = read_metro_area(year=2024, output=output_mode)
    assert isinstance(res, expected_type)


@pytest.mark.network
def test_read_metro_area_sp_warns_and_preserves_rows():
    with pytest.warns(UserWarning, match="more than once"):
        gdf = read_metro_area(year=2024, code_state="SP")
    assert (gdf["code_muni"] == 3550308).sum() == 5


@pytest.mark.network
def test_read_metro_area_rj_no_duplicate_warning():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        gdf = read_metro_area(year=2024, code_state="RJ")
    assert [w for w in caught if issubclass(w.category, UserWarning)] == []
    assert not gdf.empty
