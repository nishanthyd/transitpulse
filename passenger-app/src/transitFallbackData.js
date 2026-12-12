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
];

export const GREEN_LINE_STATIONS = [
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
];

export const PURPLE_LINE_STATIONS = [
  { name: "Challaghatta", line: "Purple", lat: 12.9056, lon: 77.4545, interchange: false },
  { name: "Kengeri", line: "Purple", lat: 12.908, lon: 77.4765, interchange: false },
  { name: "Vijayanagar", line: "Purple", lat: 12.9707, lon: 77.5374, interchange: false },
  { name: "Magadi Road", line: "Purple", lat: 12.9756, lon: 77.5553, interchange: false },
  { name: "Majestic", line: "Purple", lat: 12.9767, lon: 77.5713, interchange: true },
  { name: "Vidhana Soudha", line: "Purple", lat: 12.9796, lon: 77.5906, interchange: false },
  { name: "Cubbon Park", line: "Purple", lat: 12.9809, lon: 77.5975, interchange: false },
  { name: "MG Road", line: "Purple", lat: 12.9756, lon: 77.6066, interchange: false },
  { name: "Trinity", line: "Purple", lat: 12.973, lon: 77.617, interchange: false },
  { name: "Indiranagar", line: "Purple", lat: 12.9784, lon: 77.6387, interchange: false },
  { name: "Baiyappanahalli", line: "Purple", lat: 12.9907, lon: 77.6524, interchange: false },
  { name: "KR Pura", line: "Purple", lat: 12.9999, lon: 77.6776, interchange: false },
  { name: "Whitefield (Kadugodi)", line: "Purple", lat: 12.9956, lon: 77.7574, interchange: false },
];

export const STOP_TO_METRO = {
  STP_MAJ: { station: "Majestic", lines: ["Purple Line", "Green Line"] },
  STP_BSG: { station: "National College", lines: ["Green Line"] },
  STP_JYN: { station: "Jayanagar", lines: ["Green Line"] },
  STP_BSK: { station: "Banashankari", lines: ["Green Line"] },
  STP_IND: { station: "Indiranagar", lines: ["Purple Line"] },
  STP_YPR: { station: "Yeshwantpur", lines: ["Green Line"] },
  STP_VJN: { station: "Vijayanagar", lines: ["Purple Line"] },
  STP_KNG: { station: "Kengeri", lines: ["Purple Line"] },
  STP_MGR: { station: "MG Road", lines: ["Purple Line"] },
  STP_SHV: { station: "Cubbon Park", lines: ["Purple Line"] },
  STP_KRP: { station: "KR Pura", lines: ["Purple Line"] },
  STP_WFD: { station: "Whitefield (Kadugodi)", lines: ["Purple Line"] },
};

const LINE_NAMES = {
  "Green Line": GREEN_LINE_STATIONS.map((s) => s.name),
  "Purple Line": PURPLE_LINE_STATIONS.map((s) => s.name),
};

function sliceLine(lineName, fromSt, toSt) {
  const arr = LINE_NAMES[lineName] || [];
  const i1 = arr.indexOf(fromSt);
  const i2 = arr.indexOf(toSt);
  if (i1 < 0 || i2 < 0) return [];
  return i1 <= i2 ? arr.slice(i1, i2 + 1) : arr.slice(i2, i1 + 1).reverse();
}

function calcFare(hops) {
  if (hops <= 2) return 10;
  if (hops <= 4) return 20;
  if (hops <= 7) return 30;
  if (hops <= 10) return 40;
  if (hops <= 14) return 50;
  return 60;
}

export function computeLocalMetroFallback(originStopId, destStopId) {
  const o = STOP_TO_METRO[originStopId];
  const d = STOP_TO_METRO[destStopId];
  if (!o || !d || o.station === d.station) return null;

  const shared = o.lines.find((ln) => d.lines.includes(ln));
  let boardLine;
  let exitLine;
  let stations;
  let needsInterchange = false;
  let interchange = null;
  let lineSummary;

  if (shared) {
    boardLine = shared;
    exitLine = shared;
    stations = sliceLine(shared, o.station, d.station);
    lineSummary = shared;
  } else {
    boardLine = o.lines[0];
    exitLine = d.lines[0];
    const leg1 = sliceLine(boardLine, o.station, "Majestic");
    const leg2 = sliceLine(exitLine, "Majestic", d.station);
    stations = [...leg1, ...leg2.slice(1)];
    needsInterchange = true;
    interchange = "Majestic";
    lineSummary = `${boardLine.replace(" Line", "")} → ${exitLine.replace(" Line", "")} via Majestic`;
  }

  const hops = Math.max(1, stations.length - 1);
  return {
    board_station: o.station,
    board_line: boardLine,
    board_line_color: boardLine.includes("Purple") ? "#9333ea" : "#16a34a",
    exit_station: d.station,
    exit_line: exitLine,
    exit_line_color: exitLine.includes("Purple") ? "#9333ea" : "#16a34a",
    interchange,
    needs_interchange: needsInterchange,
    line_summary: lineSummary,
    stations,
    station_count: hops,
    eta_mins: Math.max(3, Math.round(hops * 2.5 + (needsInterchange ? 4 : 0))),
    fare: calcFare(hops),
    crowded: false,
  };
}
