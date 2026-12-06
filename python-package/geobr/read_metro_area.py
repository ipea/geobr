import warnings

from geobr.utils import read_geobr_v2
from geobr._output import convert_output
from geobr._duckdb_backend import duckdb_connection
from geobr._docstrings import docparams


def _warn_duplicate_municipalities(relation) -> None:
    """Warn if any municipality appears more than once in the result."""
    cols = relation.columns
    if "code_muni" not in cols or "name_metro" not in cols:
        return

    dup_rows = (
        relation.filter("code_muni IS NOT NULL")
        .aggregate(
            "code_muni, COUNT(*) AS n_rows, COUNT(DISTINCT name_metro) AS n_metros",
            "code_muni",
        )
        .filter("n_rows > 1")
        .fetchall()
    )
    n_dup = len(dup_rows)
    if n_dup == 0:
        return

    n_same_metro = sum(1 for _, n_rows, n_metros in dup_rows if n_rows > n_metros)
    n_multi_metro = sum(1 for _, _, n_metros in dup_rows if n_metros > 1)

    same_label = (
        "within the same metropolitan area (e.g. multiple subdivisions)"
        if "subdivision" in cols
        else "within the same metropolitan area"
    )

    if n_same_metro > 0 and n_multi_metro > 0:
        detail = (
            f"{n_same_metro} {same_label}; "
            f"{n_multi_metro} across multiple metropolitan areas"
        )
    elif n_same_metro > 0:
        detail = same_label
    else:
        detail = "across multiple metropolitan areas"

    noun_verb = (
        "1 municipality appears"
        if n_dup == 1
        else f"{n_dup} municipalities appear"
    )

    warnings.warn(
        f"{noun_verb} more than once in this data set ({detail}). "
        "Deduplicate by `code_muni` (or by `name_metro` and `code_muni`) "
        "before joining or aggregating municipal-level data.",
        UserWarning,
        stacklevel=3,
    )


@docparams
def read_metro_area(
    year: int,
    code_state: str = "all",
    simplified: bool = True,
    output: str = "gpd",
    show_progress: bool = True,
    cache: bool = True,
    verbose: bool = False,
):
    """Download metropolitan area polygons grouped by metro region.

    Parameters
    ----------
    {year}
    {code_state}
    {simplified}
    {output}
    {show_progress}
    {cache}
    {verbose}

    Notes
    -----
    Under state legislation, some municipalities appear more than once in the
    official IBGE table: either across multiple ``subdivision`` entries within
    the same metropolitan area (for example, São Paulo appears five times in
    2021--2024 under Complementary Law 1,139/2011) or across overlapping
    metropolitan areas (for example, 38 municipalities in SC, GO, and MA in
    2023--2024).

    ``read_metro_area()`` preserves all official rows and emits a
    ``UserWarning`` whenever the returned data contains duplicate
    ``code_muni`` values. Before joining or aggregating municipal-level data,
    deduplicate with ``m.drop_duplicates(subset=["name_metro", "code_muni"])``
    (one row per municipality-metro pair) or
    ``m.drop_duplicates(subset=["code_muni"])`` (one row per municipality).

    """
    relation = read_geobr_v2(
        "metroarea",
        year,
        code=code_state,
        simplified=simplified,
        output="duckdb",
        show_progress=show_progress,
        cache=cache,
        verbose=verbose,
    )

    conn = duckdb_connection()
    _warn_duplicate_municipalities(relation)

    return convert_output(relation, output, conn)
