// Free pedestrian turn-by-turn routing combining:
// 1. Internal KEC campus footpath Dijkstra graph (cuts through inside-campus walkways)
// 2. OpenRouteService foot-walking (primary external road router, preference: shortest)
// 3. OpenStreetMap OSRM pedestrian fallback
// Automatically picks whichever valid route is SHORTER in meters.

import { computeCampusShortestPath } from "./campusWalkGraph";

const ORS_FOOT_URL = "https://api.openrouteservice.org/v2/directions/foot-walking/geojson";

const OSRM_FOOT_ENDPOINTS = [
  "https://routing.openstreetmap.de/routed-foot/route/v1/foot",
  "https://router.project-osrm.org/route/v1/foot",
];

function formatDistance(meters) {
  if (!Number.isFinite(meters)) return "";
  if (meters < 1000) return `${Math.max(1, Math.round(meters))} m`;
  return `${(meters / 1000).toFixed(2)} km`;
}

function orsManeuverSymbol(type) {
  switch (type) {
    case 0:
      return "←"; // Left
    case 1:
      return "→"; // Right
    case 2:
      return "↰"; // Sharp left
    case 3:
      return "↱"; // Sharp right
    case 4:
    case 12:
      return "↖"; // Slight left / Keep left
    case 5:
    case 13:
      return "↗"; // Slight right / Keep right
    case 6:
    case 11:
      return "↑"; // Straight / Depart
    case 7:
    case 8:
      return "↻"; // Roundabout
    case 9:
      return "↺"; // U-turn
    case 10:
      return "●"; // Goal
    default:
      return "↑";
  }
}

function osrmManeuverSymbol(type, modifier = "") {
  if (type === "arrive") return "●";
  if (type === "depart") return "↑";
  if (modifier.includes("sharp left")) return "↰";
  if (modifier.includes("slight left")) return "↖";
  if (modifier.includes("left")) return "←";
  if (modifier.includes("sharp right")) return "↱";
  if (modifier.includes("slight right")) return "↗";
  if (modifier.includes("right")) return "→";
  if (modifier.includes("uturn")) return "↺";
  return "↑";
}

function formatOsrmStep(step) {
  const m = step.maneuver || {};
  const type = m.type || "";
  const mod = m.modifier || "";
  const street = step.name && step.name.trim() ? ` onto ${step.name.trim()}` : "";
  const stayStreet = step.name && step.name.trim() ? ` on ${step.name.trim()}` : "";
  const distText = step.distance > 0 ? ` (${formatDistance(step.distance)})` : "";

  let text = "";
  if (type === "depart") {
    const dir = mod ? ` ${mod}` : "";
    text = `Head${dir}${stayStreet}${distText}`;
  } else if (type === "arrive") {
    const side = mod === "left" || mod === "right" ? ` on your ${mod}` : "";
    text = `Arrive at destination${side}`;
  } else if (
    type === "turn" ||
    type === "end of road" ||
    type === "fork" ||
    type === "off ramp" ||
    type === "on ramp"
  ) {
    const action =
      mod === "slight left"
        ? "Bear slight left"
        : mod === "slight right"
          ? "Bear slight right"
          : mod === "sharp left"
            ? "Take a sharp left"
            : mod === "sharp right"
              ? "Take a sharp right"
              : mod === "uturn"
                ? "Make a U-turn"
                : mod
                  ? `Turn ${mod}`
                  : "Continue";
    text = `${action}${street}${distText}`;
  } else if (type === "roundabout" || type === "rotary") {
    const exit = m.exit ? `Take exit ${m.exit}` : "Enter roundabout";
    text = `${exit}${street}${distText}`;
  } else if (type === "continue" || type === "new name") {
    if (mod === "slight left" || mod === "slight right") {
      text = `Keep ${mod}${stayStreet}${distText}`;
    } else if (mod === "left" || mod === "right") {
      text = `Turn ${mod}${street}${distText}`;
    } else {
      text = `Continue straight${stayStreet}${distText}`;
    }
  } else {
    const label = mod ? `Keep ${mod}` : "Continue";
    text = `${label}${stayStreet}${distText}`;
  }

  return {
    text,
    symbol: osrmManeuverSymbol(type, mod),
    distanceMeters: Math.round(step.distance || 0),
    distanceLabel: formatDistance(step.distance || 0),
    location: m.location ? [m.location[1], m.location[0]] : null,
    type,
    modifier: mod,
  };
}

async function fetchOrsWalkingRoute(originLatLng, destLatLng, apiKey, signal) {
  const [oLat, oLng] = originLatLng;
  const [dLat, dLng] = destLatLng;

  const res = await fetch(ORS_FOOT_URL, {
    method: "POST",
    signal,
    headers: {
      Authorization: apiKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      coordinates: [
        [oLng, oLat],
        [dLng, dLat],
      ],
      preference: "shortest",
      instructions: true,
      instructions_format: "text",
      units: "m",
    }),
  });

  if (!res.ok) {
    throw new Error(`OpenRouteService responded with ${res.status}`);
  }

  const data = await res.json();
  const feature = data.features?.[0];
  if (!feature) {
    throw new Error("No walking route returned by OpenRouteService.");
  }

  const coords = feature.geometry?.coordinates || [];
  const latLngs = coords.map(([lng, lat]) => [lat, lng]);
  const summary = feature.properties?.summary || {};
  const segments = feature.properties?.segments || [];
  const rawSteps = segments.flatMap((seg) => seg.steps || []);

  const steps = rawSteps.map((s) => {
    const wpIdx = s.way_points?.[0];
    const coord = wpIdx != null && latLngs[wpIdx] ? latLngs[wpIdx] : null;
    const isArrive = s.type === 10;
    const isDepart = s.type === 11;
    return {
      text: s.instruction || "Continue along path",
      symbol: orsManeuverSymbol(s.type),
      distanceMeters: Math.round(s.distance || 0),
      distanceLabel: formatDistance(s.distance || 0),
      location: coord,
      type: isArrive ? "arrive" : isDepart ? "depart" : "turn",
      modifier: "",
    };
  });

  const distanceMeters = Math.round(summary.distance || 0);
  const durationMinutes = Math.max(1, Math.ceil(distanceMeters / 75));

  return {
    latLngs,
    distanceMeters,
    distanceLabel: formatDistance(distanceMeters),
    durationMinutes,
    steps,
    source: "OpenRouteService (Shortest Walking Path)",
  };
}

async function fetchWithTimeout(url, options, timeoutMs = 5000) {
  const controller = new AbortController();
  const externalSignal = options?.signal;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) throw new DOMException("Aborted", "AbortError");
    externalSignal.addEventListener("abort", onExternalAbort, { once: true });
  }
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

async function fetchOsrmWalkingRoute(originLatLng, destLatLng, signal) {
  const [oLat, oLng] = originLatLng;
  const [dLat, dLng] = destLatLng;
  const coordsParam = `${oLng},${oLat};${dLng},${dLat}`;

  let lastError = null;
  for (const base of OSRM_FOOT_ENDPOINTS) {
    try {
      const url = `${base}/${coordsParam}?overview=full&geometries=geojson&steps=true`;
      const res = await fetchWithTimeout(url, { signal }, 5000);
      if (!res.ok) {
        throw new Error(`Routing service responded with ${res.status}`);
      }
      const data = await res.json();
      if (data.code !== "Ok" || !data.routes?.length) {
        throw new Error("No walking route found between those points.");
      }

      const route = data.routes[0];
      const latLngs = (route.geometry?.coordinates || []).map(([lng, lat]) => [lat, lng]);
      const rawSteps = (route.legs || []).flatMap((leg) => leg.steps || []);
      const steps = rawSteps
        .filter((s, idx) => s.distance > 0 || s.maneuver?.type === "arrive" || idx === 0)
        .map(formatOsrmStep);

      const distanceMeters = Math.round(route.distance || 0);
      const durationMinutes = Math.max(1, Math.ceil(distanceMeters / 75));

      return {
        latLngs,
        distanceMeters,
        distanceLabel: formatDistance(distanceMeters),
        durationMinutes,
        steps,
        source: "OSRM Pedestrian",
      };
    } catch (err) {
      if (signal?.aborted) throw err;
      lastError = err;
    }
  }

  throw lastError || new Error("Unable to fetch walking route.");
}

export async function fetchWalkingRoute(originLatLng, destLatLng, signal, destLabel = "destination") {
  // Primary: fast verified OSRM pedestrian routers (full curved road & footpath geometry)
  try {
    return await fetchOsrmWalkingRoute(originLatLng, destLatLng, signal);
  } catch (err) {
    if (signal?.aborted) throw err;
  }

  // Offline fallback: internal KEC campus footpath Dijkstra graph
  const campusRoute = computeCampusShortestPath(originLatLng, destLatLng, destLabel);
  if (campusRoute) return campusRoute;

  throw new Error("Unable to fetch walking route.");
}
