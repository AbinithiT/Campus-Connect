// Internal Kongu Engineering College pedestrian footpath graph (Dijkstra shortest path).
// Uses verified OpenStreetMap building centroids & real internal walkway junctions so routes
// cut directly across campus paths (Library → Auditorium → ECE → Cafe → IT Block) instead of
// always looping around the outer main road.

import { haversineMeters } from "../components/KecCampusMap";

const CAMPUS_NODES = {
  // West / Main Road & Mechanical
  POLY: { lat: 11.2719, lng: 77.6011, label: "Kongu Polytechnic College" },
  MECH: { lat: 11.2705082, lng: 77.6037841, label: "Mechanical & Mechatronics Block" },
  CONV: { lat: 11.2728869, lng: 77.6021706, label: "Kongu Convention Centre" },
  H_KARTHICK: { lat: 11.2758734, lng: 77.6041099, label: "Karthick Hostel" },
  J_SW: { lat: 11.27012, lng: 77.60465, label: "South Campus Road" },
  J_W_CONV: { lat: 11.27312, lng: 77.60508, label: "Convention Avenue Junction" },

  // Central South (Library & Boys Hostels)
  LIB: { lat: 11.2709624, lng: 77.6052846, label: "Central Library" },
  SINGLES: { lat: 11.2711816, lng: 77.6062048, label: "Single's Canteen" },
  H_VALLUVAR: { lat: 11.2697141, lng: 77.6056967, label: "Valluvar Hostel" },
  H_BHARATHI: { lat: 11.2697313, lng: 77.6063996, label: "Bharathi Hostel" },
  H_DHEERAN: { lat: 11.2713300, lng: 77.6066915, label: "Dheeran Hostel" },
  H_KAMBAN: { lat: 11.2710216, lng: 77.6078881, label: "Kamban Hostel" },
  H_ILANGO: { lat: 11.2709327, lng: 77.6085176, label: "Ilango Hostel" },
  H_PONNAR: { lat: 11.2719108, lng: 77.6082434, label: "Ponnar & Sankar Hostel" },

  // Core Academic Plaza (ECE, Auditorium, Parking, Cafe, Chem, Food Court)
  J_LIB_N: { lat: 11.27168, lng: 77.60552, label: "Library – ECE Walkway" },
  ECE: { lat: 11.2722068, lng: 77.6054429, label: "ECE Block" },
  PARK_S: { lat: 11.2719816, lng: 77.6059391, label: "South Parking (Auditorium)" },
  AUDI: { lat: 11.2723663, lng: 77.6059717, label: "Maharaja Auditorium" },
  J_AUDI_E: { lat: 11.27232, lng: 77.60656, label: "Auditorium East Footpath" },
  CAFE: { lat: 11.2726542, lng: 77.6068109, label: "Campus Cafe" },
  CHEM: { lat: 11.2724806, lng: 77.6073495, label: "Chemical & Food Tech Block" },
  FOOD: { lat: 11.2726352, lng: 77.6067879, label: "Food Court / Main Canteen" },
  BUS_STAND: { lat: 11.2734046, lng: 77.6082552, label: "KEC Bus Stand" },
  PARK_N: { lat: 11.2731863, lng: 77.6057829, label: "Central Parking" },

  // North Academic Corridor (IT, Admin, EEE, S&H, MBA/MCA)
  IT: { lat: 11.2734331, lng: 77.6068991, label: "IT Block" },
  J_IT_NW: { lat: 11.27378, lng: 77.60662, label: "IT – Admin Walkway" },
  ADMIN: { lat: 11.2742860, lng: 77.6070515, label: "Admin Block" },
  EEE: { lat: 11.2743400, lng: 77.6077238, label: "EEE Block" },
  SNH: { lat: 11.2748967, lng: 77.6077750, label: "S&H Block" },
  MBA: { lat: 11.2754334, lng: 77.6083271, label: "MBA / MCA Complex" },
};

// Undirected internal walkways & connecting campus lanes
const CAMPUS_EDGES = [
  // West & Convention connections
  ["POLY", "CONV"],
  ["POLY", "MECH"],
  ["CONV", "J_W_CONV"],
  ["H_KARTHICK", "J_W_CONV"],
  ["H_KARTHICK", "ADMIN"],
  ["J_W_CONV", "PARK_N"],
  ["J_W_CONV", "ECE"],
  ["MECH", "J_SW"],
  ["MECH", "LIB"],

  // South hostel & library paths
  ["J_SW", "LIB"],
  ["J_SW", "H_VALLUVAR"],
  ["H_VALLUVAR", "H_BHARATHI"],
  ["H_VALLUVAR", "LIB"],
  ["H_BHARATHI", "SINGLES"],
  ["LIB", "SINGLES"],
  ["LIB", "J_LIB_N"],
  ["SINGLES", "PARK_S"],
  ["SINGLES", "H_DHEERAN"],
  ["H_DHEERAN", "J_AUDI_E"],
  ["H_DHEERAN", "H_KAMBAN"],
  ["H_KAMBAN", "H_ILANGO"],
  ["H_KAMBAN", "H_PONNAR"],
  ["H_ILANGO", "H_PONNAR"],
  ["H_PONNAR", "CHEM"],

  // Central academic shortcuts (ECE ↔ Auditorium ↔ Cafe ↔ Food Court ↔ IT)
  ["J_LIB_N", "ECE"],
  ["J_LIB_N", "PARK_S"],
  ["ECE", "AUDI"],
  ["ECE", "PARK_N"],
  ["PARK_S", "AUDI"],
  ["AUDI", "J_AUDI_E"],
  ["AUDI", "PARK_N"],
  ["J_AUDI_E", "CAFE"],
  ["J_AUDI_E", "CHEM"],
  ["CAFE", "FOOD"],
  ["CAFE", "CHEM"],
  ["CHEM", "FOOD"],
  ["PARK_N", "FOOD"],
  ["PARK_N", "IT"],
  ["PARK_N", "J_IT_NW"],
  ["FOOD", "IT"],

  // North corridor (IT ↔ Admin ↔ EEE ↔ S&H ↔ MBA/MCA ↔ Bus Stand)
  ["IT", "J_IT_NW"],
  ["IT", "EEE"],
  ["IT", "CHEM"],
  ["IT", "BUS_STAND"],
  ["BUS_STAND", "EEE"],
  ["BUS_STAND", "CHEM"],
  ["BUS_STAND", "H_PONNAR"],
  ["J_IT_NW", "ADMIN"],
  ["ADMIN", "EEE"],
  ["ADMIN", "SNH"],
  ["EEE", "SNH"],
  ["SNH", "MBA"],
];

function bearingDeg(a, b) {
  const toRad = (d) => (d * Math.PI) / 180;
  const toDeg = (r) => (r * 180) / Math.PI;
  const dLng = toRad(b[1] - a[1]);
  const lat1 = toRad(a[0]);
  const lat2 = toRad(b[0]);
  const y = Math.sin(dLng) * Math.cos(lat2);
  const x =
    Math.cos(lat1) * Math.sin(lat2) -
    Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLng);
  return (toDeg(Math.atan2(y, x)) + 360) % 360;
}

function compassDirection(deg) {
  const dirs = ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"];
  return dirs[Math.round(deg / 45) % 8];
}

function formatDistance(meters) {
  if (meters < 1000) return `${Math.max(1, Math.round(meters))} m`;
  return `${(meters / 1000).toFixed(2)} km`;
}

function nearestCampusNode(latLng) {
  let bestKey = null;
  let bestDist = Infinity;
  for (const [key, n] of Object.entries(CAMPUS_NODES)) {
    const d = haversineMeters(latLng, [n.lat, n.lng]);
    if (d < bestDist) {
      bestDist = d;
      bestKey = key;
    }
  }
  return { key: bestKey, dist: bestDist };
}

function dijkstraPath(startKey, endKey) {
  const adj = {};
  for (const key of Object.keys(CAMPUS_NODES)) adj[key] = [];
  for (const [u, v] of CAMPUS_EDGES) {
    const w = haversineMeters(
      [CAMPUS_NODES[u].lat, CAMPUS_NODES[u].lng],
      [CAMPUS_NODES[v].lat, CAMPUS_NODES[v].lng]
    );
    adj[u].push([v, w]);
    adj[v].push([u, w]);
  }

  const dist = {};
  const prev = {};
  const visited = new Set();
  for (const key of Object.keys(CAMPUS_NODES)) dist[key] = Infinity;
  dist[startKey] = 0;

  while (true) {
    let curr = null;
    let best = Infinity;
    for (const key of Object.keys(CAMPUS_NODES)) {
      if (!visited.has(key) && dist[key] < best) {
        best = dist[key];
        curr = key;
      }
    }
    if (!curr || curr === endKey) break;
    visited.add(curr);
    for (const [nxt, w] of adj[curr]) {
      if (dist[curr] + w < dist[nxt]) {
        dist[nxt] = dist[curr] + w;
        prev[nxt] = curr;
      }
    }
  }

  const path = [];
  let c = endKey;
  while (c) {
    path.unshift(c);
    c = prev[c];
  }
  return path.length > 0 && path[0] === startKey ? path : [startKey, endKey];
}

function buildStepsFromWaypoints(points) {
  const steps = [];
  let totalDist = 0;

  for (let i = 0; i < points.length - 1; i++) {
    const a = points[i];
    const b = points[i + 1];
    const segDist = haversineMeters([a.lat, a.lng], [b.lat, b.lng]);
    if (segDist < 3) continue;
    totalDist += segDist;

    const brg = bearingDeg([a.lat, a.lng], [b.lat, b.lng]);

    if (steps.length === 0) {
      steps.push({
        text: `Head ${compassDirection(brg)} toward ${b.label} (${formatDistance(segDist)})`,
        symbol: "↑",
        distanceMeters: segDist,
        distanceLabel: formatDistance(segDist),
        location: [a.lat, a.lng],
        type: "depart",
        modifier: "",
      });
    } else {
      const prevA = points[i - 1];
      const prevBrg = bearingDeg([prevA.lat, prevA.lng], [a.lat, a.lng]);
      let delta = ((brg - prevBrg + 540) % 360) - 180; // -180..180, positive = right
      const absDelta = Math.abs(delta);

      let action = "Continue straight";
      let symbol = "↑";
      if (absDelta >= 130) {
        action = delta > 0 ? "Take a sharp right" : "Take a sharp left";
        symbol = delta > 0 ? "↱" : "↰";
      } else if (absDelta >= 48) {
        action = delta > 0 ? "Turn right" : "Turn left";
        symbol = delta > 0 ? "→" : "←";
      } else if (absDelta >= 18) {
        action = delta > 0 ? "Bear slight right" : "Bear slight left";
        symbol = delta > 0 ? "↗" : "↖";
      }

      steps.push({
        text: `${action} toward ${b.label} (${formatDistance(segDist)})`,
        symbol,
        distanceMeters: segDist,
        distanceLabel: formatDistance(segDist),
        location: [a.lat, a.lng],
        type: "turn",
        modifier: "",
      });
    }
  }

  const dest = points[points.length - 1];
  steps.push({
    text: `Arrive at ${dest.label}`,
    symbol: "●",
    distanceMeters: 0,
    distanceLabel: "",
    location: [dest.lat, dest.lng],
    type: "arrive",
    modifier: "",
  });

  return { steps, totalDist };
}

export function computeCampusShortestPath(originLatLng, destLatLng, destLabel = "destination") {
  const startNear = nearestCampusNode(originLatLng);
  const endNear = nearestCampusNode(destLatLng);

  // Only use the internal KEC graph when both points are inside/near campus (< 320m from a campus node)
  if (startNear.dist > 320 || endNear.dist > 320) {
    return null;
  }

  const nodeKeys = dijkstraPath(startNear.key, endNear.key);
  const rawPoints = [
    { lat: originLatLng[0], lng: originLatLng[1], label: "start" },
    ...nodeKeys.map((k) => ({ ...CAMPUS_NODES[k] })),
    { lat: destLatLng[0], lng: destLatLng[1], label: destLabel },
  ];

  // Deduplicate adjacent points closer than 8m
  const points = rawPoints.filter((pt, idx) => {
    if (idx === 0) return true;
    const prev = rawPoints[idx - 1];
    return haversineMeters([prev.lat, prev.lng], [pt.lat, pt.lng]) >= 8;
  });
  if (points.length < 2) {
    points.push({ lat: destLatLng[0], lng: destLatLng[1], label: destLabel });
  }

  const { steps, totalDist } = buildStepsFromWaypoints(points);
  const latLngs = points.map((p) => [p.lat, p.lng]);

  return {
    latLngs,
    distanceMeters: totalDist,
    distanceLabel: formatDistance(totalDist),
    durationMinutes: Math.max(1, Math.ceil(totalDist / 75)),
    steps,
    source: "KEC Campus Footpaths (Shortest Shortcut)",
  };
}
