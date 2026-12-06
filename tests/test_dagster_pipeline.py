from dagster import AssetKey

from src.pipeline.definitions import defs


def test_pipeline_assets_have_expected_dependencies():
    graph = defs.resolve_asset_graph()

    assert {
        key.to_user_string() for key in graph.get_all_asset_keys()
    } == {
        "raw_prices",
        "cleaned_prices",
        "stored_prices",
        "daily_statistics",
    }
    assert graph.get(AssetKey("raw_prices")).parent_keys == set()
    assert graph.get(AssetKey("cleaned_prices")).parent_keys == {
        AssetKey("raw_prices")
    }
    assert graph.get(AssetKey("stored_prices")).parent_keys == {
        AssetKey("cleaned_prices")
    }
    assert graph.get(AssetKey("daily_statistics")).parent_keys == {
        AssetKey("stored_prices"),
        AssetKey("cleaned_prices"),
    }
