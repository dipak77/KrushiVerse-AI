import pytest
from core.gateway.decg.agmarknet_live import AgmarknetLiveClient, agmarknet_live_client
from products.farmer.live_feeds.market_feed import MarketFeedProvider


def test_known_commodities_mapping():
    assert "soybean" in AgmarknetLiveClient.KNOWN_COMMODITIES
    assert "cotton" in AgmarknetLiveClient.KNOWN_COMMODITIES
    assert "onion" in AgmarknetLiveClient.KNOWN_COMMODITIES
    assert "wheat" in AgmarknetLiveClient.KNOWN_COMMODITIES
    
    soy_info = AgmarknetLiveClient.KNOWN_COMMODITIES["soybean"]
    assert soy_info[0] == 13
    assert soy_info[1] == 3
    assert soy_info[2] == "soyabean"


def test_agmarknet_live_client_fetch():
    records = agmarknet_live_client.fetch_mandi_prices("Soybean", state="Maharashtra", limit=5)
    assert isinstance(records, list)
    if records:
        rec = records[0]
        assert "mandi" in rec
        assert "modal_price_rs_quintal" in rec
        assert rec["modal_price_rs_quintal"] > 0
        assert "arrival_date" in rec
        assert rec["source"] == "Agmarknet Live 2.0"
        assert rec["source_mode"] == "live"


def test_market_feed_provider_integration():
    provider = MarketFeedProvider()
    summary = provider.get_market_summary_for_crop("Soybean")
    assert summary["found"] is True
    assert summary["source_mode"] == "live"
    assert summary["average_modal_price_rs_quintal"] is not None
    assert len(summary["records"]) > 0
