"""
ICAR & State Agricultural Universities (SAUs) Package-of-Practices Provider.

Integrates verified agronomic research from ICAR Institutes (CICR, IISR, NRCP, DOGR)
and Maharashtra SAUs (MPKV Rahuri, VNMKV Parbhani, PDKV Akola).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.lake.providers.base import BaseDataProvider

logger = logging.getLogger("ICARProvider")

# Verified institutional knowledge base mapped by crop
ICAR_KNOWLEDGE_BASE: Dict[str, List[Dict[str, Any]]] = {
    "cotton": [
        {
            "title": "ICAR-CICR Cotton Pink Bollworm Integrated Resistance Management",
            "authority": "ICAR-Central Institute for Cotton Research (CICR Nagpur)",
            "pest": "pink_bollworm",
            "lang": "mr",
            "source_url": "https://cicr.icar.gov.in/advisories",
            "content": (
                "कापूस गुलाबी बोंड अळी (Pink Bollworm - Pectinophora gossypiella) एकात्मिक नियंत्रण: "
                "१. पिकाच्या सुरुवातीस एकरी ५ कामगंध सापळे (Pheromone Traps) लावावेत. "
                "२. आर्थिक नुकसानीची पातळी (ETL): प्रति सापळा सलग ३ दिवस ८ ते १० पतंग किंवा १०% प्रादुर्भावग्रस्त फुले. "
                "३. जैविक नियंत्रण: ट्रायकोकार्ड (Trichogramma bactrae) ५०,००० अंडी प्रति एकर तीन वेळा सोडावीत. "
                "४. रासायनिक नियंत्रण: प्रादुर्भाव वाढल्यास प्रोफेनोफॉस ५० ईसी (Profenofos 50 EC) २ मिली प्रति लिटर पाण्यात फवारावे."
            ),
        }
    ],
    "soybean": [
        {
            "title": "ICAR-IISR Soybean Girdle Beetle and Rust Management",
            "authority": "ICAR-Indian Institute of Soybean Research (IISR Indore)",
            "pest": "girdle_beetle_rust",
            "lang": "mr",
            "source_url": "https://iisrindore.icar.gov.in",
            "content": (
                "सोयाबीन चक्री भुंगा (Girdle Beetle) व तांबेरा (Rust) व्यवस्थापन: "
                "१. चक्री भुंग्याने कापलेली पाने व फांद्या गोळा करून नष्ट कराव्यात. "
                "२. प्रादुर्भाव दिसताच थायोमेथोक्साम १२.६% + लॅम्बडा सायहॅलोथ्रिन ९.५% झेडसी ०.३ मिली प्रति लिटर पाण्यात फवारावे. "
                "३. तांबेरा रोगासाठी टेब्युकोनाझोल २५.९ ईसी १ मिली किंवा हेक्साकोनाझोल ५ ईसी १ मिली प्रति लिटर पाण्यात मिसळून फवारावे."
            ),
        }
    ],
    "pomegranate": [
        {
            "title": "ICAR-NRCP Pomegranate Bacterial Blight (Telya) SOP",
            "authority": "ICAR-National Research Centre on Pomegranate (NRCP Solapur)",
            "pest": "telya_bacterial_blight",
            "lang": "mr",
            "source_url": "https://nrcpomegranate.icar.gov.in",
            "content": (
                "डाळिंब तेल्या (Bacterial Blight - Xanthomonas axonopodis pv. punicae) व्यवस्थापन: "
                "१. बागेतील तेल्याग्रस्त पाने, फुले व फळे वेळोवेळी काढून नष्ट करावीत. कात्री निर्जंतुक करून छाटणी करावी. "
                "२. कॉपर ऑक्सिक्लोराईड (Copper Oxychloride) २.५ ग्रॅम प्रति लिटर पाण्यात मिसळून फवारावे. "
                "३. जिवाणू नियंत्रणासाठी स्ट्रेप्टोसायक्लिन (Streptocycline) ०.२ ग्रॅम प्रति लिटर कॉपर सोबत फवारावे. "
                "४. बोर्डो मिश्रण (Bordeaux Mixture) ०.५% तीव्रतेचे नियमित अंतराने फवारावे."
            ),
        }
    ],
    "onion": [
        {
            "title": "ICAR-DOGR Onion Purple Blotch & Thrips Management",
            "authority": "ICAR-Directorate of Onion and Garlic Research (DOGR Pune)",
            "pest": "purple_blotch_thrips",
            "lang": "mr",
            "source_url": "https://dogr.icar.gov.in",
            "content": (
                "कांदा जांभळा करपा (Purple Blotch) आणि फुलकिडे (Thrips) नियंत्रण: "
                "१. पिवळे व निळे चिकट सापळे एकरी २५ लावावेत. "
                "२. फुलकिड्यांसाठी फिप्रोनिल ५ एससी (Fipronil 5 SC) १ मिली प्रति लिटर पाण्यात स्टिकरसह फवारावे. "
                "३. जांभळ्या करप्यासाठी मॅनकोझेब ७५ डब्ल्यूपी (Mancozeb) २.५ ग्रॅम किंवा डायफेनोकोनाझोल ०.५ मिली प्रति लिटर फवारावे."
            ),
        }
    ],
}


class ICARProvider(BaseDataProvider):
    """Provider for ICAR Institute & State Agri University Packages of Practice.

    F09: these entries are curated_static institutional knowledge compiled
    into the repository — NOT live extractions. They carry no fetch
    authority beyond their stated sources and must never count as live
    acquisition in discovery metrics.
    """

    def __init__(self, timeout_sec: float = 8.0):
        super().__init__(
            provider_id="icar_pop_registry",
            authority="ICAR Institutes & State Agri Universities",
            domain="institutional_pop",
            timeout_sec=timeout_sec,
        )

    def fetch_knowledge(self, crop: str, pest_or_topic: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieves official package of practice guidelines for crop."""
        crop_key = crop.lower().split()[0]
        entries = ICAR_KNOWLEDGE_BASE.get(crop_key, [])
        items = []
        for e in entries:
            items.append({
                "crop": crop.lower(),
                "title": e["title"],
                "pest": e["pest"],
                "authority": e["authority"],
                "content": e["content"],
                "lang": e["lang"],
                "source_url": e["source_url"],
                "provider_id": self.provider_id,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "acquisition_mode": "curated_static",
            })
        return items
