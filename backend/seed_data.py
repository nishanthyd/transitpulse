from __future__ import annotations

import json
from typing import Dict, List, Tuple

from database import DEFAULT_DB_PATH, get_connection


STOPS_SEED: List[Tuple[str, str, str, float, float, float, float, int, float, str]] = [
    ("STP_BSG", "Basavanagudi", "South Bengaluru", 12.9406, 77.5738, 220.0, 310.0, 0, 0.0, "ONLINE"),
    ("STP_JYN", "Jayanagar 4th Block", "South Bengaluru", 12.9295, 77.5838, 300.0, 390.0, 0, 0.0, "ONLINE"),
    ("STP_BSK", "Banashankari", "South-West Bengaluru", 12.9255, 77.5468, 120.0, 440.0, 0, 0.0, "ONLINE"),
    ("STP_SLK", "Silk Board", "South-East ORR", 12.9177, 77.6238, 490.0, 460.0, 0, 0.0, "ONLINE"),
    ("STP_KRM", "Koramangala", "South-East Bengaluru", 12.9352, 77.6245, 480.0, 330.0, 0, 0.0, "ONLINE"),
    ("STP_MAJ", "Majestic", "Central Bengaluru", 12.9767, 77.5713, 180.0, 120.0, 0, 0.0, "ONLINE"),
    ("STP_IND", "Indiranagar", "East Bengaluru", 12.9784, 77.6408, 560.0, 140.0, 0, 0.0, "ONLINE"),
    ("STP_MRT", "Marathahalli", "East ORR", 12.9592, 77.6974, 760.0, 250.0, 0, 0.0, "ONLINE"),
    ("STP_YPR", "Yeshwantpur TTMC", "North-West Bengaluru", 13.0233, 77.5504, 150.0, 60.0, 0, 0.0, "ONLINE"),
    ("STP_HBL", "Hebbal", "North Bengaluru", 13.0358, 77.5970, 340.0, 55.0, 0, 0.0, "ONLINE"),
    ("STP_MGR", "MG Road", "Central Bengaluru", 12.9756, 77.6066, 350.0, 175.0, 0, 0.0, "ONLINE"),
    ("STP_SHV", "Shivajinagar", "Central Bengaluru", 12.9857, 77.6057, 395.0, 110.0, 0, 0.0, "ONLINE"),
    ("STP_VJN", "Vijayanagar", "West Bengaluru", 12.9707, 77.5374, 75.0, 200.0, 0, 0.0, "ONLINE"),
    ("STP_KNG", "Kengeri TTMC", "South-West Bengaluru", 12.9080, 77.4765, 65.0, 355.0, 0, 0.0, "ONLINE"),
    ("STP_KRP", "KR Puram", "East Bengaluru", 12.9999, 77.6776, 685.0, 105.0, 0, 0.0, "ONLINE"),
    ("STP_WFD", "Whitefield ITPL", "Far East Bengaluru", 12.9852, 77.7365, 825.0, 165.0, 0, 0.0, "ONLINE"),
    ("STP_ECY", "Electronic City", "South-East Bengaluru", 12.8452, 77.6602, 665.0, 440.0, 0, 0.0, "ONLINE"),
    # Yellow Line Corridor Feeder Stops (20 stops)
    ("STP_RVR", "RV Road Metro", "Yellow Corridor", 12.9214, 77.5800, 295.0, 415.0, 0, 0.0, "ONLINE"),
    ("STP_RGD", "Ragigudda Temple", "Yellow Corridor", 12.9173, 77.5907, 335.0, 410.0, 0, 0.0, "ONLINE"),
    ("STP_BTM", "BTM Layout 2nd Stage", "Yellow Corridor", 12.9166, 77.6101, 435.0, 430.0, 0, 0.0, "ONLINE"),
    ("STP_UDP", "Udupi Garden", "Yellow Corridor", 12.9168, 77.6155, 465.0, 440.0, 0, 0.0, "ONLINE"),
    ("STP_SLK_JNC", "Central Silk Board Junction", "Yellow Corridor", 12.9177, 77.6248, 515.0, 445.0, 0, 0.0, "ONLINE"),
    ("STP_RPN", "Roopena Agrahara", "Yellow Corridor", 12.9095, 77.6245, 520.0, 458.0, 0, 0.0, "ONLINE"),
    ("STP_BMH", "Bommanahalli", "Yellow Corridor", 12.9016, 77.6238, 525.0, 472.0, 0, 0.0, "ONLINE"),
    ("STP_GRV", "Garvebhavipalya", "Yellow Corridor", 12.8975, 77.6305, 545.0, 482.0, 0, 0.0, "ONLINE"),
    ("STP_HGS", "Hongasandra", "Yellow Corridor", 12.8935, 77.6285, 555.0, 462.0, 0, 0.0, "ONLINE"),
    ("STP_KDL", "Kudlu Gate", "Yellow Corridor", 12.8856, 77.6410, 575.0, 475.0, 0, 0.0, "ONLINE"),
    ("STP_SNG", "Singasandra", "Yellow Corridor", 12.8780, 77.6490, 595.0, 485.0, 0, 0.0, "ONLINE"),
    ("STP_HSR", "Hosa Road Junction", "Yellow Corridor", 12.8690, 77.6545, 612.0, 468.0, 0, 0.0, "ONLINE"),
    ("STP_BRT", "Beratena Agrahara", "Yellow Corridor", 12.8588, 77.6615, 630.0, 482.0, 0, 0.0, "ONLINE"),
    ("STP_KNP", "Konappana Agrahara", "Yellow Corridor", 12.8485, 77.6650, 648.0, 486.0, 0, 0.0, "ONLINE"),
    ("STP_EC1", "Electronic City Phase 1", "Yellow Corridor", 12.8452, 77.6602, 665.0, 456.0, 0, 0.0, "ONLINE"),
    ("STP_EC2", "Electronic City Phase 2", "Yellow Corridor", 12.8388, 77.6780, 718.0, 468.0, 0, 0.0, "ONLINE"),
    ("STP_HSK", "Huskur Gate", "Yellow Corridor", 12.8280, 77.6845, 745.0, 482.0, 0, 0.0, "ONLINE"),
    ("STP_HBG", "Hebbagodi", "Yellow Corridor", 12.8195, 77.6905, 772.0, 472.0, 0, 0.0, "ONLINE"),
    ("STP_BMD", "Bommasandra Industrial Area", "Yellow Corridor", 12.8085, 77.6960, 805.0, 482.0, 0, 0.0, "ONLINE"),
    # Pink Line Corridor Feeder Stops (22 stops; Jayadeva Hospital & MG Road shared)
    ("STP_KLN", "Kalena Agrahara", "Pink Corridor", 12.8742, 77.5960, 360.0, 486.0, 0, 0.0, "ONLINE"),
    ("STP_GTG", "Gottigere", "Pink Corridor", 12.8645, 77.5895, 325.0, 486.0, 0, 0.0, "ONLINE"),
    ("STP_HLM", "Hulimavu Gate", "Pink Corridor", 12.8810, 77.5990, 365.0, 462.0, 0, 0.0, "ONLINE"),
    ("STP_ARK", "Arekere Gate", "Pink Corridor", 12.8885, 77.6005, 370.0, 446.0, 0, 0.0, "ONLINE"),
    ("STP_IMB", "IIMB Bannerghatta Road", "Pink Corridor", 12.8958, 77.6022, 375.0, 430.0, 0, 0.0, "ONLINE"),
    ("STP_BLK", "Bilekahalli", "Pink Corridor", 12.9005, 77.6045, 405.0, 420.0, 0, 0.0, "ONLINE"),
    ("STP_JPN4", "JP Nagar 4th Phase", "Pink Corridor", 12.9055, 77.6010, 378.0, 405.0, 0, 0.0, "ONLINE"),
    ("STP_JYD", "Jayadeva Hospital", "Pink Corridor", 12.9166, 77.6001, 385.0, 382.0, 0, 0.0, "ONLINE"),
    ("STP_TVR", "Tavarekere", "Pink Corridor", 12.9278, 77.6030, 386.0, 358.0, 0, 0.0, "ONLINE"),
    ("STP_DRY", "Dairy Circle", "Pink Corridor", 12.9368, 77.6035, 388.0, 332.0, 0, 0.0, "ONLINE"),
    ("STP_WLS", "Wilson Garden", "Pink Corridor", 12.9465, 77.5980, 365.0, 305.0, 0, 0.0, "ONLINE"),
    ("STP_LKS", "Lakkasandra", "Pink Corridor", 12.9448, 77.6020, 390.0, 286.0, 0, 0.0, "ONLINE"),
    ("STP_LNG", "Langford Town", "Pink Corridor", 12.9570, 77.6010, 375.0, 255.0, 0, 0.0, "ONLINE"),
    ("STP_RCH", "Richmond Circle", "Pink Corridor", 12.9665, 77.5985, 358.0, 215.0, 0, 0.0, "ONLINE"),
    ("STP_SHV_BUS", "Shivajinagar Bus Station", "Pink Corridor", 12.9857, 77.6047, 422.0, 130.0, 0, 0.0, "ONLINE"),
    ("STP_CNT", "Bangalore Cantonment", "Pink Corridor", 12.9935, 77.5990, 405.0, 92.0, 0, 0.0, "ONLINE"),
    ("STP_PTT", "Pottery Town", "Pink Corridor", 13.0018, 77.6075, 425.0, 82.0, 0, 0.0, "ONLINE"),
    ("STP_TNR", "Tannery Road", "Pink Corridor", 13.0098, 77.6120, 448.0, 72.0, 0, 0.0, "ONLINE"),
    ("STP_VNK", "Venkateshpura", "Pink Corridor", 13.0180, 77.6155, 462.0, 64.0, 0, 0.0, "ONLINE"),
    ("STP_KDG", "Kadugondanahalli", "Pink Corridor", 13.0285, 77.6165, 478.0, 54.0, 0, 0.0, "ONLINE"),
    ("STP_NGW", "Nagawara Junction", "Pink Corridor", 13.0445, 77.6200, 495.0, 46.0, 0, 0.0, "ONLINE"),
]

ROUTES_SEED: List[Tuple[str, str, str, List[str], int, int, float]] = [
    (
        "RT_201R",
        "201-R",
        "Banashankari – Jayanagar – Koramangala – Indiranagar",
        ["STP_BSK", "STP_JYN", "STP_KRM", "STP_IND"],
        5,
        5,
        24.0,
    ),
    (
        "RT_500D",
        "500-D",
        "Silk Board – Koramangala – Indiranagar – Marathahalli",
        ["STP_SLK", "STP_KRM", "STP_IND", "STP_MRT"],
        3,
        3,
        68.5,
    ),
    (
        "RT_335E",
        "335-E",
        "Majestic – Basavanagudi – Indiranagar – Marathahalli",
        ["STP_MAJ", "STP_BSG", "STP_IND", "STP_MRT"],
        2,
        2,
        52.0,
    ),
    (
        "RT_V500C",
        "V-500C",
        "Banashankari – Basavanagudi – Silk Board – Marathahalli",
        ["STP_BSK", "STP_BSG", "STP_SLK", "STP_MRT"],
        2,
        2,
        57.0,
    ),
    (
        "RT_210N",
        "210-N",
        "Kengeri – Vijayanagar – Majestic – Shivajinagar",
        ["STP_KNG", "STP_VJN", "STP_MAJ", "STP_SHV"],
        2,
        2,
        46.0,
    ),
    (
        "RT_600F",
        "600-F",
        "Banashankari – Silk Board – Electronic City",
        ["STP_BSK", "STP_SLK", "STP_ECY"],
        1,
        1,
        62.0,
    ),
    (
        "RT_G4",
        "G-4",
        "MG Road – Basavanagudi – Jayanagar – Banashankari",
        ["STP_MGR", "STP_BSG", "STP_JYN", "STP_BSK"],
        1,
        1,
        41.0,
    ),
    (
        "RT_KIA9",
        "KIA-9",
        "Majestic – Hebbal – KR Puram – Whitefield ITPL",
        ["STP_MAJ", "STP_HBL", "STP_KRP", "STP_WFD"],
        2,
        2,
        54.0,
    ),
    (
        "RT_401K",
        "401-K",
        "Kengeri – Vijayanagar – Yeshwantpur – Hebbal",
        ["STP_KNG", "STP_VJN", "STP_YPR", "STP_HBL"],
        1,
        1,
        43.0,
    ),
    (
        "RT_MF5",
        "MF-5",
        "Indiranagar – KR Puram – Marathahalli – Whitefield ITPL",
        ["STP_IND", "STP_KRP", "STP_MRT", "STP_WFD"],
        1,
        1,
        58.0,
    ),
    (
        "RT_356CW",
        "356CW",
        "Banashankari – RV Road – Jayadeva – Silk Board – Electronic City – Bommasandra",
        ["STP_BSK", "STP_RVR", "STP_RGD", "STP_JYD", "STP_BTM", "STP_SLK_JNC", "STP_RPN", "STP_BMH", "STP_GRV", "STP_HGS", "STP_KDL", "STP_SNG", "STP_HSR", "STP_BRT", "STP_KNP", "STP_EC1", "STP_EC2", "STP_HSK", "STP_HBG", "STP_BMD"],
        2,
        2,
        56.0,
    ),
    (
        "RT_365",
        "365",
        "Majestic – Richmond Circle – Langford Town – Dairy Circle – Jayadeva – Gottigere",
        ["STP_MAJ", "STP_RCH", "STP_LNG", "STP_WLS", "STP_LKS", "STP_DRY", "STP_TVR", "STP_JYD", "STP_JPN4", "STP_BLK", "STP_IMB", "STP_ARK", "STP_HLM", "STP_KLN", "STP_GTG"],
        2,
        2,
        49.0,
    ),
    (
        "RT_366",
        "366",
        "Shivajinagar – MG Road – Richmond Circle – Dairy Circle – Jayadeva – Gottigere",
        ["STP_SHV_BUS", "STP_MGR", "STP_RCH", "STP_LNG", "STP_DRY", "STP_JYD", "STP_IMB", "STP_HLM", "STP_KLN", "STP_GTG"],
        1,
        1,
        44.0,
    ),
    (
        "RT_500CA",
        "500CA",
        "Hebbal – Nagawara – KR Puram – Marathahalli – Central Silk Board – Udupi Garden – RV Road",
        ["STP_HBL", "STP_NGW", "STP_KRP", "STP_MRT", "STP_SLK", "STP_SLK_JNC", "STP_UDP", "STP_BTM", "STP_JYD", "STP_RVR"],
        2,
        2,
        64.0,
    ),
    (
        "RT_G3",
        "G-3",
        "MG Road – Richmond Circle – Langford Town – Koramangala – Silk Board – Electronic City",
        ["STP_MGR", "STP_RCH", "STP_LNG", "STP_KRM", "STP_SLK", "STP_SLK_JNC", "STP_BRT", "STP_KNP", "STP_EC1", "STP_EC2"],
        1,
        1,
        53.0,
    ),
    (
        "RT_290E",
        "290E",
        "Shivajinagar – Cantonment – Pottery Town – Tannery Road – Venkateshpura – Nagawara – Hebbal",
        ["STP_SHV_BUS", "STP_SHV", "STP_CNT", "STP_PTT", "STP_TNR", "STP_VNK", "STP_KDG", "STP_NGW", "STP_HBL"],
        2,
        2,
        45.0,
    ),
    (
        "RT_MF12",
        "MF-12",
        "RV Road – Jayadeva – Udupi Garden – Silk Board – Bommanahalli – Hosa Road – Electronic City",
        ["STP_RVR", "STP_RGD", "STP_JYD", "STP_BTM", "STP_UDP", "STP_SLK_JNC", "STP_RPN", "STP_BMH", "STP_HGS", "STP_KDL", "STP_SNG", "STP_HSR", "STP_ECY", "STP_EC1"],
        2,
        2,
        51.0,
    ),
    (
        "RT_342F",
        "342F",
        "Koramangala – Tavarekere – Dairy Circle – Jayadeva – Bilekahalli – Banashankari",
        ["STP_KRM", "STP_TVR", "STP_DRY", "STP_JYD", "STP_BLK", "STP_JPN4", "STP_BSK", "STP_RVR"],
        2,
        2,
        47.0,
    ),
]

# 34 buses across 18 BMTC corridors (keeping BUS_101..BUS_132 intact and adding BUS_133..BUS_134)
BUSES_SEED = [
    # RT_201R (5 under-loaded donor buses)
    ("BUS_101", "KA-01-F-101", "RT_201R", 60, "STP_BSK", "STP_JYN", 0.35, "FORWARD", 18, 18, ["STP_BSK"], ["STP_JYN", "STP_KRM", "STP_IND"], None, "IN_TRANSIT"),
    ("BUS_102", "KA-01-F-102", "RT_201R", 60, "STP_JYN", "STP_KRM", 0.60, "FORWARD", 20, 20, ["STP_BSK", "STP_JYN"], ["STP_KRM", "STP_IND"], None, "IN_TRANSIT"),
    ("BUS_103", "KA-01-F-103", "RT_201R", 60, "STP_KRM", "STP_IND", 0.00, "FORWARD", 21, 21, ["STP_BSK", "STP_JYN", "STP_KRM"], ["STP_IND"], None, "AT_STOP"),
    ("BUS_104", "KA-01-F-104", "RT_201R", 60, "STP_IND", "STP_KRM", 0.45, "REVERSE", 19, 19, ["STP_IND"], ["STP_KRM", "STP_JYN", "STP_BSK"], None, "IN_TRANSIT"),
    ("BUS_105", "KA-01-F-105", "RT_201R", 60, "STP_KRM", "STP_JYN", 0.25, "REVERSE", 22, 22, ["STP_IND", "STP_KRM"], ["STP_JYN", "STP_BSK"], None, "IN_TRANSIT"),
    # RT_500D (3 busy buses)
    ("BUS_106", "KA-01-F-106", "RT_500D", 60, "STP_SLK", "STP_KRM", 0.00, "FORWARD", 52, 52, ["STP_SLK"], ["STP_KRM", "STP_IND", "STP_MRT"], None, "AT_STOP"),
    ("BUS_107", "KA-01-F-107", "RT_500D", 60, "STP_KRM", "STP_IND", 0.55, "FORWARD", 55, 55, ["STP_SLK", "STP_KRM"], ["STP_IND", "STP_MRT"], None, "IN_TRANSIT"),
    ("BUS_108", "KA-01-F-108", "RT_500D", 60, "STP_IND", "STP_MRT", 0.70, "REVERSE", 54, 54, ["STP_MRT", "STP_IND"], ["STP_KRM", "STP_SLK"], None, "IN_TRANSIT"),
    # RT_335E (2 buses)
    ("BUS_109", "KA-01-F-109", "RT_335E", 60, "STP_MAJ", "STP_BSG", 0.40, "FORWARD", 46, 46, ["STP_MAJ"], ["STP_BSG", "STP_IND", "STP_MRT"], None, "IN_TRANSIT"),
    ("BUS_110", "KA-01-F-110", "RT_335E", 60, "STP_IND", "STP_MRT", 0.30, "FORWARD", 44, 44, ["STP_MAJ", "STP_BSG", "STP_IND"], ["STP_MRT"], None, "IN_TRANSIT"),
    # RT_V500C (2 buses)
    ("BUS_111", "KA-01-F-111", "RT_V500C", 60, "STP_BSK", "STP_BSG", 0.50, "FORWARD", 47, 47, ["STP_BSK"], ["STP_BSG", "STP_SLK", "STP_MRT"], None, "IN_TRANSIT"),
    ("BUS_112", "KA-01-F-112", "RT_V500C", 60, "STP_SLK", "STP_MRT", 0.20, "FORWARD", 50, 50, ["STP_BSK", "STP_BSG", "STP_SLK"], ["STP_MRT"], None, "IN_TRANSIT"),
    # RT_210N (2 buses)
    ("BUS_113", "KA-01-F-113", "RT_210N", 60, "STP_KNG", "STP_VJN", 0.40, "FORWARD", 34, 34, ["STP_KNG"], ["STP_VJN", "STP_MAJ", "STP_SHV"], None, "IN_TRANSIT"),
    ("BUS_114", "KA-01-F-114", "RT_210N", 60, "STP_MAJ", "STP_SHV", 0.55, "FORWARD", 38, 38, ["STP_KNG", "STP_VJN", "STP_MAJ"], ["STP_SHV"], None, "IN_TRANSIT"),
    # RT_600F (1 busy EC corridor bus)
    ("BUS_115", "KA-01-F-115", "RT_600F", 60, "STP_SLK", "STP_ECY", 0.35, "FORWARD", 49, 49, ["STP_BSK", "STP_SLK"], ["STP_ECY"], None, "IN_TRANSIT"),
    # RT_G4 (1 central corridor bus)
    ("BUS_116", "KA-01-F-116", "RT_G4", 60, "STP_MGR", "STP_BSG", 0.25, "FORWARD", 31, 31, ["STP_MGR"], ["STP_BSG", "STP_JYN", "STP_BSK"], None, "IN_TRANSIT"),
    # RT_KIA9 (2 airport/ORR corridor buses)
    ("BUS_117", "KA-01-F-117", "RT_KIA9", 60, "STP_HBL", "STP_KRP", 0.50, "FORWARD", 41, 41, ["STP_MAJ", "STP_HBL"], ["STP_KRP", "STP_WFD"], None, "IN_TRANSIT"),
    ("BUS_118", "KA-01-F-118", "RT_KIA9", 60, "STP_KRP", "STP_WFD", 0.30, "FORWARD", 43, 43, ["STP_MAJ", "STP_HBL", "STP_KRP"], ["STP_WFD"], None, "IN_TRANSIT"),
    # RT_401K (1 western ring feeder)
    ("BUS_119", "KA-01-F-119", "RT_401K", 60, "STP_VJN", "STP_YPR", 0.45, "FORWARD", 27, 27, ["STP_KNG", "STP_VJN"], ["STP_YPR", "STP_HBL"], None, "IN_TRANSIT"),
    # RT_MF5 (1 Metro feeder Whitefield/KR Puram)
    ("BUS_120", "KA-01-F-120", "RT_MF5", 60, "STP_KRP", "STP_MRT", 0.60, "FORWARD", 48, 48, ["STP_IND", "STP_KRP"], ["STP_MRT", "STP_WFD"], None, "IN_TRANSIT"),
    # RT_356CW (2 Yellow corridor buses)
    ("BUS_121", "KA-01-F-121", "RT_356CW", 60, "STP_SLK_JNC", "STP_BMH", 0.30, "FORWARD", 36, 36, ["STP_BSK", "STP_JYD", "STP_BTM", "STP_SLK_JNC"], ["STP_BMH", "STP_KDL", "STP_HSR", "STP_EC1", "STP_EC2", "STP_BMD"], None, "IN_TRANSIT"),
    ("BUS_122", "KA-01-F-122", "RT_356CW", 60, "STP_EC1", "STP_EC2", 0.50, "FORWARD", 42, 42, ["STP_SLK_JNC", "STP_BMH", "STP_KDL", "STP_HSR", "STP_EC1"], ["STP_EC2", "STP_BMD"], None, "IN_TRANSIT"),
    # RT_365 (2 Pink corridor Bannerghatta buses)
    ("BUS_123", "KA-01-F-123", "RT_365", 60, "STP_DRY", "STP_JYD", 0.40, "FORWARD", 33, 33, ["STP_MAJ", "STP_LNG", "STP_DRY"], ["STP_JYD", "STP_JPN4", "STP_IMB", "STP_HLM", "STP_KLN"], None, "IN_TRANSIT"),
    ("BUS_124", "KA-01-F-124", "RT_365", 60, "STP_IMB", "STP_HLM", 0.25, "FORWARD", 28, 28, ["STP_JYD", "STP_JPN4", "STP_IMB"], ["STP_HLM", "STP_KLN"], None, "IN_TRANSIT"),
    # RT_366 (1 Pink corridor Shivajinagar-Kalena Agrahara bus)
    ("BUS_125", "KA-01-F-125", "RT_366", 60, "STP_MGR", "STP_DRY", 0.35, "FORWARD", 35, 35, ["STP_SHV_BUS", "STP_MGR"], ["STP_DRY", "STP_JYD", "STP_IMB", "STP_HLM", "STP_KLN"], None, "IN_TRANSIT"),
    # RT_500CA (2 ORR-Silk Board-Jayadeva buses)
    ("BUS_126", "KA-01-F-126", "RT_500CA", 60, "STP_NGW", "STP_KRP", 0.45, "FORWARD", 44, 44, ["STP_HBL", "STP_NGW"], ["STP_KRP", "STP_MRT", "STP_SLK", "STP_SLK_JNC", "STP_BTM", "STP_JYD"], None, "IN_TRANSIT"),
    ("BUS_127", "KA-01-F-127", "RT_500CA", 60, "STP_BTM", "STP_JYD", 0.20, "FORWARD", 39, 39, ["STP_MRT", "STP_SLK", "STP_SLK_JNC", "STP_BTM"], ["STP_JYD"], None, "IN_TRANSIT"),
    # RT_G3 (1 Central-Electronic City bus)
    ("BUS_128", "KA-01-F-128", "RT_G3", 60, "STP_LNG", "STP_KRM", 0.55, "FORWARD", 37, 37, ["STP_MGR", "STP_LNG"], ["STP_KRM", "STP_SLK", "STP_SLK_JNC", "STP_EC1", "STP_EC2"], None, "IN_TRANSIT"),
    # RT_290E (2 North Pink corridor buses)
    ("BUS_129", "KA-01-F-129", "RT_290E", 60, "STP_CNT", "STP_TNR", 0.30, "FORWARD", 29, 29, ["STP_SHV_BUS", "STP_SHV", "STP_CNT"], ["STP_TNR", "STP_NGW", "STP_HBL"], None, "IN_TRANSIT"),
    ("BUS_130", "KA-01-F-130", "RT_290E", 60, "STP_TNR", "STP_NGW", 0.65, "FORWARD", 31, 31, ["STP_CNT", "STP_TNR"], ["STP_NGW", "STP_HBL"], None, "IN_TRANSIT"),
    # RT_MF12 (2 Yellow Line Metro Feeder buses)
    ("BUS_131", "KA-01-F-131", "RT_MF12", 60, "STP_BMH", "STP_KDL", 0.40, "FORWARD", 24, 24, ["STP_BTM", "STP_SLK_JNC", "STP_BMH"], ["STP_KDL", "STP_HSR", "STP_ECY", "STP_EC1"], None, "IN_TRANSIT"),
    ("BUS_132", "KA-01-F-132", "RT_MF12", 60, "STP_HSR", "STP_ECY", 0.50, "FORWARD", 26, 26, ["STP_SLK_JNC", "STP_BMH", "STP_KDL", "STP_HSR"], ["STP_ECY", "STP_EC1"], None, "IN_TRANSIT"),
    # RT_342F (2 South-Central Pink/Yellow feeder buses)
    ("BUS_133", "KA-01-F-133", "RT_342F", 60, "STP_TVR", "STP_DRY", 0.35, "FORWARD", 32, 32, ["STP_KRM", "STP_TVR"], ["STP_DRY", "STP_JYD", "STP_BLK", "STP_JPN4", "STP_BSK", "STP_RVR"], None, "IN_TRANSIT"),
    ("BUS_134", "KA-01-F-134", "RT_342F", 60, "STP_BLK", "STP_JPN4", 0.45, "FORWARD", 30, 30, ["STP_DRY", "STP_JYD", "STP_BLK"], ["STP_JPN4", "STP_BSK", "STP_RVR"], None, "IN_TRANSIT"),
]


def _priority_weight(ptype: str) -> float:
    return {"SENIOR": 2.5, "STUDENT": 1.5, "GENERAL": 1.0}[ptype]


def seed_database(db_path: str = DEFAULT_DB_PATH) -> None:
    """Populate realistic Bengaluru BMTC seed data across all 9 tables."""
    conn = get_connection(db_path)
    try:
        # 1. Stops
        conn.executemany(
            """
            INSERT INTO stops (
                stop_id, name, area, lat, lon, graph_x, graph_y,
                waiting_count, surge_rate, comm_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            STOPS_SEED,
        )

        # 2. Routes
        conn.executemany(
            """
            INSERT INTO routes (
                route_id, route_code, route_name, ordered_stop_ids,
                base_bus_count, active_bus_count, ml_predicted_demand
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (rid, code, rname, json.dumps(sids), base_c, act_c, dem)
                for (rid, code, rname, sids, base_c, act_c, dem) in ROUTES_SEED
            ],
        )

        # 3. Buses
        conn.executemany(
            """
            INSERT INTO buses (
                bus_id, reg_no, assigned_route_id, capacity,
                current_stop_id, next_stop_id, segment_progress, direction,
                sensor_occupancy, ticket_occupancy, past_route_stops,
                expected_route_stops, proposed_route_stops, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    b_id, reg, r_id, cap, c_sid, n_sid, prog, dirc,
                    s_occ, t_occ, json.dumps(past), json.dumps(exp),
                    json.dumps(prop) if prop is not None else None, status,
                )
                for (
                    b_id, reg, r_id, cap, c_sid, n_sid, prog, dirc,
                    s_occ, t_occ, past, exp, prop, status,
                ) in BUSES_SEED
            ],
        )

        # 4. Passenger Requests: start completely clean (0 seeded requests)

        # 5. Tickets: generate active TICKET + PASS_TAP records matching each bus's ticket_occupancy
        route_stops_lookup: Dict[str, List[str]] = {
            rid: sids for (rid, _c, _n, sids, _b, _a, _d) in ROUTES_SEED
        }
        ticket_rows = []
        t_seq = 1
        for (
            b_id, _reg, r_id, _cap, c_sid, n_sid, _prog, _dir,
            _s_occ, t_occ, _past, _exp, _prop, _st,
        ) in BUSES_SEED:
            r_stops = route_stops_lookup[r_id]
            for i in range(t_occ):
                fare_type = "PASS_TAP" if (i % 3 == 0) else "TICKET"
                orig = c_sid or r_stops[0]
                dest = n_sid or r_stops[-1]
                is_over = 0
                ticket_rows.append(
                    (f"TKT_{t_seq:04d}", b_id, fare_type, orig, dest, 1, is_over)
                )
                t_seq += 1

        conn.executemany(
            """
            INSERT INTO tickets (
                ticket_id, bus_id, fare_type, origin_stop_id, dest_stop_id,
                is_active, is_over_travel
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ticket_rows,
        )

        # 6. Sensor Events
        sensor_rows = [
            ("BUS_DOOR", "BUS_106", 14, 3, 58),
            ("BUS_DOOR", "BUS_101", 6, 2, 18),
            ("BUS_STAND", "STP_SLK", 12, 6, 6),
            ("ON_BOARD", "BUS_106", 58, 0, 58),
            ("ON_BOARD", "BUS_107", 55, 0, 55),
        ]
        conn.executemany(
            """
            INSERT INTO sensor_events (
                location_type, entity_id, entries_count, exits_count, net_count
            ) VALUES (?, ?, ?, ?, ?)
            """,
            sensor_rows,
        )

        # 7. Reconciliation Alerts: start completely clean (0 fake seeded alerts)

        # 8. Recommendations: start completely clean (0 seeded recommendations)

        # 9. What-If Simulations (Admin Parallel Reality Scenarios for Silk Board)
        whatif_rows = [
            ("SIM_001", "STP_SLK", "REDIRECT_SPARE_BUS", 6.8, 10.5, 4.8, 1),
            ("SIM_002", "STP_SLK", "SHORT_ROUTE_SERVICE", 7.4, 11.2, 6.2, 0),
            ("SIM_003", "STP_SLK", "DISPATCH_EXTRA_BUS", 6.1, 9.8, 12.5, 0),
            ("SIM_004", "STP_SLK", "NORMAL_SCHEDULE", 14.9, 26.4, 0.0, 0),
        ]
        conn.executemany(
            """
            INSERT INTO whatif_simulations (
                sim_id, trigger_stop_id, scenario_name, predicted_avg_wait_min,
                predicted_max_priority_wait_min, secondary_overcrowding_risk, is_ai_recommended
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            whatif_rows,
        )

        conn.commit()
    finally:
        conn.close()


def sync_seed_catalog(db_path: str = DEFAULT_DB_PATH) -> None:
    """Idempotently add or refresh seed stops, routes, and buses in an existing SQLite DB."""
    conn = get_connection(db_path)
    try:
        conn.executemany(
            """
            INSERT INTO stops (
                stop_id, name, area, lat, lon, graph_x, graph_y,
                waiting_count, surge_rate, comm_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(stop_id) DO UPDATE SET
                name = excluded.name,
                area = excluded.area,
                lat = excluded.lat,
                lon = excluded.lon,
                graph_x = excluded.graph_x,
                graph_y = excluded.graph_y
            """,
            STOPS_SEED,
        )
        conn.executemany(
            """
            INSERT INTO routes (
                route_id, route_code, route_name, ordered_stop_ids,
                base_bus_count, active_bus_count, ml_predicted_demand
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(route_id) DO UPDATE SET
                route_code = excluded.route_code,
                route_name = excluded.route_name,
                ordered_stop_ids = excluded.ordered_stop_ids
            """,
            [
                (rid, code, rname, json.dumps(sids), base_c, act_c, dem)
                for (rid, code, rname, sids, base_c, act_c, dem) in ROUTES_SEED
            ],
        )
        conn.executemany(
            """
            INSERT OR IGNORE INTO buses (
                bus_id, reg_no, assigned_route_id, capacity,
                current_stop_id, next_stop_id, segment_progress, direction,
                sensor_occupancy, ticket_occupancy, past_route_stops,
                expected_route_stops, proposed_route_stops, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    b_id, reg, r_id, cap, c_sid, n_sid, prog, dirc,
                    s_occ, t_occ, json.dumps(past), json.dumps(exp),
                    json.dumps(prop) if prop is not None else None, status,
                )
                for (
                    b_id, reg, r_id, cap, c_sid, n_sid, prog, dirc,
                    s_occ, t_occ, past, exp, prop, status,
                ) in BUSES_SEED
            ],
        )
        conn.commit()
    finally:
        conn.close()
