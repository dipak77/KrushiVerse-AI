# Live market via Agmarknet 2.0 / data.gov.in with explicit fallback labeling (acquisition_mode)
# No random synthetic fallback — local KB is labeled "local_kb_fallback" with disclaimer
from core.gateway.decg.agmarknet_live import agmarknet_live_client
from products.farmer.live_feeds.opendata_client import opendata_client


class MarketFeedProvider:
    """Agmarknet 2.0 / data.gov.in market price provider with local open KB fallback.
    acquisition_mode: "live_api" when Agmarknet/data.gov.in succeeds, "local_kb_fallback" otherwise.
    No random numbers — fallback is curated KB snapshot labeled with disclaimer.
    """

    def __init__(self):
        self._prices_db = None

    @property
    def prices_db(self) -> list[dict]:
        if self._prices_db is None:
            from products.farmer.knowledge.dataset_loader import kb_loader
            self._prices_db = kb_loader.market_prices.get("markets", [])
        return self._prices_db

    def get_market_prices(self, crop: str | None = None, district: str | None = None) -> list[dict]:
        # 1. Primary: Official data.gov.in OpenData API (when DATA_GOV_IN_API_KEY is configured)
        if opendata_client.configured:
            live = opendata_client.fetch_commodity_prices(
                state="Maharashtra",
                district=district,
                commodity=crop,
                limit=40,
            )
            if live.get("mode") == "live" and live.get("records"):
                labeled = []
                for r in live["records"]:
                    rr = dict(r)
                    rr.setdefault("acquisition_mode", "live_api")
                    rr.setdefault("disclaimer", None)
                    rr.setdefault("source_mode", "live")
                    labeled.append(rr)
                return labeled

        # 2. Secondary: Live Agmarknet 2.0 CAPTCHA-free daily APMC feed
        if crop:
            try:
                live_agmark = agmarknet_live_client.fetch_mandi_prices(crop=crop, state="Maharashtra", limit=30)
                if live_agmark:
                    def _label_live(records):
                        out = []
                        for r in records:
                            rr = dict(r)
                            rr.setdefault("acquisition_mode", "live_api")
                            rr.setdefault("disclaimer", None)
                            rr.setdefault("source_mode", "live")
                            out.append(rr)
                        return out
                    if district:
                        d_low = district.lower()
                        filtered = [
                            m for m in live_agmark
                            if d_low in str(m.get("district", "")).lower() or d_low in str(m.get("mandi", "")).lower()
                        ]
                        if filtered:
                            return _label_live(filtered)
                    return _label_live(live_agmark)
            except Exception:
                pass

        # 3. Tertiary: Local curated market snapshot KB (labeled fallback, no random)
        results = []
        for m in self.prices_db:
            m_crop = (m.get("crop") or m.get("crop_en") or "").lower()
            m_dist = (m.get("district") or m.get("market_name") or "").lower()

            crop_match = (
                crop is None
                or crop.lower() in m_crop
                or crop in m.get("crop_mr", "")
                or crop in m.get("crop_en", "")
            )
            dist_match = district is None or district.lower() in m_dist

            if crop_match and dist_match:
                # label fallback explicitly; do not claim live Agmarknet
                labeled = dict(m)
                labeled.setdefault("acquisition_mode", "local_kb_fallback")
                labeled.setdefault("disclaimer", "Local curated KB snapshot — not live Agmarknet; set DATA_GOV_IN_API_KEY for live")
                labeled.setdefault("source_mode", "local_kb_fallback")
                results.append(labeled)

        if not results and (crop or district):
            # Honesty: an unmatched crop/district must NOT return other crops' rows.
            return []
        # Ensure every fallback record carries acquisition_mode/disclaimer
        for r in results:
            r.setdefault("acquisition_mode", "local_kb_fallback")
            r.setdefault("disclaimer", "Local curated KB snapshot — not live Agmarknet; set DATA_GOV_IN_API_KEY for live")
        return results

    def get_market_summary_for_crop(self, crop: str) -> dict:
        matched = self.get_market_prices(crop=crop)
        # normalize field names from live vs local
        cleaned = []
        for m in matched:
            if "modal_price_rs_quintal" in m and m["modal_price_rs_quintal"] is not None:
                cleaned.append(m)
            elif m.get("modal_price") is not None:
                cleaned.append({**m, "modal_price_rs_quintal": m.get("modal_price")})
        if not cleaned:
            return {
                "crop": crop,
                "found": False,
                "message": f"No active market feeds found for {crop}.",
                "opendata": opendata_client.status(),
                "acquisition_mode": "unavailable",
                "disclaimer": "No market data — not live Agmarknet",
            }

        avg_modal = sum(float(m["modal_price_rs_quintal"]) for m in cleaned) / len(cleaned)
        max_price = max(float(m.get("max_price_rs_quintal") or m["modal_price_rs_quintal"]) for m in cleaned)
        min_price = min(float(m.get("min_price_rs_quintal") or m["modal_price_rs_quintal"]) for m in cleaned)

        is_live = any(
            m.get("source_mode") == "live"
            or m.get("acquisition_mode") == "live_api"
            or "live" in str(m.get("source", "")).lower()
            or m.get("source") == "data.gov.in"
            for m in cleaned
        )

        return {
            "crop": crop,
            "found": True,
            "average_modal_price_rs_quintal": round(avg_modal, 2),
            "highest_market_price_rs_quintal": max_price,
            "lowest_market_price_rs_quintal": min_price,
            "reporting_mandis": [m.get("mandi") or m.get("market") for m in cleaned],
            "records": cleaned,
            "opendata": opendata_client.status(),
            "source_mode": "live" if is_live else "local_or_fallback",
            "acquisition_mode": "live_api" if is_live else "local_kb_fallback",
            "disclaimer": None if is_live else "Local curated KB snapshot — not live Agmarknet; set DATA_GOV_IN_API_KEY for live",
        }


market_feed = MarketFeedProvider()
