const RAW_STOPS = [
  ["STP_BSG", "Basavanagudi", "South Bengaluru", 12.9406, 77.5738, 220, 310],
  ["STP_JYN", "Jayanagar 4th Block", "South Bengaluru", 12.9295, 77.5838, 300, 390],
  ["STP_BSK", "Banashankari", "South-West Bengaluru", 12.9255, 77.5468, 120, 440],
  ["STP_SLK", "Silk Board", "South-East ORR", 12.9177, 77.6238, 490, 460],
  ["STP_KRM", "Koramangala", "South-East Bengaluru", 12.9352, 77.6245, 480, 330],
  ["STP_MAJ", "Majestic", "Central Bengaluru", 12.9767, 77.5713, 180, 120],
  ["STP_IND", "Indiranagar", "East Bengaluru", 12.9784, 77.6408, 560, 140],
  ["STP_MRT", "Marathahalli", "East ORR", 12.9592, 77.6974, 760, 250],
  ["STP_YPR", "Yeshwantpur TTMC", "North-West Bengaluru", 13.0233, 77.5504, 150, 60],
  ["STP_HBL", "Hebbal", "North Bengaluru", 13.0358, 77.597, 340, 55],
  ["STP_MGR", "MG Road", "Central Bengaluru", 12.9756, 77.6066, 350, 175],
  ["STP_SHV", "Shivajinagar", "Central Bengaluru", 12.9857, 77.6057, 395, 110],
  ["STP_VJN", "Vijayanagar", "West Bengaluru", 12.9707, 77.5374, 75, 200],
  ["STP_KNG", "Kengeri TTMC", "South-West Bengaluru", 12.908, 77.4765, 65, 355],
  ["STP_KRP", "KR Puram", "East Bengaluru", 12.9999, 77.6776, 685, 105],
  ["STP_WFD", "Whitefield ITPL", "Far East Bengaluru", 12.9852, 77.7365, 825, 165],
  ["STP_ECY", "Electronic City", "South-East Bengaluru", 12.8452, 77.6602, 665, 440],
  ["STP_RVR", "RV Road Metro", "Yellow Corridor", 12.9214, 77.58, 295, 415],
  ["STP_RGD", "Ragigudda Temple", "Yellow Corridor", 12.9173, 77.5907, 335, 410],
  ["STP_BTM", "BTM Layout 2nd Stage", "Yellow Corridor", 12.9166, 77.6101, 435, 430],
  ["STP_UDP", "Udupi Garden", "Yellow Corridor", 12.9168, 77.6155, 465, 440],
  ["STP_SLK_JNC", "Central Silk Board Junction", "Yellow Corridor", 12.9177, 77.6248, 515, 445],
  ["STP_RPN", "Roopena Agrahara", "Yellow Corridor", 12.9095, 77.6245, 520, 458],
  ["STP_BMH", "Bommanahalli", "Yellow Corridor", 12.9016, 77.6238, 525, 472],
  ["STP_GRV", "Garvebhavipalya", "Yellow Corridor", 12.8975, 77.6305, 545, 482],
  ["STP_HGS", "Hongasandra", "Yellow Corridor", 12.8935, 77.6285, 555, 462],
  ["STP_KDL", "Kudlu Gate", "Yellow Corridor", 12.8856, 77.641, 575, 475],
  ["STP_SNG", "Singasandra", "Yellow Corridor", 12.878, 77.649, 595, 485],
  ["STP_HSR", "Hosa Road Junction", "Yellow Corridor", 12.869, 77.6545, 612, 468],
  ["STP_BRT", "Beratena Agrahara", "Yellow Corridor", 12.8588, 77.6615, 630, 482],
  ["STP_KNP", "Konappana Agrahara", "Yellow Corridor", 12.8485, 77.665, 648, 486],
  ["STP_EC1", "Electronic City Phase 1", "Yellow Corridor", 12.8452, 77.6602, 665, 456],
  ["STP_EC2", "Electronic City Phase 2", "Yellow Corridor", 12.8388, 77.678, 718, 468],
  ["STP_HSK", "Huskur Gate", "Yellow Corridor", 12.828, 77.6845, 745, 482],
  ["STP_HBG", "Hebbagodi", "Yellow Corridor", 12.8195, 77.6905, 772, 472],
  ["STP_BMD", "Bommasandra Industrial Area", "Yellow Corridor", 12.8085, 77.696, 805, 482],
  ["STP_KLN", "Kalena Agrahara", "Pink Corridor", 12.8742, 77.596, 360, 486],
  ["STP_GTG", "Gottigere", "Pink Corridor", 12.8645, 77.5895, 325, 486],
  ["STP_HLM", "Hulimavu Gate", "Pink Corridor", 12.881, 77.599, 365, 462],
  ["STP_ARK", "Arekere Gate", "Pink Corridor", 12.8885, 77.6005, 370, 446],
  ["STP_IMB", "IIMB Bannerghatta Road", "Pink Corridor", 12.8958, 77.6022, 375, 430],
  ["STP_BLK", "Bilekahalli", "Pink Corridor", 12.9005, 77.6045, 405, 420],
  ["STP_JPN4", "JP Nagar 4th Phase", "Pink Corridor", 12.9055, 77.601, 378, 405],
  ["STP_JYD", "Jayadeva Hospital", "Pink Corridor", 12.9166, 77.6001, 385, 382],
  ["STP_TVR", "Tavarekere", "Pink Corridor", 12.9278, 77.603, 386, 358],
  ["STP_DRY", "Dairy Circle", "Pink Corridor", 12.9368, 77.6035, 388, 332],
  ["STP_WLS", "Wilson Garden", "Pink Corridor", 12.9465, 77.598, 365, 305],
  ["STP_LKS", "Lakkasandra", "Pink Corridor", 12.9448, 77.602, 390, 286],
  ["STP_LNG", "Langford Town", "Pink Corridor", 12.957, 77.601, 375, 255],
  ["STP_RCH", "Richmond Circle", "Pink Corridor", 12.9665, 77.5985, 358, 215],
  ["STP_SHV_BUS", "Shivajinagar Bus Station", "Pink Corridor", 12.9857, 77.6047, 422, 130],
  ["STP_CNT", "Bangalore Cantonment", "Pink Corridor", 12.9935, 77.599, 405, 92],
  ["STP_PTT", "Pottery Town", "Pink Corridor", 13.0018, 77.6075, 425, 82],
  ["STP_TNR", "Tannery Road", "Pink Corridor", 13.0098, 77.612, 448, 72],
  ["STP_VNK", "Venkateshpura", "Pink Corridor", 13.018, 77.6155, 462, 64],
  ["STP_KDG", "Kadugondanahalli", "Pink Corridor", 13.0285, 77.6165, 478, 54],
  ["STP_NGW", "Nagawara Junction", "Pink Corridor", 13.0445, 77.62, 495, 46],
];

const RAW_ROUTES = [
  ["RT_201R", "201-R", "Banashankari – Jayanagar – Koramangala – Indiranagar", ["STP_BSK", "STP_JYN", "STP_KRM", "STP_IND"]],
  ["RT_500D", "500-D", "Silk Board – Koramangala – Indiranagar – Marathahalli", ["STP_SLK", "STP_KRM", "STP_IND", "STP_MRT"]],
  ["RT_335E", "335-E", "Majestic – Basavanagudi – Indiranagar – Marathahalli", ["STP_MAJ", "STP_BSG", "STP_IND", "STP_MRT"]],
  ["RT_V500C", "V-500C", "Banashankari – Basavanagudi – Silk Board – Marathahalli", ["STP_BSK", "STP_BSG", "STP_SLK", "STP_MRT"]],
  ["RT_210N", "210-N", "Kengeri – Vijayanagar – Majestic – Shivajinagar", ["STP_KNG", "STP_VJN", "STP_MAJ", "STP_SHV"]],
  ["RT_600F", "600-F", "Banashankari – Silk Board – Electronic City", ["STP_BSK", "STP_SLK", "STP_ECY"]],
  ["RT_G4", "G-4", "MG Road – Basavanagudi – Jayanagar – Banashankari", ["STP_MGR", "STP_BSG", "STP_JYN", "STP_BSK"]],
  ["RT_KIA9", "KIA-9", "Majestic – Hebbal – KR Puram – Whitefield ITPL", ["STP_MAJ", "STP_HBL", "STP_KRP", "STP_WFD"]],
  ["RT_401K", "401-K", "Kengeri – Vijayanagar – Yeshwantpur – Hebbal", ["STP_KNG", "STP_VJN", "STP_YPR", "STP_HBL"]],
  ["RT_MF5", "MF-5", "Indiranagar – KR Puram – Marathahalli – Whitefield ITPL", ["STP_IND", "STP_KRP", "STP_MRT", "STP_WFD"]],
  ["RT_356CW", "356CW", "Banashankari – RV Road – Jayadeva – Silk Board – Electronic City – Bommasandra", ["STP_BSK", "STP_RVR", "STP_RGD", "STP_JYD", "STP_BTM", "STP_SLK_JNC", "STP_RPN", "STP_BMH", "STP_GRV", "STP_HGS", "STP_KDL", "STP_SNG", "STP_HSR", "STP_BRT", "STP_KNP", "STP_EC1", "STP_EC2", "STP_HSK", "STP_HBG", "STP_BMD"]],
  ["RT_365", "365", "Majestic – Richmond Circle – Langford Town – Dairy Circle – Jayadeva – Gottigere", ["STP_MAJ", "STP_RCH", "STP_LNG", "STP_WLS", "STP_LKS", "STP_DRY", "STP_TVR", "STP_JYD", "STP_JPN4", "STP_BLK", "STP_IMB", "STP_ARK", "STP_HLM", "STP_KLN", "STP_GTG"]],
  ["RT_366", "366", "Shivajinagar – MG Road – Richmond Circle – Dairy Circle – Jayadeva – Gottigere", ["STP_SHV_BUS", "STP_MGR", "STP_RCH", "STP_LNG", "STP_DRY", "STP_JYD", "STP_IMB", "STP_HLM", "STP_KLN", "STP_GTG"]],
  ["RT_500CA", "500CA", "Hebbal – Nagawara – KR Puram – Marathahalli – Central Silk Board – Udupi Garden – RV Road", ["STP_HBL", "STP_NGW", "STP_KRP", "STP_MRT", "STP_SLK", "STP_SLK_JNC", "STP_UDP", "STP_BTM", "STP_JYD", "STP_RVR"]],
  ["RT_G3", "G-3", "MG Road – Richmond Circle – Langford Town – Koramangala – Silk Board – Electronic City", ["STP_MGR", "STP_RCH", "STP_LNG", "STP_KRM", "STP_SLK", "STP_SLK_JNC", "STP_BRT", "STP_KNP", "STP_EC1", "STP_EC2"]],
  ["RT_290E", "290E", "Shivajinagar – Cantonment – Pottery Town – Tannery Road – Venkateshpura – Nagawara – Hebbal", ["STP_SHV_BUS", "STP_SHV", "STP_CNT", "STP_PTT", "STP_TNR", "STP_VNK", "STP_KDG", "STP_NGW", "STP_HBL"]],
  ["RT_MF12", "MF-12", "RV Road – Jayadeva – Udupi Garden – Silk Board – Bommanahalli – Hosa Road – Electronic City", ["STP_RVR", "STP_RGD", "STP_JYD", "STP_BTM", "STP_UDP", "STP_SLK_JNC", "STP_RPN", "STP_BMH", "STP_HGS", "STP_KDL", "STP_SNG", "STP_HSR", "STP_ECY", "STP_EC1"]],
  ["RT_342F", "342F", "Koramangala – Tavarekere – Dairy Circle – Jayadeva – Bilekahalli – Banashankari", ["STP_KRM", "STP_TVR", "STP_DRY", "STP_JYD", "STP_BLK", "STP_JPN4", "STP_BSK", "STP_RVR"]],
];

export function createFallbackOverview() {
  const stops = RAW_STOPS.map(([stop_id, name, area, lat, lon, graph_x, graph_y]) => ({
    stop_id,
    name,
    area,
    lat,
    lon,
    graph_x,
    graph_y,
    waiting_count: 0,
    surge_rate: 0,
    comm_status: "ONLINE",
  }));

  const routes = RAW_ROUTES.map(([route_id, route_code, route_name, ordered_stop_ids]) => ({
    route_id,
    route_code,
    route_name,
    ordered_stop_ids,
  }));

  const edgeMap = new Map();
  for (const rt of routes) {
    const sids = rt.ordered_stop_ids;
    for (let i = 0; i < sids.length - 1; i++) {
      const a = sids[i];
      const b = sids[i + 1];
      const key = a < b ? `${a}|${b}` : `${b}|${a}`;
      if (!edgeMap.has(key)) {
        edgeMap.set(key, {
          from_stop_id: a,
          to_stop_id: b,
          flow_weight: 30,
          routes: [rt.route_code],
          comm_failed: false,
        });
      } else if (!edgeMap.get(key).routes.includes(rt.route_code)) {
        edgeMap.get(key).routes.push(rt.route_code);
      }
    }
  }

  const buses = routes.map((rt, idx) => {
    const num = 101 + idx;
    const sids = rt.ordered_stop_ids;
    const occ = 20 + ((idx * 7) % 30);
    return {
      bus_id: `BUS_${num}`,
      reg_no: `KA-01-F-${num}`,
      assigned_route_id: rt.route_id,
      route_id: rt.route_id,
      route_code: rt.route_code,
      route_name: rt.route_name,
      capacity: 60,
      current_stop_id: sids[0],
      next_stop_id: sids[1] || sids[0],
      segment_progress: 0.35,
      direction: "FORWARD",
      sensor_occupancy: occ,
      ticket_occupancy: occ,
      free_seats: 60 - occ,
      past_route_stops: [sids[0]],
      expected_route_stops: sids.slice(1),
      proposed_route_stops: null,
      stops: sids,
      current_path: sids,
      status: "IN_TRANSIT",
      dispatch_assignment: null,
      completed_trip: null,
    };
  });

  return {
    stops,
    routes,
    edges: Array.from(edgeMap.values()),
    buses,
    recommendations: [],
    reconciliation_alerts: [],
    passenger_requests: [],
    kpis: {
      total_waiting: 0,
      active_fleet: buses.length,
      avg_wait_min: 0.0,
    },
  };
}
