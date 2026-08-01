"""Smoke test live Open-Meteo weather path."""
from factory.weather_service import build_weather_chat_response, is_weather_query

q = "या आठवड्याचा हवामान अंदाज व पाऊस किती पडेल?"
print("is_weather", is_weather_query(q))
r = build_weather_chat_response(q)
print("title", r["premium"]["title"])
print("mode", r["premium"]["meta"].get("mode"), r["premium"]["meta"].get("model_name"))
print("city", r["premium"]["meta"].get("city"), "source", r["premium"]["meta"].get("location_source"))
print("answer_head:")
print(r["answer"][:500])
assert r["premium"]["type"] == "weather_weekly"
assert r["premium"]["meta"].get("neural") is False
assert "उगवण" not in r["answer"] and "sugarcane" not in r["answer"].lower()
assert r["premium"]["meta"].get("total_rain_mm") is not None
print("OK")
