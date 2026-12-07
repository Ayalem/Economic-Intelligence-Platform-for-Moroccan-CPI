import pytest


@pytest.mark.parametrize("url", [
    "/", "/api/health", "/api/meta", "/api/eda/kpis", "/api/eda/series/cities",
    "/api/eda/series/categories", "/api/eda/inflation", "/api/correlation/matrix",
    "/api/correlation/matrix?transform=level", "/api/correlation/pair?a=01&b=07",
    "/api/clustering/categories", "/api/clustering/cities",
])
def test_endpoints_ok(client, url):
    res = client.get(url)
    assert res.status_code == 200, res.get_json()


def test_kpis_content(client):
    k = client.get("/api/eda/kpis").get_json()
    for key in ("inflation_yoy", "inflation_change_pp", "annual_inflation", "top_cities", "top_categories"):
        assert key in k
    assert len(k["top_cities"]) == 5


@pytest.mark.parametrize("url,status", [
    ("/api/correlation/pair?a=01&b=99", 400),
    ("/api/correlation/pair?a=01&b=01", 400),
    ("/api/correlation/matrix?transform=foo", 400),
    ("/api/clustering/planets", 404),
    ("/api/nope", 404),
])
def test_errors_are_json(client, url, status):
    res = client.get(url)
    assert res.status_code == status
    assert "error" in res.get_json()


def test_clustering_is_reproducible(client):
    a = client.get("/api/clustering/categories").get_json()
    from core import clustering
    clustering.cluster.cache_clear()
    b = client.get("/api/clustering/categories").get_json()
    assert [p["cluster"] for p in a["points"]] == [p["cluster"] for p in b["points"]]


def test_forecast_endpoints(client):
    from config import ARTIFACTS_DIR
    if not (ARTIFACTS_DIR / "evaluation.json").exists():
        pytest.skip("run python -m evaluation.run_backtest first")
    ev = client.get("/api/evaluation").get_json()
    assert "conclusion" in ev and "dm" in ev
    for m in ev["models"]:
        res = client.get(f"/api/forecast/{m}").get_json()
        assert len(res["future"]["mean"]) == 12
        assert "95" in res["future"]["lower"]
    assert client.get("/api/forecast/xgboost").status_code == 404


def test_research_endpoint(client):
    from config import ARTIFACTS_DIR
    if not (ARTIFACTS_DIR / "research.json").exists():
        pytest.skip("run python -m research.build first")
    r = client.get("/api/research").get_json()
    assert len(r["findings"]) >= 6
    assert abs(sum(v[-1] for k, v in r["contributions"]["blocks"].items() if k != "Inflation totale")
               - r["contributions"]["blocks"]["Inflation totale"][-1]) < 0.2
