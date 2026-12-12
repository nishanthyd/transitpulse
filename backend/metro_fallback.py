from __future__ import annotations

import heapq
import json
import math
from typing import Any, Dict, List, Optional, Tuple

from database import DEFAULT_DB_PATH, get_connection

# Bilingual English + Kannada labels for all Metro stations & feeder stops
STATION_KN_LABELS: Dict[str, str] = {
    # Green Line
    "Nagasandra": "ನಾಗಸಂದ್ರ",
    "Peenya Industry": "ಪೀಣ್ಯ ಇಂಡಸ್ಟ್ರಿ",
    "Yeshwantpur": "ಯಶವಂತಪುರ",
    "Malleswaram": "ಮಲ್ಲೇಶ್ವರಂ",
    "Majestic": "ಮೆಜೆಸ್ಟಿಕ್",
    "Chickpete": "ಚಿಕ್ಕಪೇಟೆ",
    "KR Market": "ಕೆ.ಆರ್. ಮಾರ್ಕೆಟ್",
    "National College": "ನ್ಯಾಷನಲ್ ಕಾಲೇಜ್",
    "Lalbagh": "ಲಾಲ್‌ಬಾಗ್",
    "South End Circle": "ಸೌತ್ ಎಂಡ್ ಸರ್ಕಲ್",
    "Jayanagar": "ಜಯನಗರ",
    "RV Road": "ಆರ್.ವಿ. ರಸ್ತೆ",
    "Banashankari": "ಬನಶಂಕರಿ",
    "JP Nagar": "ಜೆ.ಪಿ. ನಗರ",
    "Yelachenahalli": "ಯಲಚೇನಹಳ್ಳಿ",
    "Konanakunte Cross": "ಕೋಣನಕುಂಟೆ ಕ್ರಾಸ್",
    "Silk Institute": "ಸಿಲ್ಕ್ ಇನ್‌ಸ್ಟಿಟ್ಯೂಟ್",
    # Purple Line
    "Challaghatta": "ಚಲ್ಲಘಟ್ಟ",
    "Kengeri": "ಕೆಂಗೇರಿ",
    "Vijayanagar": "ವಿಜಯನಗರ",
    "Magadi Road": "ಮಾಗಡಿ ರಸ್ತೆ",
    "Vidhana Soudha": "ವಿಧಾನ ಸೌಧ",
    "Cubbon Park": "ಕಬ್ಬನ್ ಪಾರ್ಕ್",
    "MG Road": "ಎಂ.ಜಿ. ರಸ್ತೆ",
    "Trinity": "ಟ್ರಿನಿಟಿ",
    "Indiranagar": "ಇಂದಿರಾನಗರ",
    "Baiyappanahalli": "ಬೈಯಪ್ಪನಹಳ್ಳಿ",
    "KR Pura": "ಕೆ.ಆರ್. ಪುರ",
    "Whitefield (Kadugodi)": "ವೈಟ್‌ಫೀಲ್ಡ್ (ಕಾಡುಗೋಡಿ)",
    # Yellow Line
    "Ragigudda": "ರಾಗಿಗುಡ್ಡ",
    "Jayadeva Hospital": "ಜಯದೇವ ಆಸ್ಪತ್ರೆ",
    "BTM Layout": "ಬಿಟಿಎಂ ಲೇಔಟ್",
    "Central Silk Board": "ಸೆಂಟ್ರಲ್ ಸಿಲ್ಕ್ ಬೋರ್ಡ್",
    "Bommanahalli": "ಬೊಮ್ಮನಹಳ್ಳಿ",
    "Hongasandra": "ಹೊಂಗಸಂದ್ರ",
    "Kudlu Gate": "ಕುಡ್ಲು ಗೇಟ್",
    "Singasandra": "ಸಿಂಗಸಂದ್ರ",
    "Hosa Road": "ಹೊಸ ರಸ್ತೆ",
    "Beratena Agrahara": "ಬೆರಟೇನ ಅಗ್ರಹಾರ",
    "Electronic City": "ಎಲೆಕ್ಟ್ರಾನಿಕ್ ಸಿಟಿ",
    "Infosys Foundation Konappana Agrahara": "ಇನ್ಫೋಸಿಸ್ ಫೌಂಡೇಶನ್ ಕೋನಪ್ಪನ ಅಗ್ರಹಾರ",
    "Huskur Road": "ಹುಸ್ಕೂರು ರಸ್ತೆ",
    "Hebbagodi": "ಹೆಬ್ಬಗೋಡಿ",
    "Bommasandra": "ಬೊಮ್ಮಸಂದ್ರ",
    # Pink Line
    "Kalena Agrahara": "ಕಲೇನ ಅಗ್ರಹಾರ",
    "Hulimavu": "ಹುಳಿಮಾವು",
    "IIMB": "ಐಐಎಂಬಿ",
    "JP Nagar 4th Phase": "ಜೆ.ಪಿ. ನಗರ 4ನೇ ಹಂತ",
    "Tavarekere": "ತಾವರೆಕೆರೆ",
    "Dairy Circle": "ಡೈರಿ ಸರ್ಕಲ್",
    "Lakkasandra": "ಲಕ್ಕಸಂದ್ರ",
    "Langford Town": "ಲ್ಯಾಂಗ್‌ಫೋರ್ಡ್ ಟೌನ್",
    "National Military Memorial": "ನ್ಯಾಷನಲ್ ಮಿಲಿಟರಿ ಮೆಮೋರಿಯಲ್",
    "Shivajinagar": "ಶಿವಾಜಿನಗರ",
    "Cantonment": "ಕಂಟೋನ್ಮೆಂಟ್",
    "Pottery Town": "ಪಾಟರಿ ಟೌನ್",
    "Tannery Road": "ಟ್ಯಾನರಿ ರಸ್ತೆ",
    "Venkateshpura": "ವೆಂಕಟೇಶಪುರ",
    "Kadugondanahalli": "ಕಾಡುಗೊಂಡನಹಳ್ಳಿ",
    "Nagawara": "ನಾಗವಾರ",
}


def _with_bilingual(stations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            **st,
            "name_en": st["name"],
            "name_kn": STATION_KN_LABELS.get(st["name"], st["name"]),
        }
        for st in stations
    ]


# Ordered Namma Metro Purple, Green, Yellow, and Pink Line station catalogs
PURPLE_LINE_STATION_META: List[Dict[str, Any]] = _with_bilingual([
    {"name": "Challaghatta", "line": "Purple", "lat": 12.9056, "lon": 77.4545, "interchange": False},
    {"name": "Kengeri", "line": "Purple", "lat": 12.9080, "lon": 77.4765, "interchange": False},
    {"name": "Vijayanagar", "line": "Purple", "lat": 12.9707, "lon": 77.5374, "interchange": False},
    {"name": "Magadi Road", "line": "Purple", "lat": 12.9756, "lon": 77.5553, "interchange": False},
    {"name": "Majestic", "line": "Purple", "lat": 12.9767, "lon": 77.5713, "interchange": True},
    {"name": "Vidhana Soudha", "line": "Purple", "lat": 12.9796, "lon": 77.5906, "interchange": False},
    {"name": "Cubbon Park", "line": "Purple", "lat": 12.9809, "lon": 77.5975, "interchange": False},
    {"name": "MG Road", "line": "Purple", "lat": 12.9756, "lon": 77.6066, "interchange": True},
    {"name": "Trinity", "line": "Purple", "lat": 12.9730, "lon": 77.6170, "interchange": False},
    {"name": "Indiranagar", "line": "Purple", "lat": 12.9784, "lon": 77.6387, "interchange": False},
    {"name": "Baiyappanahalli", "line": "Purple", "lat": 12.9907, "lon": 77.6524, "interchange": False},
    {"name": "KR Pura", "line": "Purple", "lat": 12.9999, "lon": 77.6776, "interchange": False},
    {"name": "Whitefield (Kadugodi)", "line": "Purple", "lat": 12.9956, "lon": 77.7574, "interchange": False},
])

GREEN_LINE_STATION_META: List[Dict[str, Any]] = _with_bilingual([
    {"name": "Nagasandra", "line": "Green", "lat": 13.0480, "lon": 77.5001, "interchange": False},
    {"name": "Peenya Industry", "line": "Green", "lat": 13.0363, "lon": 77.5255, "interchange": False},
    {"name": "Yeshwantpur", "line": "Green", "lat": 13.0233, "lon": 77.5504, "interchange": False},
    {"name": "Malleswaram", "line": "Green", "lat": 12.9906, "lon": 77.5707, "interchange": False},
    {"name": "Majestic", "line": "Green", "lat": 12.9767, "lon": 77.5713, "interchange": True},
    {"name": "Chickpete", "line": "Green", "lat": 12.9702, "lon": 77.5747, "interchange": False},
    {"name": "KR Market", "line": "Green", "lat": 12.9636, "lon": 77.5762, "interchange": False},
    {"name": "National College", "line": "Green", "lat": 12.9506, "lon": 77.5738, "interchange": False},
    {"name": "Lalbagh", "line": "Green", "lat": 12.9464, "lon": 77.5800, "interchange": False},
    {"name": "South End Circle", "line": "Green", "lat": 12.9383, "lon": 77.5801, "interchange": False},
    {"name": "Jayanagar", "line": "Green", "lat": 12.9295, "lon": 77.5801, "interchange": False},
    {"name": "RV Road", "line": "Green", "lat": 12.9214, "lon": 77.5800, "interchange": True},
    {"name": "Banashankari", "line": "Green", "lat": 12.9154, "lon": 77.5736, "interchange": False},
    {"name": "JP Nagar", "line": "Green", "lat": 12.9073, "lon": 77.5731, "interchange": False},
    {"name": "Yelachenahalli", "line": "Green", "lat": 12.8960, "lon": 77.5702, "interchange": False},
    {"name": "Konanakunte Cross", "line": "Green", "lat": 12.8848, "lon": 77.5625, "interchange": False},
    {"name": "Silk Institute", "line": "Green", "lat": 12.8617, "lon": 77.5446, "interchange": False},
])

YELLOW_LINE_STATION_META: List[Dict[str, Any]] = _with_bilingual([
    {"name": "RV Road", "line": "Yellow", "lat": 12.9214, "lon": 77.5800, "interchange": True},
    {"name": "Ragigudda", "line": "Yellow", "lat": 12.9173, "lon": 77.5907, "interchange": False},
    {"name": "Jayadeva Hospital", "line": "Yellow", "lat": 12.9166, "lon": 77.6001, "interchange": True},
    {"name": "BTM Layout", "line": "Yellow", "lat": 12.9166, "lon": 77.6101, "interchange": False},
    {"name": "Central Silk Board", "line": "Yellow", "lat": 12.9177, "lon": 77.6238, "interchange": False},
    {"name": "Bommanahalli", "line": "Yellow", "lat": 12.9016, "lon": 77.6238, "interchange": False},
    {"name": "Hongasandra", "line": "Yellow", "lat": 12.8935, "lon": 77.6285, "interchange": False},
    {"name": "Kudlu Gate", "line": "Yellow", "lat": 12.8856, "lon": 77.6410, "interchange": False},
    {"name": "Singasandra", "line": "Yellow", "lat": 12.8780, "lon": 77.6490, "interchange": False},
    {"name": "Hosa Road", "line": "Yellow", "lat": 12.8690, "lon": 77.6545, "interchange": False},
    {"name": "Beratena Agrahara", "line": "Yellow", "lat": 12.8588, "lon": 77.6615, "interchange": False},
    {"name": "Electronic City", "line": "Yellow", "lat": 12.8452, "lon": 77.6602, "interchange": False},
    {"name": "Infosys Foundation Konappana Agrahara", "line": "Yellow", "lat": 12.8388, "lon": 77.6745, "interchange": False},
    {"name": "Huskur Road", "line": "Yellow", "lat": 12.8280, "lon": 77.6845, "interchange": False},
    {"name": "Hebbagodi", "line": "Yellow", "lat": 12.8195, "lon": 77.6905, "interchange": False},
    {"name": "Bommasandra", "line": "Yellow", "lat": 12.8085, "lon": 77.6960, "interchange": False},
])

PINK_LINE_STATION_META: List[Dict[str, Any]] = _with_bilingual([
    {"name": "Kalena Agrahara", "line": "Pink", "lat": 12.8742, "lon": 77.5960, "interchange": False},
    {"name": "Hulimavu", "line": "Pink", "lat": 12.8810, "lon": 77.5990, "interchange": False},
    {"name": "IIMB", "line": "Pink", "lat": 12.8958, "lon": 77.6022, "interchange": False},
    {"name": "JP Nagar 4th Phase", "line": "Pink", "lat": 12.9055, "lon": 77.6010, "interchange": False},
    {"name": "Jayadeva Hospital", "line": "Pink", "lat": 12.9166, "lon": 77.6001, "interchange": True},
    {"name": "Tavarekere", "line": "Pink", "lat": 12.9278, "lon": 77.6030, "interchange": False},
    {"name": "Dairy Circle", "line": "Pink", "lat": 12.9368, "lon": 77.6035, "interchange": False},
    {"name": "Lakkasandra", "line": "Pink", "lat": 12.9448, "lon": 77.6020, "interchange": False},
    {"name": "Langford Town", "line": "Pink", "lat": 12.9570, "lon": 77.6010, "interchange": False},
    {"name": "National Military Memorial", "line": "Pink", "lat": 12.9665, "lon": 77.6030, "interchange": False},
    {"name": "MG Road", "line": "Pink", "lat": 12.9756, "lon": 77.6066, "interchange": True},
    {"name": "Shivajinagar", "line": "Pink", "lat": 12.9857, "lon": 77.6057, "interchange": False},
    {"name": "Cantonment", "line": "Pink", "lat": 12.9935, "lon": 77.5990, "interchange": False},
    {"name": "Pottery Town", "line": "Pink", "lat": 13.0018, "lon": 77.6075, "interchange": False},
    {"name": "Tannery Road", "line": "Pink", "lat": 13.0098, "lon": 77.6120, "interchange": False},
    {"name": "Venkateshpura", "line": "Pink", "lat": 13.0180, "lon": 77.6155, "interchange": False},
    {"name": "Kadugondanahalli", "line": "Pink", "lat": 13.0285, "lon": 77.6165, "interchange": False},
    {"name": "Nagawara", "line": "Pink", "lat": 13.0445, "lon": 77.6200, "interchange": False},
])

PURPLE_LINE_STATIONS: List[str] = [s["name"] for s in PURPLE_LINE_STATION_META]
GREEN_LINE_STATIONS: List[str] = [s["name"] for s in GREEN_LINE_STATION_META]
YELLOW_LINE_STATIONS: List[str] = [s["name"] for s in YELLOW_LINE_STATION_META]
PINK_LINE_STATIONS: List[str] = [s["name"] for s in PINK_LINE_STATION_META]

METRO_STATIONS: List[Dict[str, Any]] = (
    GREEN_LINE_STATION_META
    + PURPLE_LINE_STATION_META
    + YELLOW_LINE_STATION_META
    + PINK_LINE_STATION_META
)

INTERCHANGE_STATIONS: List[str] = ["Majestic", "RV Road", "Jayadeva Hospital", "MG Road"]

# Map BMTC bus stops in TransitPulse to nearest Green/Purple/Yellow/Pink Line Metro station
STOP_TO_METRO: Dict[str, Optional[Dict[str, Any]]] = {
    "STP_MAJ": {
        "station": "Majestic",
        "lines": ["Purple Line", "Green Line"],
        "primary_line": "Purple & Green Interchange",
    },
    "STP_BSG": {
        "station": "National College",
        "lines": ["Green Line"],
        "primary_line": "Green Line",
    },
    "STP_JYN": {
        "station": "Jayanagar",
        "lines": ["Green Line"],
        "primary_line": "Green Line",
    },
    "STP_BSK": {
        "station": "Banashankari",
        "lines": ["Green Line"],
        "primary_line": "Green Line",
    },
    "STP_IND": {
        "station": "Indiranagar",
        "lines": ["Purple Line"],
        "primary_line": "Purple Line",
    },
    "STP_YPR": {
        "station": "Yeshwantpur",
        "lines": ["Green Line"],
        "primary_line": "Green Line",
    },
    "STP_VJN": {
        "station": "Vijayanagar",
        "lines": ["Purple Line"],
        "primary_line": "Purple Line",
    },
    "STP_KNG": {
        "station": "Kengeri",
        "lines": ["Purple Line"],
        "primary_line": "Purple Line",
    },
    "STP_MGR": {
        "station": "MG Road",
        "lines": ["Purple Line", "Pink Line"],
        "primary_line": "Purple & Pink Interchange",
    },
    "STP_SHV": {
        "station": "Shivajinagar",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_SHV_BUS": {
        "station": "Shivajinagar",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_KRP": {
        "station": "KR Pura",
        "lines": ["Purple Line"],
        "primary_line": "Purple Line",
    },
    "STP_WFD": {
        "station": "Whitefield (Kadugodi)",
        "lines": ["Purple Line"],
        "primary_line": "Purple Line",
    },
    # Yellow Line corridor stops
    "STP_RVR": {
        "station": "RV Road",
        "lines": ["Yellow Line", "Green Line"],
        "primary_line": "Yellow & Green Interchange",
    },
    "STP_RGD": {
        "station": "Ragigudda",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_BTM": {
        "station": "BTM Layout",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_UDP": {
        "station": "BTM Layout",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_SLK": {
        "station": "Central Silk Board",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_SLK_JNC": {
        "station": "Central Silk Board",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_RPN": {
        "station": "Bommanahalli",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_BMH": {
        "station": "Bommanahalli",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_GRV": {
        "station": "Hongasandra",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_HGS": {
        "station": "Hongasandra",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_KDL": {
        "station": "Kudlu Gate",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_SNG": {
        "station": "Singasandra",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_HSR": {
        "station": "Hosa Road",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_BRT": {
        "station": "Beratena Agrahara",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_KNP": {
        "station": "Infosys Foundation Konappana Agrahara",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_ECY": {
        "station": "Electronic City",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_EC1": {
        "station": "Electronic City",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_EC2": {
        "station": "Infosys Foundation Konappana Agrahara",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_HSK": {
        "station": "Huskur Road",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_HBG": {
        "station": "Hebbagodi",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    "STP_BMD": {
        "station": "Bommasandra",
        "lines": ["Yellow Line"],
        "primary_line": "Yellow Line",
    },
    # Pink Line corridor stops
    "STP_KLN": {
        "station": "Kalena Agrahara",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_GTG": {
        "station": "Kalena Agrahara",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_HLM": {
        "station": "Hulimavu",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_ARK": {
        "station": "Hulimavu",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_IMB": {
        "station": "IIMB",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_BLK": {
        "station": "IIMB",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_JPN4": {
        "station": "JP Nagar 4th Phase",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_JYD": {
        "station": "Jayadeva Hospital",
        "lines": ["Pink Line", "Yellow Line"],
        "primary_line": "Pink & Yellow Interchange",
    },
    "STP_TVR": {
        "station": "Tavarekere",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_DRY": {
        "station": "Dairy Circle",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_WLS": {
        "station": "Lakkasandra",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_LKS": {
        "station": "Lakkasandra",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_LNG": {
        "station": "Langford Town",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_RCH": {
        "station": "National Military Memorial",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_CNT": {
        "station": "Cantonment",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_PTT": {
        "station": "Pottery Town",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_TNR": {
        "station": "Tannery Road",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_VNK": {
        "station": "Venkateshpura",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_KDG": {
        "station": "Kadugondanahalli",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    "STP_NGW": {
        "station": "Nagawara",
        "lines": ["Pink Line"],
        "primary_line": "Pink Line",
    },
    # Non-metro BMTC stops
    "STP_KRM": None,
    "STP_MRT": None,
    "STP_HBL": None,
}

_LINE_STATIONS: Dict[str, List[str]] = {
    "Green Line": GREEN_LINE_STATIONS,
    "Purple Line": PURPLE_LINE_STATIONS,
    "Yellow Line": YELLOW_LINE_STATIONS,
    "Pink Line": PINK_LINE_STATIONS,
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(a))


def find_nearest_metro_station(lat: float, lon: float, max_km: float = 2.5) -> Optional[Dict[str, Any]]:
    """Find nearest Green/Purple/Yellow/Pink Metro station within max_km of a coordinate."""
    best: Optional[Dict[str, Any]] = None
    best_dist = float("inf")
    for st in METRO_STATIONS:
        d = _haversine_km(lat, lon, float(st["lat"]), float(st["lon"]))
        if d < best_dist:
            best_dist = d
            best = {**st, "distance_km": round(d, 2)}
    if best and best_dist <= max_km:
        return best
    return None


def _resolve_station_meta(stop_or_station: str) -> Optional[Dict[str, Any]]:
    """Resolve either a BMTC stop_id (STP_*) or direct Metro station name."""
    if stop_or_station in STOP_TO_METRO:
        return STOP_TO_METRO[stop_or_station]
    alias_map = {
        "Malleswaram (Mantri Square)": "Malleswaram",
        "Mantri Square Sampige Road": "Malleswaram",
        "Yeshwanthpur": "Yeshwantpur",
        "Jaya Prakash Nagar": "JP Nagar",
        "Rashtreeya Vidyalaya Road": "RV Road",
    }
    canonical = alias_map.get(stop_or_station, stop_or_station)
    matches: List[str] = [ln for ln, st_list in _LINE_STATIONS.items() if canonical in st_list]
    if matches:
        if len(matches) > 1:
            primary = " & ".join(ln.replace(" Line", "") for ln in matches) + " Interchange"
        else:
            primary = matches[0]
        return {
            "station": canonical,
            "lines": matches,
            "primary_line": primary,
        }
    return None


def get_scoped_metro_stations(
    from_station: Optional[str] = None,
    line: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Return unique Metro stations strictly scoped to:
      - `line` (Green / Purple / Yellow / Pink) when actively selected, OR
      - the line(s) serving `from_station` (single line unless `from_station` is an interchange).
    """
    by_name: Dict[str, Dict[str, Any]] = {}
    for st in METRO_STATIONS:
        name = st["name"]
        ln = f"{st['line']} Line"
        if name not in by_name:
            by_name[name] = {
                "name": name,
                "name_en": st["name_en"],
                "name_kn": st["name_kn"],
                "lat": st["lat"],
                "lon": st["lon"],
                "lines": [ln],
                "interchange": bool(st["interchange"]),
            }
        else:
            if ln not in by_name[name]["lines"]:
                by_name[name]["lines"].append(ln)
            if st["interchange"]:
                by_name[name]["interchange"] = True

    all_unique = list(by_name.values())
    if line:
        norm = line.strip().lower().replace(" line", "")
        target_line = {
            "green": "Green Line",
            "purple": "Purple Line",
            "yellow": "Yellow Line",
            "pink": "Pink Line",
        }.get(norm)
        if target_line:
            return [s for s in all_unique if target_line in s["lines"]]

    if from_station:
        meta = _resolve_station_meta(from_station)
        if meta:
            allowed_lines = set(meta["lines"])
            return [
                s
                for s in all_unique
                if s["name"] != meta["station"] and any(ln in allowed_lines for ln in s["lines"])
            ]

    return all_unique


def get_metro_catalog(
    from_station: Optional[str] = None,
    line: Optional[str] = None,
) -> Dict[str, Any]:
    """Return Green, Purple, Yellow, and Pink Line catalogs, interchanges, and optional scoped list."""
    payload: Dict[str, Any] = {
        "green_line": GREEN_LINE_STATION_META,
        "purple_line": PURPLE_LINE_STATION_META,
        "yellow_line": YELLOW_LINE_STATION_META,
        "pink_line": PINK_LINE_STATION_META,
        "interchanges": INTERCHANGE_STATIONS,
        "stop_mapping": STOP_TO_METRO,
    }
    if from_station or line:
        payload["scoped_stations"] = get_scoped_metro_stations(from_station=from_station, line=line)
    return payload


def calculate_bmrcl_fare(station_count: int) -> int:
    """Compute realistic BMRCL metro fare (₹10–₹60) from station hop count."""
    if station_count <= 2:
        return 10
    if station_count <= 4:
        return 20
    if station_count <= 7:
        return 30
    if station_count <= 10:
        return 40
    if station_count <= 14:
        return 50
    return 60


def _line_color_meta(line_name: str) -> Dict[str, str]:
    low = line_name.lower()
    if "purple" in low:
        return {"name": "Purple Line", "short": "Purple", "hex": "#7c3aed"}
    if "yellow" in low:
        return {"name": "Yellow Line", "short": "Yellow", "hex": "#eab308"}
    if "pink" in low:
        return {"name": "Pink Line", "short": "Pink", "hex": "#ec4899"}
    return {"name": "Green Line", "short": "Green", "hex": "#16a34a"}


def _shortest_metro_path(board_station: str, exit_station: str) -> Optional[Dict[str, Any]]:
    """Find minimum-transfer, minimum-hop path across Green, Purple, Yellow, and Pink lines."""
    station_lines: Dict[str, List[str]] = {}
    adj: Dict[Tuple[str, str], List[Tuple[Tuple[int, int], Tuple[str, str]]]] = {}

    for line_name, stations in _LINE_STATIONS.items():
        for idx, st in enumerate(stations):
            station_lines.setdefault(st, [])
            if line_name not in station_lines[st]:
                station_lines[st].append(line_name)
            node = (st, line_name)
            adj.setdefault(node, [])
            if idx > 0:
                adj[node].append(((0, 1), (stations[idx - 1], line_name)))
            if idx < len(stations) - 1:
                adj[node].append(((0, 1), (stations[idx + 1], line_name)))

    for st, lines in station_lines.items():
        if len(lines) > 1:
            for l1 in lines:
                for l2 in lines:
                    if l1 != l2:
                        adj[(st, l1)].append(((1, 0), (st, l2)))

    start_lines = station_lines.get(board_station)
    if not start_lines or exit_station not in station_lines:
        return None

    dist: Dict[Tuple[str, str], Tuple[int, int]] = {}
    prev: Dict[Tuple[str, str], Optional[Tuple[str, str]]] = {}
    pq: List[Tuple[int, int, str, str]] = []

    for ln in start_lines:
        node = (board_station, ln)
        dist[node] = (0, 0)
        prev[node] = None
        heapq.heappush(pq, (0, 0, board_station, ln))

    best_end: Optional[Tuple[str, str]] = None
    while pq:
        tr, hp, st, ln = heapq.heappop(pq)
        node = (st, ln)
        if (tr, hp) > dist.get(node, (999, 999)):
            continue
        if st == exit_station:
            best_end = node
            break
        for (d_tr, d_hp), nxt in adj.get(node, []):
            cand = (tr + d_tr, hp + d_hp)
            if cand < dist.get(nxt, (999, 999)):
                dist[nxt] = cand
                prev[nxt] = node
                heapq.heappush(pq, (cand[0], cand[1], nxt[0], nxt[1]))

    if not best_end:
        return None

    raw_nodes: List[Tuple[str, str]] = []
    cur: Optional[Tuple[str, str]] = best_end
    while cur is not None:
        raw_nodes.append(cur)
        cur = prev.get(cur)
    raw_nodes.reverse()

    station_list: List[str] = []
    interchanges_used: List[str] = []
    lines_used: List[str] = []
    for st, ln in raw_nodes:
        if not lines_used or lines_used[-1] != ln:
            lines_used.append(ln)
            if station_list and st == station_list[-1] and st not in interchanges_used:
                interchanges_used.append(st)
        if not station_list or station_list[-1] != st:
            station_list.append(st)

    hops = max(1, len(station_list) - 1)
    board_line = lines_used[0]
    exit_line = lines_used[-1]
    needs_interchange = len(interchanges_used) > 0
    interchange_station = interchanges_used[0] if interchanges_used else None

    if not needs_interchange:
        line_summary = board_line
    elif len(interchanges_used) == 1:
        short_board = board_line.replace(" Line", "")
        short_exit = exit_line.replace(" Line", "")
        line_summary = f"{short_board} → {short_exit} via {interchange_station}"
    else:
        line_summary = " → ".join(ln.replace(" Line", "") for ln in lines_used)

    return {
        "board_station": board_station,
        "board_line": board_line,
        "exit_station": exit_station,
        "exit_line": exit_line,
        "interchange": interchange_station,
        "interchanges": interchanges_used,
        "needs_interchange": needs_interchange,
        "line_summary": line_summary,
        "stations": station_list,
        "hops": hops,
        "transfers": len(interchanges_used),
    }


def _compute_metro_trip(origin_stop_id: str, dest_stop_id: str) -> Optional[Dict[str, Any]]:
    orig_meta = _resolve_station_meta(origin_stop_id)
    dest_meta = _resolve_station_meta(dest_stop_id)
    if not orig_meta or not dest_meta:
        return None

    board_station = orig_meta["station"]
    exit_station = dest_meta["station"]
    if board_station == exit_station:
        return None

    path = _shortest_metro_path(board_station, exit_station)
    if not path:
        return None

    hops = path["hops"]
    eta_mins = max(3, int(round(hops * 2.5 + path["transfers"] * 4.0)))
    fare = calculate_bmrcl_fare(hops)
    b_color = _line_color_meta(path["board_line"])
    e_color = _line_color_meta(path["exit_line"])

    # Keep historical Purple hex (#9333ea) on board/exit color meta where applicable
    b_hex = "#9333ea" if path["board_line"] == "Purple Line" else b_color["hex"]
    e_hex = "#9333ea" if path["exit_line"] == "Purple Line" else e_color["hex"]

    return {
        "board_station": path["board_station"],
        "board_line": path["board_line"],
        "board_line_color": b_hex,
        "exit_station": path["exit_station"],
        "exit_line": path["exit_line"],
        "exit_line_color": e_hex,
        "interchange": path["interchange"],
        "interchanges": path["interchanges"],
        "needs_interchange": path["needs_interchange"],
        "line_summary": path["line_summary"],
        "stations": path["stations"],
        "station_count": hops,
        "eta_mins": eta_mins,
        "fare": fare,
    }


def _extract_bus_stops(bus: Dict[str, Any], routes_by_id: Dict[str, Dict[str, Any]]) -> List[str]:
    stops: List[str] = []
    for key in ("stops", "expected_route_stops", "stops_json"):
        raw = bus.get(key)
        if isinstance(raw, str) and raw:
            try:
                raw = json.loads(raw)
            except Exception:
                raw = None
        if isinstance(raw, list):
            for s in raw:
                if s and s not in stops:
                    stops.append(s)

    rt = routes_by_id.get(bus.get("assigned_route_id") or "")
    if rt:
        rt_stops = rt.get("ordered_stop_ids") or []
        if isinstance(rt_stops, str):
            try:
                rt_stops = json.loads(rt_stops)
            except Exception:
                rt_stops = []
        for s in rt_stops:
            if s and s not in stops:
                stops.append(s)

    curr = bus.get("current_stop_id")
    if curr and curr not in stops:
        stops.append(curr)
    return stops


def get_metro_alternative(
    origin_stop_id: str,
    dest_stop_id: str,
    buses: List[Dict[str, Any]],
    routes: List[Dict[str, Any]],
    waiting_count_on_corridor: int = 0,
    include_even_if_uncrowded: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Return a Namma Metro Green/Purple/Yellow/Pink Line alternative when:
      1) Both origin and destination map to Metro stations, AND
      2) Direct corridor buses are crowded (avg occupancy >= 70% OR avg free seats <= 18)
         OR >= 2 passengers are waiting on that corridor (unless include_even_if_uncrowded=True).
    """
    trip = _compute_metro_trip(origin_stop_id, dest_stop_id)
    if not trip:
        return None

    routes_by_id = {r["route_id"]: r for r in (routes or [])}

    direct_buses: List[Dict[str, Any]] = []
    origin_buses: List[Dict[str, Any]] = []
    for b in buses or []:
        if b.get("comm_status") == "FAILED":
            continue
        b_stops = _extract_bus_stops(b, routes_by_id)
        if origin_stop_id in b_stops and dest_stop_id in b_stops:
            direct_buses.append(b)
        elif origin_stop_id in b_stops:
            origin_buses.append(b)

    corridor_buses = direct_buses if direct_buses else origin_buses

    is_crowded = False
    crowd_reason = ""
    if corridor_buses:
        occ_ratios = []
        free_list = []
        for b in corridor_buses:
            cap = max(1, int(b.get("capacity") or 60))
            occ = max(0, int(b.get("sensor_occupancy") or 0))
            occ_ratios.append(occ / cap)
            free_list.append(max(0, cap - occ))
        avg_occ = sum(occ_ratios) / len(occ_ratios)
        avg_free = sum(free_list) / len(free_list)
        if avg_occ >= 0.70 or avg_free <= 18.0:
            is_crowded = True
            crowd_reason = f"Corridor buses at {int(round(avg_occ * 100))}% occupancy"

    if not is_crowded and int(waiting_count_on_corridor or 0) >= 2:
        is_crowded = True
        crowd_reason = f"{int(waiting_count_on_corridor)} riders waiting on this corridor"

    if not is_crowded and not include_even_if_uncrowded:
        return None

    return {
        **trip,
        "crowded": is_crowded,
        "crowd_reason": crowd_reason or "Metro route comparison",
    }


def get_metro_alternative_from_db(
    origin_stop_id: str,
    dest_stop_id: str,
    db_path: str = DEFAULT_DB_PATH,
    include_even_if_uncrowded: bool = False,
) -> Optional[Dict[str, Any]]:
    """Query live buses, routes, and corridor queue count from SQLite and evaluate Metro fallback."""
    if not _resolve_station_meta(origin_stop_id) or not _resolve_station_meta(dest_stop_id):
        return None

    conn = get_connection(db_path)
    try:
        routes = [dict(r) for r in conn.execute("SELECT * FROM routes;").fetchall()]
        buses = [dict(b) for b in conn.execute("SELECT * FROM buses;").fetchall()]
        cnt_row = conn.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM passenger_requests
            WHERE origin_stop_id = ? AND dest_stop_id = ?
              AND status IN ('WAITING', 'DISPATCHED', 'ARRIVED');
            """,
            (origin_stop_id, dest_stop_id),
        ).fetchone()
        waiting_cnt = int(cnt_row["cnt"]) if cnt_row else 0
    finally:
        conn.close()

    return get_metro_alternative(
        origin_stop_id=origin_stop_id,
        dest_stop_id=dest_stop_id,
        buses=buses,
        routes=routes,
        waiting_count_on_corridor=waiting_cnt,
        include_even_if_uncrowded=include_even_if_uncrowded,
    )
