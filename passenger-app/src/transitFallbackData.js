import { stopName } from "./i18n.js";

export const FALLBACK_ROUTES = [
  { route_id: "RT_201R", route_code: "201-R", ordered_stop_ids: ["STP_BSK", "STP_JYN", "STP_KRM", "STP_IND"] },
  { route_id: "RT_500D", route_code: "500-D", ordered_stop_ids: ["STP_SLK", "STP_KRM", "STP_IND", "STP_MRT"] },
  { route_id: "RT_335E", route_code: "335-E", ordered_stop_ids: ["STP_MAJ", "STP_BSG", "STP_IND", "STP_MRT"] },
  { route_id: "RT_V500C", route_code: "V-500C", ordered_stop_ids: ["STP_BSK", "STP_BSG", "STP_SLK", "STP_MRT"] },
  { route_id: "RT_210N", route_code: "210-N", ordered_stop_ids: ["STP_KNG", "STP_VJN", "STP_MAJ", "STP_SHV"] },
  { route_id: "RT_600F", route_code: "600-F", ordered_stop_ids: ["STP_BSK", "STP_SLK", "STP_ECY"] },
  { route_id: "RT_G4", route_code: "G-4", ordered_stop_ids: ["STP_MGR", "STP_BSG", "STP_JYN", "STP_BSK"] },
  { route_id: "RT_KIA9", route_code: "KIA-9", ordered_stop_ids: ["STP_MAJ", "STP_HBL", "STP_KRP", "STP_WFD"] },
  { route_id: "RT_401K", route_code: "401-K", ordered_stop_ids: ["STP_KNG", "STP_VJN", "STP_YPR", "STP_HBL"] },
  { route_id: "RT_MF5", route_code: "MF-5", ordered_stop_ids: ["STP_IND", "STP_KRP", "STP_MRT", "STP_WFD"] },
  {
    route_id: "RT_356CW",
    route_code: "356CW",
    ordered_stop_ids: ["STP_BSK", "STP_RVR", "STP_RGD", "STP_JYD", "STP_BTM", "STP_SLK_JNC", "STP_RPN", "STP_BMH", "STP_GRV", "STP_HGS", "STP_KDL", "STP_SNG", "STP_HSR", "STP_BRT", "STP_KNP", "STP_EC1", "STP_EC2", "STP_HSK", "STP_HBG", "STP_BMD"],
  },
  {
    route_id: "RT_365",
    route_code: "365",
    ordered_stop_ids: ["STP_MAJ", "STP_RCH", "STP_LNG", "STP_WLS", "STP_LKS", "STP_DRY", "STP_TVR", "STP_JYD", "STP_JPN4", "STP_BLK", "STP_IMB", "STP_ARK", "STP_HLM", "STP_KLN", "STP_GTG"],
  },
  {
    route_id: "RT_366",
    route_code: "366",
    ordered_stop_ids: ["STP_SHV_BUS", "STP_MGR", "STP_RCH", "STP_LNG", "STP_DRY", "STP_JYD", "STP_IMB", "STP_HLM", "STP_KLN", "STP_GTG"],
  },
  {
    route_id: "RT_500CA",
    route_code: "500CA",
    ordered_stop_ids: ["STP_HBL", "STP_NGW", "STP_KRP", "STP_MRT", "STP_SLK", "STP_SLK_JNC", "STP_UDP", "STP_BTM", "STP_JYD", "STP_RVR"],
  },
  {
    route_id: "RT_G3",
    route_code: "G-3",
    ordered_stop_ids: ["STP_MGR", "STP_RCH", "STP_LNG", "STP_KRM", "STP_SLK", "STP_SLK_JNC", "STP_BRT", "STP_KNP", "STP_EC1", "STP_EC2"],
  },
  {
    route_id: "RT_290E",
    route_code: "290E",
    ordered_stop_ids: ["STP_SHV_BUS", "STP_SHV", "STP_CNT", "STP_PTT", "STP_TNR", "STP_VNK", "STP_KDG", "STP_NGW", "STP_HBL"],
  },
  {
    route_id: "RT_MF12",
    route_code: "MF-12",
    ordered_stop_ids: ["STP_RVR", "STP_RGD", "STP_JYD", "STP_BTM", "STP_UDP", "STP_SLK_JNC", "STP_RPN", "STP_BMH", "STP_HGS", "STP_KDL", "STP_SNG", "STP_HSR", "STP_ECY", "STP_EC1"],
  },
  {
    route_id: "RT_342F",
    route_code: "342F",
    ordered_stop_ids: ["STP_KRM", "STP_TVR", "STP_DRY", "STP_JYD", "STP_BLK", "STP_JPN4", "STP_BSK", "STP_RVR"],
  },
];

function buildStopRoutesLookup(routes) {
  const map = {};
  for (const rt of routes || FALLBACK_ROUTES) {
    const sids = rt.ordered_stop_ids || [];
    for (const sid of sids) {
      if (!map[sid]) map[sid] = [];
      if (rt.route_code && !map[sid].includes(rt.route_code)) {
        map[sid].push(rt.route_code);
      }
    }
  }
  return map;
}

export const STOP_ROUTES_META = buildStopRoutesLookup(FALLBACK_ROUTES);

export const FALLBACK_STOPS = [
  { stop_id: "STP_BSG", name: "Basavanagudi", area: "South Bengaluru", lat: 12.9406, lon: 77.5738, waiting_count: 0 },
  { stop_id: "STP_JYN", name: "Jayanagar 4th Block", area: "South Bengaluru", lat: 12.9295, lon: 77.5838, waiting_count: 0 },
  { stop_id: "STP_BSK", name: "Banashankari", area: "South-West Bengaluru", lat: 12.9255, lon: 77.5468, waiting_count: 0 },
  { stop_id: "STP_SLK", name: "Silk Board", area: "South-East ORR", lat: 12.9177, lon: 77.6238, waiting_count: 0 },
  { stop_id: "STP_KRM", name: "Koramangala", area: "South-East Bengaluru", lat: 12.9352, lon: 77.6245, waiting_count: 0 },
  { stop_id: "STP_MAJ", name: "Majestic", area: "Central Bengaluru", lat: 12.9767, lon: 77.5713, waiting_count: 0 },
  { stop_id: "STP_IND", name: "Indiranagar", area: "East Bengaluru", lat: 12.9784, lon: 77.6408, waiting_count: 0 },
  { stop_id: "STP_MRT", name: "Marathahalli", area: "East ORR", lat: 12.9592, lon: 77.6974, waiting_count: 0 },
  { stop_id: "STP_YPR", name: "Yeshwantpur TTMC", area: "North-West Bengaluru", lat: 13.0233, lon: 77.5504, waiting_count: 0 },
  { stop_id: "STP_HBL", name: "Hebbal", area: "North Bengaluru", lat: 13.0358, lon: 77.597, waiting_count: 0 },
  { stop_id: "STP_MGR", name: "MG Road", area: "Central Bengaluru", lat: 12.9756, lon: 77.6066, waiting_count: 0 },
  { stop_id: "STP_SHV", name: "Shivajinagar", area: "Central Bengaluru", lat: 12.9857, lon: 77.6057, waiting_count: 0 },
  { stop_id: "STP_VJN", name: "Vijayanagar", area: "West Bengaluru", lat: 12.9707, lon: 77.5374, waiting_count: 0 },
  { stop_id: "STP_KNG", name: "Kengeri TTMC", area: "South-West Bengaluru", lat: 12.908, lon: 77.4765, waiting_count: 0 },
  { stop_id: "STP_KRP", name: "KR Puram", area: "East Bengaluru", lat: 12.9999, lon: 77.6776, waiting_count: 0 },
  { stop_id: "STP_WFD", name: "Whitefield ITPL", area: "Far East Bengaluru", lat: 12.9852, lon: 77.7365, waiting_count: 0 },
  { stop_id: "STP_ECY", name: "Electronic City", area: "South-East Bengaluru", lat: 12.8452, lon: 77.6602, waiting_count: 0 },
  // Yellow Line Corridor (20 stops)
  { stop_id: "STP_RVR", name: "RV Road Metro", area: "Yellow Corridor", lat: 12.9214, lon: 77.58, waiting_count: 0 },
  { stop_id: "STP_RGD", name: "Ragigudda Temple", area: "Yellow Corridor", lat: 12.9173, lon: 77.5907, waiting_count: 0 },
  { stop_id: "STP_BTM", name: "BTM Layout 2nd Stage", area: "Yellow Corridor", lat: 12.9166, lon: 77.6101, waiting_count: 0 },
  { stop_id: "STP_UDP", name: "Udupi Garden", area: "Yellow Corridor", lat: 12.9168, lon: 77.6155, waiting_count: 0 },
  { stop_id: "STP_SLK_JNC", name: "Central Silk Board Junction", area: "Yellow Corridor", lat: 12.9177, lon: 77.6248, waiting_count: 0 },
  { stop_id: "STP_RPN", name: "Roopena Agrahara", area: "Yellow Corridor", lat: 12.9095, lon: 77.6245, waiting_count: 0 },
  { stop_id: "STP_BMH", name: "Bommanahalli", area: "Yellow Corridor", lat: 12.9016, lon: 77.6238, waiting_count: 0 },
  { stop_id: "STP_GRV", name: "Garvebhavipalya", area: "Yellow Corridor", lat: 12.8975, lon: 77.6305, waiting_count: 0 },
  { stop_id: "STP_HGS", name: "Hongasandra", area: "Yellow Corridor", lat: 12.8935, lon: 77.6285, waiting_count: 0 },
  { stop_id: "STP_KDL", name: "Kudlu Gate", area: "Yellow Corridor", lat: 12.8856, lon: 77.641, waiting_count: 0 },
  { stop_id: "STP_SNG", name: "Singasandra", area: "Yellow Corridor", lat: 12.878, lon: 77.649, waiting_count: 0 },
  { stop_id: "STP_HSR", name: "Hosa Road Junction", area: "Yellow Corridor", lat: 12.869, lon: 77.6545, waiting_count: 0 },
  { stop_id: "STP_BRT", name: "Beratena Agrahara", area: "Yellow Corridor", lat: 12.8588, lon: 77.6615, waiting_count: 0 },
  { stop_id: "STP_KNP", name: "Konappana Agrahara", area: "Yellow Corridor", lat: 12.8485, lon: 77.665, waiting_count: 0 },
  { stop_id: "STP_EC1", name: "Electronic City Phase 1", area: "Yellow Corridor", lat: 12.8452, lon: 77.6602, waiting_count: 0 },
  { stop_id: "STP_EC2", name: "Electronic City Phase 2", area: "Yellow Corridor", lat: 12.8388, lon: 77.678, waiting_count: 0 },
  { stop_id: "STP_HSK", name: "Huskur Gate", area: "Yellow Corridor", lat: 12.828, lon: 77.6845, waiting_count: 0 },
  { stop_id: "STP_HBG", name: "Hebbagodi", area: "Yellow Corridor", lat: 12.8195, lon: 77.6905, waiting_count: 0 },
  { stop_id: "STP_BMD", name: "Bommasandra Industrial Area", area: "Yellow Corridor", lat: 12.8085, lon: 77.696, waiting_count: 0 },
  // Pink Line Corridor (22 stops)
  { stop_id: "STP_KLN", name: "Kalena Agrahara", area: "Pink Corridor", lat: 12.8742, lon: 77.596, waiting_count: 0 },
  { stop_id: "STP_GTG", name: "Gottigere", area: "Pink Corridor", lat: 12.8645, lon: 77.5895, waiting_count: 0 },
  { stop_id: "STP_HLM", name: "Hulimavu Gate", area: "Pink Corridor", lat: 12.881, lon: 77.599, waiting_count: 0 },
  { stop_id: "STP_ARK", name: "Arekere Gate", area: "Pink Corridor", lat: 12.8885, lon: 77.6005, waiting_count: 0 },
  { stop_id: "STP_IMB", name: "IIMB Bannerghatta Road", area: "Pink Corridor", lat: 12.8958, lon: 77.6022, waiting_count: 0 },
  { stop_id: "STP_BLK", name: "Bilekahalli", area: "Pink Corridor", lat: 12.9005, lon: 77.6045, waiting_count: 0 },
  { stop_id: "STP_JPN4", name: "JP Nagar 4th Phase", area: "Pink Corridor", lat: 12.9055, lon: 77.601, waiting_count: 0 },
  { stop_id: "STP_JYD", name: "Jayadeva Hospital", area: "Pink Corridor", lat: 12.9166, lon: 77.6001, waiting_count: 0 },
  { stop_id: "STP_TVR", name: "Tavarekere", area: "Pink Corridor", lat: 12.9278, lon: 77.603, waiting_count: 0 },
  { stop_id: "STP_DRY", name: "Dairy Circle", area: "Pink Corridor", lat: 12.9368, lon: 77.6035, waiting_count: 0 },
  { stop_id: "STP_WLS", name: "Wilson Garden", area: "Pink Corridor", lat: 12.9465, lon: 77.598, waiting_count: 0 },
  { stop_id: "STP_LKS", name: "Lakkasandra", area: "Pink Corridor", lat: 12.9448, lon: 77.602, waiting_count: 0 },
  { stop_id: "STP_LNG", name: "Langford Town", area: "Pink Corridor", lat: 12.957, lon: 77.601, waiting_count: 0 },
  { stop_id: "STP_RCH", name: "Richmond Circle", area: "Pink Corridor", lat: 12.9665, lon: 77.5985, waiting_count: 0 },
  { stop_id: "STP_SHV_BUS", name: "Shivajinagar Bus Station", area: "Pink Corridor", lat: 12.9857, lon: 77.6047, waiting_count: 0 },
  { stop_id: "STP_CNT", name: "Bangalore Cantonment", area: "Pink Corridor", lat: 12.9935, lon: 77.599, waiting_count: 0 },
  { stop_id: "STP_PTT", name: "Pottery Town", area: "Pink Corridor", lat: 13.0018, lon: 77.6075, waiting_count: 0 },
  { stop_id: "STP_TNR", name: "Tannery Road", area: "Pink Corridor", lat: 13.0098, lon: 77.612, waiting_count: 0 },
  { stop_id: "STP_VNK", name: "Venkateshpura", area: "Pink Corridor", lat: 13.018, lon: 77.6155, waiting_count: 0 },
  { stop_id: "STP_KDG", name: "Kadugondanahalli", area: "Pink Corridor", lat: 13.0285, lon: 77.6165, waiting_count: 0 },
  { stop_id: "STP_NGW", name: "Nagawara Junction", area: "Pink Corridor", lat: 13.0445, lon: 77.62, waiting_count: 0 },
].map((s) => ({
  ...s,
  id: s.stop_id,
  name_en: s.name,
  name_kn: stopName(s.name, "kn"),
  routes: STOP_ROUTES_META[s.stop_id] || [],
}));

export function enrichBusStop(stop, liveRoutesMap = STOP_ROUTES_META) {
  const nameEn = stop.name_en || stop.name || stop.stop_id;
  return {
    ...stop,
    id: stop.stop_id,
    name_en: nameEn,
    name_kn: stop.name_kn || stopName(stop.name, "kn") || stopName(stop.stop_id, "kn"),
    routes: stop.routes || liveRoutesMap[stop.stop_id] || STOP_ROUTES_META[stop.stop_id] || [],
  };
}

export function getScopedDestBusStops(busStops, routes, originStopId) {
  const pool = (busStops || []).filter((s) => s.id !== originStopId);
  const activeRoutes = Array.isArray(routes) && routes.length > 0 ? routes : FALLBACK_ROUTES;
  if (!originStopId) return pool;

  const matchingRoutes = activeRoutes.filter(
    (rt) => Array.isArray(rt.ordered_stop_ids) && rt.ordered_stop_ids.includes(originStopId)
  );
  if (matchingRoutes.length === 0) return pool;

  const sharedRoutesByStop = {};
  for (const rt of matchingRoutes) {
    for (const sid of rt.ordered_stop_ids || []) {
      if (sid === originStopId) continue;
      if (!sharedRoutesByStop[sid]) sharedRoutesByStop[sid] = [];
      if (rt.route_code && !sharedRoutesByStop[sid].includes(rt.route_code)) {
        sharedRoutesByStop[sid].push(rt.route_code);
      }
    }
  }

  return pool
    .filter((s) => Boolean(sharedRoutesByStop[s.id]))
    .map((s) => ({
      ...s,
      routes: sharedRoutesByStop[s.id],
    }));
}

function addBilingualStations(list) {
  return list.map((st) => ({
    ...st,
    name_en: st.name,
    name_kn: stopName(st.name, "kn"),
  }));
}

export const GREEN_LINE_STATIONS = addBilingualStations([
  { name: "Nagasandra", line: "Green", lat: 13.048, lon: 77.5001, interchange: false },
  { name: "Peenya Industry", line: "Green", lat: 13.0363, lon: 77.5255, interchange: false },
  { name: "Yeshwantpur", line: "Green", lat: 13.0233, lon: 77.5504, interchange: false },
  { name: "Malleswaram", line: "Green", lat: 12.9906, lon: 77.5707, interchange: false },
  { name: "Majestic", line: "Green", lat: 12.9767, lon: 77.5713, interchange: true },
  { name: "Chickpete", line: "Green", lat: 12.9702, lon: 77.5747, interchange: false },
  { name: "KR Market", line: "Green", lat: 12.9636, lon: 77.5762, interchange: false },
  { name: "National College", line: "Green", lat: 12.9506, lon: 77.5738, interchange: false },
  { name: "Lalbagh", line: "Green", lat: 12.9464, lon: 77.58, interchange: false },
  { name: "South End Circle", line: "Green", lat: 12.9383, lon: 77.5801, interchange: false },
  { name: "Jayanagar", line: "Green", lat: 12.9295, lon: 77.5801, interchange: false },
  { name: "RV Road", line: "Green", lat: 12.9214, lon: 77.58, interchange: true },
  { name: "Banashankari", line: "Green", lat: 12.9154, lon: 77.5736, interchange: false },
  { name: "JP Nagar", line: "Green", lat: 12.9073, lon: 77.5731, interchange: false },
  { name: "Yelachenahalli", line: "Green", lat: 12.896, lon: 77.5702, interchange: false },
  { name: "Konanakunte Cross", line: "Green", lat: 12.8848, lon: 77.5625, interchange: false },
  { name: "Silk Institute", line: "Green", lat: 12.8617, lon: 77.5446, interchange: false },
]);

export const PURPLE_LINE_STATIONS = addBilingualStations([
  { name: "Challaghatta", line: "Purple", lat: 12.9056, lon: 77.4545, interchange: false },
  { name: "Kengeri", line: "Purple", lat: 12.908, lon: 77.4765, interchange: false },
  { name: "Vijayanagar", line: "Purple", lat: 12.9707, lon: 77.5374, interchange: false },
  { name: "Magadi Road", line: "Purple", lat: 12.9756, lon: 77.5553, interchange: false },
  { name: "Majestic", line: "Purple", lat: 12.9767, lon: 77.5713, interchange: true },
  { name: "Vidhana Soudha", line: "Purple", lat: 12.9796, lon: 77.5906, interchange: false },
  { name: "Cubbon Park", line: "Purple", lat: 12.9809, lon: 77.5975, interchange: false },
  { name: "MG Road", line: "Purple", lat: 12.9756, lon: 77.6066, interchange: true },
  { name: "Trinity", line: "Purple", lat: 12.973, lon: 77.617, interchange: false },
  { name: "Indiranagar", line: "Purple", lat: 12.9784, lon: 77.6387, interchange: false },
  { name: "Baiyappanahalli", line: "Purple", lat: 12.9907, lon: 77.6524, interchange: false },
  { name: "KR Pura", line: "Purple", lat: 12.9999, lon: 77.6776, interchange: false },
  { name: "Whitefield (Kadugodi)", line: "Purple", lat: 12.9956, lon: 77.7574, interchange: false },
]);

export const YELLOW_LINE_STATIONS = addBilingualStations([
  { name: "RV Road", line: "Yellow", lat: 12.9214, lon: 77.58, interchange: true },
  { name: "Ragigudda", line: "Yellow", lat: 12.9173, lon: 77.5907, interchange: false },
  { name: "Jayadeva Hospital", line: "Yellow", lat: 12.9166, lon: 77.6001, interchange: true },
  { name: "BTM Layout", line: "Yellow", lat: 12.9166, lon: 77.6101, interchange: false },
  { name: "Central Silk Board", line: "Yellow", lat: 12.9177, lon: 77.6238, interchange: false },
  { name: "Bommanahalli", line: "Yellow", lat: 12.9016, lon: 77.6238, interchange: false },
  { name: "Hongasandra", line: "Yellow", lat: 12.8935, lon: 77.6285, interchange: false },
  { name: "Kudlu Gate", line: "Yellow", lat: 12.8856, lon: 77.641, interchange: false },
  { name: "Singasandra", line: "Yellow", lat: 12.878, lon: 77.649, interchange: false },
  { name: "Hosa Road", line: "Yellow", lat: 12.869, lon: 77.6545, interchange: false },
  { name: "Beratena Agrahara", line: "Yellow", lat: 12.8588, lon: 77.6615, interchange: false },
  { name: "Electronic City", line: "Yellow", lat: 12.8452, lon: 77.6602, interchange: false },
  { name: "Infosys Foundation Konappana Agrahara", line: "Yellow", lat: 12.8388, lon: 77.6745, interchange: false },
  { name: "Huskur Road", line: "Yellow", lat: 12.828, lon: 77.6845, interchange: false },
  { name: "Hebbagodi", line: "Yellow", lat: 12.8195, lon: 77.6905, interchange: false },
  { name: "Bommasandra", line: "Yellow", lat: 12.8085, lon: 77.696, interchange: false },
]);

export const PINK_LINE_STATIONS = addBilingualStations([
  { name: "Kalena Agrahara", line: "Pink", lat: 12.8742, lon: 77.596, interchange: false },
  { name: "Hulimavu", line: "Pink", lat: 12.881, lon: 77.599, interchange: false },
  { name: "IIMB", line: "Pink", lat: 12.8958, lon: 77.6022, interchange: false },
  { name: "JP Nagar 4th Phase", line: "Pink", lat: 12.9055, lon: 77.601, interchange: false },
  { name: "Jayadeva Hospital", line: "Pink", lat: 12.9166, lon: 77.6001, interchange: true },
  { name: "Tavarekere", line: "Pink", lat: 12.9278, lon: 77.603, interchange: false },
  { name: "Dairy Circle", line: "Pink", lat: 12.9368, lon: 77.6035, interchange: false },
  { name: "Lakkasandra", line: "Pink", lat: 12.9448, lon: 77.602, interchange: false },
  { name: "Langford Town", line: "Pink", lat: 12.957, lon: 77.601, interchange: false },
  { name: "National Military Memorial", line: "Pink", lat: 12.9665, lon: 77.603, interchange: false },
  { name: "MG Road", line: "Pink", lat: 12.9756, lon: 77.6066, interchange: true },
  { name: "Shivajinagar", line: "Pink", lat: 12.9857, lon: 77.6057, interchange: false },
  { name: "Cantonment", line: "Pink", lat: 12.9935, lon: 77.599, interchange: false },
  { name: "Pottery Town", line: "Pink", lat: 13.0018, lon: 77.6075, interchange: false },
  { name: "Tannery Road", line: "Pink", lat: 13.0098, lon: 77.612, interchange: false },
  { name: "Venkateshpura", line: "Pink", lat: 13.018, lon: 77.6155, interchange: false },
  { name: "Kadugondanahalli", line: "Pink", lat: 13.0285, lon: 77.6165, interchange: false },
  { name: "Nagawara", line: "Pink", lat: 13.0445, lon: 77.62, interchange: false },
]);

export function getUniqueMetroItems(catalog) {
  const greenList = catalog?.green_line || GREEN_LINE_STATIONS;
  const purpleList = catalog?.purple_line || PURPLE_LINE_STATIONS;
  const yellowList = catalog?.yellow_line || YELLOW_LINE_STATIONS;
  const pinkList = catalog?.pink_line || PINK_LINE_STATIONS;
  const byName = new Map();

  for (const st of [...greenList, ...purpleList, ...yellowList, ...pinkList]) {
    const key = st.name;
    const shortLine = String(st.line || "Green").replace(" Line", "");
    const lineName = `${shortLine} Line`;
    if (!byName.has(key)) {
      byName.set(key, {
        id: key,
        name: key,
        name_en: st.name_en || key,
        name_kn: st.name_kn || stopName(key, "kn"),
        lines: [lineName],
        interchange: Boolean(st.interchange),
      });
    } else {
      const existing = byName.get(key);
      if (!existing.lines.includes(lineName)) {
        existing.lines.push(lineName);
      }
      if (st.interchange) existing.interchange = true;
    }
  }
  return Array.from(byName.values());
}

export function getScopedMetroOptions(
  allStations,
  { fromStation = null, activeLine = null, linePinned = false } = {}
) {
  const items = allStations || [];
  if (linePinned && activeLine) {
    const targetLine = activeLine.endsWith(" Line") ? activeLine : `${activeLine} Line`;
    return items.filter((it) => Array.isArray(it.lines) && it.lines.includes(targetLine));
  }
  if (!fromStation) return items;

  const fromItem = items.find((it) => it.id === fromStation || it.name === fromStation);
  if (!fromItem || !Array.isArray(fromItem.lines) || fromItem.lines.length === 0) {
    return items;
  }
  const allowedLines = new Set(fromItem.lines);
  return items.filter(
    (it) => it.id !== fromItem.id && Array.isArray(it.lines) && it.lines.some((ln) => allowedLines.has(ln))
  );
}

export const STOP_TO_METRO = {
  STP_MAJ: { station: "Majestic", lines: ["Purple Line", "Green Line"] },
  STP_BSG: { station: "National College", lines: ["Green Line"] },
  STP_JYN: { station: "Jayanagar", lines: ["Green Line"] },
  STP_BSK: { station: "Banashankari", lines: ["Green Line"] },
  STP_IND: { station: "Indiranagar", lines: ["Purple Line"] },
  STP_YPR: { station: "Yeshwantpur", lines: ["Green Line"] },
  STP_VJN: { station: "Vijayanagar", lines: ["Purple Line"] },
  STP_KNG: { station: "Kengeri", lines: ["Purple Line"] },
  STP_MGR: { station: "MG Road", lines: ["Purple Line", "Pink Line"] },
  STP_SHV: { station: "Shivajinagar", lines: ["Pink Line"] },
  STP_SHV_BUS: { station: "Shivajinagar", lines: ["Pink Line"] },
  STP_KRP: { station: "KR Pura", lines: ["Purple Line"] },
  STP_WFD: { station: "Whitefield (Kadugodi)", lines: ["Purple Line"] },
  STP_RVR: { station: "RV Road", lines: ["Yellow Line", "Green Line"] },
  STP_RGD: { station: "Ragigudda", lines: ["Yellow Line"] },
  STP_BTM: { station: "BTM Layout", lines: ["Yellow Line"] },
  STP_UDP: { station: "BTM Layout", lines: ["Yellow Line"] },
  STP_SLK: { station: "Central Silk Board", lines: ["Yellow Line"] },
  STP_SLK_JNC: { station: "Central Silk Board", lines: ["Yellow Line"] },
  STP_RPN: { station: "Bommanahalli", lines: ["Yellow Line"] },
  STP_BMH: { station: "Bommanahalli", lines: ["Yellow Line"] },
  STP_GRV: { station: "Hongasandra", lines: ["Yellow Line"] },
  STP_HGS: { station: "Hongasandra", lines: ["Yellow Line"] },
  STP_KDL: { station: "Kudlu Gate", lines: ["Yellow Line"] },
  STP_SNG: { station: "Singasandra", lines: ["Yellow Line"] },
  STP_HSR: { station: "Hosa Road", lines: ["Yellow Line"] },
  STP_BRT: { station: "Beratena Agrahara", lines: ["Yellow Line"] },
  STP_KNP: { station: "Infosys Foundation Konappana Agrahara", lines: ["Yellow Line"] },
  STP_ECY: { station: "Electronic City", lines: ["Yellow Line"] },
  STP_EC1: { station: "Electronic City", lines: ["Yellow Line"] },
  STP_EC2: { station: "Infosys Foundation Konappana Agrahara", lines: ["Yellow Line"] },
  STP_HSK: { station: "Huskur Road", lines: ["Yellow Line"] },
  STP_HBG: { station: "Hebbagodi", lines: ["Yellow Line"] },
  STP_BMD: { station: "Bommasandra", lines: ["Yellow Line"] },
  STP_KLN: { station: "Kalena Agrahara", lines: ["Pink Line"] },
  STP_GTG: { station: "Kalena Agrahara", lines: ["Pink Line"] },
  STP_HLM: { station: "Hulimavu", lines: ["Pink Line"] },
  STP_ARK: { station: "Hulimavu", lines: ["Pink Line"] },
  STP_IMB: { station: "IIMB", lines: ["Pink Line"] },
  STP_BLK: { station: "IIMB", lines: ["Pink Line"] },
  STP_JPN4: { station: "JP Nagar 4th Phase", lines: ["Pink Line"] },
  STP_JYD: { station: "Jayadeva Hospital", lines: ["Pink Line", "Yellow Line"] },
  STP_TVR: { station: "Tavarekere", lines: ["Pink Line"] },
  STP_DRY: { station: "Dairy Circle", lines: ["Pink Line"] },
  STP_WLS: { station: "Lakkasandra", lines: ["Pink Line"] },
  STP_LKS: { station: "Lakkasandra", lines: ["Pink Line"] },
  STP_LNG: { station: "Langford Town", lines: ["Pink Line"] },
  STP_RCH: { station: "National Military Memorial", lines: ["Pink Line"] },
  STP_CNT: { station: "Cantonment", lines: ["Pink Line"] },
  STP_PTT: { station: "Pottery Town", lines: ["Pink Line"] },
  STP_TNR: { station: "Tannery Road", lines: ["Pink Line"] },
  STP_VNK: { station: "Venkateshpura", lines: ["Pink Line"] },
  STP_KDG: { station: "Kadugondanahalli", lines: ["Pink Line"] },
  STP_NGW: { station: "Nagawara", lines: ["Pink Line"] },
};

const LINE_NAMES = {
  "Green Line": GREEN_LINE_STATIONS.map((s) => s.name),
  "Purple Line": PURPLE_LINE_STATIONS.map((s) => s.name),
  "Yellow Line": YELLOW_LINE_STATIONS.map((s) => s.name),
  "Pink Line": PINK_LINE_STATIONS.map((s) => s.name),
};

function lineHexColor(lineName) {
  const low = String(lineName || "").toLowerCase();
  if (low.includes("purple")) return "#7c3aed";
  if (low.includes("yellow")) return "#eab308";
  if (low.includes("pink")) return "#ec4899";
  return "#16a34a";
}

function resolveLocalMetroMeta(stopOrStation) {
  if (!stopOrStation) return null;
  if (STOP_TO_METRO[stopOrStation]) return STOP_TO_METRO[stopOrStation];
  const lines = Object.entries(LINE_NAMES)
    .filter(([, arr]) => arr.includes(stopOrStation))
    .map(([ln]) => ln);
  if (lines.length > 0) return { station: stopOrStation, lines };
  return null;
}

function findLocalShortestMetroPath(boardStation, exitStation) {
  const stationLines = {};
  const adj = new Map();

  const addEdge = (fromKey, toKey, dTr, dHp) => {
    if (!adj.has(fromKey)) adj.set(fromKey, []);
    adj.get(fromKey).push({ to: toKey, dTr, dHp });
  };

  for (const [lineName, arr] of Object.entries(LINE_NAMES)) {
    arr.forEach((st, idx) => {
      if (!stationLines[st]) stationLines[st] = [];
      if (!stationLines[st].includes(lineName)) stationLines[st].push(lineName);
      const curKey = `${st}::${lineName}`;
      if (idx > 0) addEdge(curKey, `${arr[idx - 1]}::${lineName}`, 0, 1);
      if (idx < arr.length - 1) addEdge(curKey, `${arr[idx + 1]}::${lineName}`, 0, 1);
    });
  }

  for (const [st, lns] of Object.entries(stationLines)) {
    if (lns.length > 1) {
      for (const l1 of lns) {
        for (const l2 of lns) {
          if (l1 !== l2) addEdge(`${st}::${l1}`, `${st}::${l2}`, 1, 0);
        }
      }
    }
  }

  const startLines = stationLines[boardStation];
  if (!startLines || !stationLines[exitStation]) return null;

  const dist = new Map();
  const prev = new Map();
  const queue = [];

  for (const ln of startLines) {
    const k = `${boardStation}::${ln}`;
    dist.set(k, [0, 0]);
    prev.set(k, null);
    queue.push({ key: k, tr: 0, hp: 0 });
  }

  const isBetter = (a, b) => !b || a[0] < b[0] || (a[0] === b[0] && a[1] < b[1]);
  let bestEnd = null;

  while (queue.length > 0) {
    queue.sort((a, b) => (a.tr !== b.tr ? a.tr - b.tr : a.hp - b.hp));
    const cur = queue.shift();
    const curD = dist.get(cur.key);
    if (cur.tr > curD[0] || (cur.tr === curD[0] && cur.hp > curD[1])) continue;
    const [st] = cur.key.split("::");
    if (st === exitStation) {
      bestEnd = cur.key;
      break;
    }
    for (const edge of adj.get(cur.key) || []) {
      const cand = [cur.tr + edge.dTr, cur.hp + edge.dHp];
      if (isBetter(cand, dist.get(edge.to))) {
        dist.set(edge.to, cand);
        prev.set(edge.to, cur.key);
        queue.push({ key: edge.to, tr: cand[0], hp: cand[1] });
      }
    }
  }

  if (!bestEnd) return null;

  const trailKeys = [];
  let ptr = bestEnd;
  while (ptr) {
    trailKeys.push(ptr);
    ptr = prev.get(ptr) || null;
  }
  trailKeys.reverse();

  const stations = [];
  const linesUsed = [];
  const interchanges = [];
  for (const k of trailKeys) {
    const [st, ln] = k.split("::");
    if (linesUsed.length === 0 || linesUsed[linesUsed.length - 1] !== ln) {
      linesUsed.push(ln);
      if (stations.length > 0 && stations[stations.length - 1] === st && !interchanges.includes(st)) {
        interchanges.push(st);
      }
    }
    if (stations.length === 0 || stations[stations.length - 1] !== st) {
      stations.push(st);
    }
  }

  const boardLine = linesUsed[0];
  const exitLine = linesUsed[linesUsed.length - 1];
  const needsInterchange = interchanges.length > 0;
  const interchange = interchanges[0] || null;
  const lineSummary = !needsInterchange
    ? boardLine
    : interchanges.length === 1
    ? `${boardLine.replace(" Line", "")} → ${exitLine.replace(" Line", "")} via ${interchange}`
    : linesUsed.map((ln) => ln.replace(" Line", "")).join(" → ");

  return {
    boardLine,
    exitLine,
    stations,
    needsInterchange,
    interchange,
    interchanges,
    transfers: interchanges.length,
    lineSummary,
  };
}

function calcFare(hops) {
  if (hops <= 2) return 10;
  if (hops <= 4) return 20;
  if (hops <= 7) return 30;
  if (hops <= 10) return 40;
  if (hops <= 14) return 50;
  return 60;
}

export function computeLocalMetroFallback(originStopOrStation, destStopOrStation) {
  const o = resolveLocalMetroMeta(originStopOrStation);
  const d = resolveLocalMetroMeta(destStopOrStation);
  if (!o || !d || o.station === d.station) return null;

  const path = findLocalShortestMetroPath(o.station, d.station);
  if (!path) return null;

  const hops = Math.max(1, path.stations.length - 1);
  return {
    board_station: o.station,
    board_line: path.boardLine,
    board_line_color: lineHexColor(path.boardLine),
    exit_station: d.station,
    exit_line: path.exitLine,
    exit_line_color: lineHexColor(path.exitLine),
    interchange: path.interchange,
    interchanges: path.interchanges,
    needs_interchange: path.needsInterchange,
    line_summary: path.lineSummary,
    stations: path.stations,
    station_count: hops,
    eta_mins: Math.max(3, Math.round(hops * 2.5 + path.transfers * 4)),
    fare: calcFare(hops),
    crowded: false,
  };
}

export function filterBilingualPlaces(items, query, { excludeId = null, maxOnEmpty = 8 } = {}) {
  const pool = (items || []).filter((item) => item && item.id !== excludeId);
  const q = String(query || "").trim().toLowerCase();
  if (!q) {
    return pool.slice(0, maxOnEmpty);
  }

  const prefixMatches = [];
  const substringMatches = [];
  for (const item of pool) {
    const en = String(item.name_en || item.name || "").toLowerCase();
    const kn = String(item.name_kn || "").toLowerCase();
    const area = String(item.area || "").toLowerCase();
    const routesStr = Array.isArray(item.routes) ? item.routes.join(" ").toLowerCase() : "";
    const linesStr = Array.isArray(item.lines) ? item.lines.join(" ").toLowerCase() : "";

    if (en.startsWith(q) || kn.startsWith(q)) {
      prefixMatches.push(item);
    } else if (
      en.includes(q) ||
      kn.includes(q) ||
      area.includes(q) ||
      routesStr.includes(q) ||
      linesStr.includes(q)
    ) {
      substringMatches.push(item);
    }
  }
  return [...prefixMatches, ...substringMatches];
}
