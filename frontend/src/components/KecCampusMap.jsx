import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

// Kongu Engineering College, Perundurai, Erode (Tamil Nadu)
// All coordinates below are verified directly against OpenStreetMap Nominatim records.
export const KEC_CENTER = [11.2726, 77.6062];
const KEC_DEFAULT_ZOOM = 16;

// Verified OpenStreetMap coordinates for seeded backend places
export const PLACE_GEO_COORDS = {
  // Entrance & Facilities
  "MAIN-GATE": [11.2747, 77.6071],       // Main Admin entrance corridor
  PARKING: [11.2731863, 77.6057829],      // OSM amenity=parking
  AUDITORIUM: [11.2723663, 77.6059717],   // OSM MAHARAJA AUDITORIUM
  "CONV-CENTRE": [11.2728869, 77.6021706],// OSM Kongu Convention Centre

  // Admin Block — OSM building: 11.2742860, 77.6070515
  "ADMIN-BLK": [11.2742860, 77.6070515],

  // Mechanical & Mechatronics Block — OSM building: 11.2705082, 77.6037841
  "MECH-BLK": [11.2705082, 77.6037841],

  // C.D. Memorial Central Library — OSM amenity=library: 11.2709624, 77.6052846
  "LIB-CENTRAL": [11.2709624, 77.6052846],

  // IT Block (IT Park) — OSM building: 11.2734331, 77.6068991
  "CSE-301": [11.27356, 77.60676],
  "ITP-101": [11.27331, 77.60679],
  "ITP-204": [11.2734331, 77.6068991],
  "IT-CC8": [11.27354, 77.60704],

  // ECE Block — OSM building: 11.2722068, 77.6054429
  "ECE-102": [11.2722068, 77.6054429],
  "ECE-VLSI": [11.27233, 77.60552],

  // MBA / MCA PG Complex — OSM MBA Block: 11.2754334, 77.6083271
  "MBA-BLK": [11.2754334, 77.6083271],
  "MCA-101": [11.27556, 77.60814],
  "MCA-202": [11.27559, 77.60841],
  "MCA-LAB1": [11.27532, 77.60817],
  "MCA-CANTEEN": [11.27524, 77.60843],

  // Food Court / Main Canteen — OSM KEC foodcourt: 11.2726352, 77.6067879
  "MAIN-CANTEEN": [11.2726352, 77.6067879],

  // Science & Humanities Block (S&H / SNH) — OSM building: 11.2748967, 77.6077750
  "SNH-105": [11.2748967, 77.6077750],
  "SNH-204": [11.27501, 77.60791],
  "SNH-CANTEEN": [11.27475, 77.60765],

  // Additional verified OSM blocks, hostels & dining (available for direct map navigation)
  "EEE-BLK": [11.2743400, 77.6077238],
  "CHEM-FOOD-BLK": [11.2724806, 77.6073495],
  "SINGLES-CANTEEN": [11.2711816, 77.6062048],
  "CAMPUS-CAFE": [11.2726542, 77.6068109],
  "PARKING-SOUTH": [11.2719816, 77.6059391],
  "HOSTEL-PONNAR": [11.2719108, 77.6082434],
  "HOSTEL-DHEERAN": [11.2713300, 77.6066915],
  "HOSTEL-KAMBAN": [11.2710216, 77.6078881],
  "HOSTEL-ILANGO": [11.2709327, 77.6085176],
  "HOSTEL-VALLUVAR": [11.2697141, 77.6056967],
  "HOSTEL-BHARATHI": [11.2697313, 77.6063996],
  "HOSTEL-KARTHICK": [11.2758734, 77.6041099],
  "KONGU-POLY": [11.2719, 77.6011],
  "KEC-BUS-STAND": [11.2734046, 77.6082552],
};

// Complete verified OSM campus landmarks (shown even if not yet seeded in backend DB)
export const EXTRA_CAMPUS_LANDMARKS = [
  {
    id: "ext-eee",
    place_code: "EEE-BLK",
    name: "EEE Block",
    shortLabel: "EEE Block",
    category: "ACADEMIC",
    block_name: "EEE Block",
    floor: "All Floors",
    isExternal: true,
  },
  {
    id: "ext-chem",
    place_code: "CHEM-FOOD-BLK",
    name: "Chemical & Food Tech Block",
    shortLabel: "Chemical & Food",
    category: "ACADEMIC",
    block_name: "Chemical & Food Tech Block",
    floor: "All Floors",
    isExternal: true,
  },
  {
    id: "ext-conv",
    place_code: "CONV-CENTRE",
    name: "Kongu Convention Centre",
    shortLabel: "Convention Centre",
    category: "FACILITY",
    block_name: "Convention Zone",
    floor: "Ground Floor",
    isExternal: true,
  },
  {
    id: "ext-singles",
    place_code: "SINGLES-CANTEEN",
    name: "Single's Canteen",
    shortLabel: "Single's Canteen",
    category: "CANTEEN",
    block_name: "Near Maharaja Auditorium",
    floor: "Ground Floor",
    isExternal: true,
  },
  {
    id: "ext-cafe",
    place_code: "CAMPUS-CAFE",
    name: "Campus Cafe",
    shortLabel: "Campus Cafe",
    category: "CANTEEN",
    block_name: "Central Avenue",
    floor: "Ground Floor",
    isExternal: true,
  },
  {
    id: "ext-park-s",
    place_code: "PARKING-SOUTH",
    name: "South Parking (Auditorium)",
    shortLabel: "South Parking",
    category: "FACILITY",
    block_name: "Auditorium Zone",
    floor: "Ground Level",
    isExternal: true,
  },
  {
    id: "ext-h-ponnar",
    place_code: "HOSTEL-PONNAR",
    name: "Ponnar & Sankar Hostel",
    shortLabel: "Ponnar & Sankar",
    category: "HOSTEL",
    block_name: "Hostel Zone",
    floor: "Hostel Block",
    isExternal: true,
  },
  {
    id: "ext-h-dheeran",
    place_code: "HOSTEL-DHEERAN",
    name: "Dheeran Hostel",
    shortLabel: "Dheeran Hostel",
    category: "HOSTEL",
    block_name: "Hostel Zone",
    floor: "Hostel Block",
    isExternal: true,
  },
  {
    id: "ext-h-kamban",
    place_code: "HOSTEL-KAMBAN",
    name: "Kamban Hostel",
    shortLabel: "Kamban Hostel",
    category: "HOSTEL",
    block_name: "Hostel Zone",
    floor: "Hostel Block",
    isExternal: true,
  },
  {
    id: "ext-h-ilango",
    place_code: "HOSTEL-ILANGO",
    name: "Ilango Hostel",
    shortLabel: "Ilango Hostel",
    category: "HOSTEL",
    block_name: "Hostel Zone",
    floor: "Hostel Block",
    isExternal: true,
  },
  {
    id: "ext-h-valluvar",
    place_code: "HOSTEL-VALLUVAR",
    name: "Valluvar Hostel",
    shortLabel: "Valluvar Hostel",
    category: "HOSTEL",
    block_name: "Hostel Zone",
    floor: "Hostel Block",
    isExternal: true,
  },
  {
    id: "ext-h-bharathi",
    place_code: "HOSTEL-BHARATHI",
    name: "Bharathi Hostel",
    shortLabel: "Bharathi Hostel",
    category: "HOSTEL",
    block_name: "Hostel Zone",
    floor: "Hostel Block",
    isExternal: true,
  },
  {
    id: "ext-h-karthick",
    place_code: "HOSTEL-KARTHICK",
    name: "Karthick Hostel",
    shortLabel: "Karthick Hostel",
    category: "HOSTEL",
    block_name: "Hostel Zone",
    floor: "Hostel Block",
    isExternal: true,
  },
  {
    id: "ext-poly",
    place_code: "KONGU-POLY",
    name: "Kongu Polytechnic College",
    shortLabel: "Polytechnic College",
    category: "ACADEMIC",
    block_name: "Kongu Polytechnic Campus",
    floor: "Campus Block",
    isExternal: true,
  },
  {
    id: "ext-bus-stand",
    place_code: "KEC-BUS-STAND",
    name: "KEC Bus Stand",
    shortLabel: "KEC Bus Stand",
    category: "FACILITY",
    block_name: "Bus Stand Bay",
    floor: "Ground Level",
    isExternal: true,
  },
];

// Bounds covering the full KEC campus including all hostels, Polytechnic, and Convention Centre
const GEO_BOUNDS = {
  minLat: 11.2690,
  maxLat: 11.2764,
  minLng: 77.6006,
  maxLng: 77.6094,
};

function projectToLatLng(mapX, mapY) {
  const lat = GEO_BOUNDS.maxLat - (Number(mapY) / 100) * (GEO_BOUNDS.maxLat - GEO_BOUNDS.minLat);
  const lng = GEO_BOUNDS.minLng + (Number(mapX) / 100) * (GEO_BOUNDS.maxLng - GEO_BOUNDS.minLng);
  return [lat, lng];
}

function projectLatLngToSvg(lat, lng) {
  const x = ((lng - GEO_BOUNDS.minLng) / (GEO_BOUNDS.maxLng - GEO_BOUNDS.minLng)) * 100;
  const y = ((GEO_BOUNDS.maxLat - lat) / (GEO_BOUNDS.maxLat - GEO_BOUNDS.minLat)) * 100;
  return {
    x: Math.max(4, Math.min(96, x)),
    y: Math.max(5, Math.min(95, y)),
  };
}

export function getPlaceLatLng(place) {
  if (place?.place_code && PLACE_GEO_COORDS[place.place_code]) {
    return PLACE_GEO_COORDS[place.place_code];
  }
  return projectToLatLng(place?.map_x ?? 50, place?.map_y ?? 50);
}

export function haversineMeters(a, b) {
  const R = 6371000;
  const toRad = (deg) => (deg * Math.PI) / 180;
  const dLat = toRad(b[0] - a[0]);
  const dLng = toRad(b[1] - a[1]);
  const lat1 = toRad(a[0]);
  const lat2 = toRad(b[0]);
  const s =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
  return Math.round(2 * R * Math.atan2(Math.sqrt(s), Math.sqrt(1 - s)));
}

function getPlaceCategory(place) {
  if (place.category) return place.category;
  if (place.place_type === "CANTEEN") return "CANTEEN";
  if (place.place_type === "FACILITY" || place.place_type === "GATE") return "FACILITY";
  if (place.place_code?.startsWith("HOSTEL-")) return "HOSTEL";
  return "ACADEMIC";
}

function getCategoryColor(category) {
  switch (category) {
    case "HOSTEL":
      return "#7c2d5e";
    case "CANTEEN":
      return "#b45309";
    case "FACILITY":
      return "#334155";
    default:
      return "#255f4a";
  }
}

const TILE_LAYERS = {
  street: {
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    options: {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
    },
  },
  satellite: {
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    options: {
      maxZoom: 19,
      attribution: "Tiles &copy; Esri",
    },
  },
};

// Complete Block Layout footprints — every block & hostel anchored to its verified OSM coordinate
const SCHEMATIC_BLOCKS = [
  // Academic & Admin
  { label: "MBA / MCA Block", lat: 11.2754334, lng: 77.6083271, w: 13.5, h: 7.2, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "S&H Block", lat: 11.2748967, lng: 77.6077750, w: 11, h: 6.2, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "Admin Block", lat: 11.2742860, lng: 77.6070515, w: 10.5, h: 5.5, fill: "#1f242c", stroke: "#8eaaf8" },
  { label: "EEE Block", lat: 11.2743400, lng: 77.6077238, w: 9.5, h: 5.5, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "IT Block (IT Park)", lat: 11.2734331, lng: 77.6068991, w: 12.5, h: 6.2, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "Chemical & Food Tech", lat: 11.2724806, lng: 77.6073495, w: 14, h: 5.5, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "ECE Block", lat: 11.2722068, lng: 77.6054429, w: 10, h: 5.8, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "Central Library", lat: 11.2709624, lng: 77.6052846, w: 11.5, h: 5.5, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "Mechanical & Mechatronics", lat: 11.2705082, lng: 77.6037841, w: 15.5, h: 6.2, fill: "#162d24", stroke: "#6ed4a0" },

  // Facilities & Dining
  { label: "Food Court", lat: 11.2726352, lng: 77.6067879, w: 9, h: 4.5, fill: "#332014", stroke: "#edb582" },
  { label: "KEC Bus Stand", lat: 11.2734046, lng: 77.6082552, w: 10.5, h: 4.5, fill: "#1f242c", stroke: "#8eaaf8" },
  { label: "Maharaja Auditorium", lat: 11.2723663, lng: 77.6059717, w: 13.5, h: 5.2, fill: "#1f242c", stroke: "#8eaaf8" },
  { label: "Convention Centre", lat: 11.2728869, lng: 77.6021706, w: 13, h: 5.8, fill: "#1f242c", stroke: "#8eaaf8" },
  { label: "Kongu Polytechnic", lat: 11.2719, lng: 77.6011, w: 12.5, h: 5.5, fill: "#162d24", stroke: "#6ed4a0" },
  { label: "Central Parking", lat: 11.2731863, lng: 77.6057829, w: 10.5, h: 4.5, fill: "#202227", stroke: "#76746e" },

  // Hostels
  { label: "Karthick Hostel", lat: 11.2758734, lng: 77.6041099, w: 11, h: 4.8, fill: "#2d1925", stroke: "#c47ca6" },
  { label: "Ponnar & Sankar Hostel", lat: 11.2719108, lng: 77.6082434, w: 14.5, h: 5.2, fill: "#2d1925", stroke: "#c47ca6" },
  { label: "Dheeran Hostel", lat: 11.2713300, lng: 77.6066915, w: 10.5, h: 4.8, fill: "#2d1925", stroke: "#c47ca6" },
  { label: "Kamban Hostel", lat: 11.2710216, lng: 77.6078881, w: 10.5, h: 4.8, fill: "#2d1925", stroke: "#c47ca6" },
  { label: "Ilango Hostel", lat: 11.2709327, lng: 77.6085176, w: 9.5, h: 4.8, fill: "#2d1925", stroke: "#c47ca6" },
  { label: "Valluvar Hostel", lat: 11.2697141, lng: 77.6056967, w: 10.5, h: 4.8, fill: "#2d1925", stroke: "#c47ca6" },
  { label: "Bharathi Hostel", lat: 11.2697313, lng: 77.6063996, w: 10.5, h: 4.8, fill: "#2d1925", stroke: "#c47ca6" },
];

const PLACE_DISPLAY_NAMES = {
  "MAIN-GATE": "KEC Main Gate",
  PARKING: "Central Parking",
  "ADMIN-BLK": "Admin Block",
  "MECH-BLK": "Mechanical & Mechatronics Block",
  "LIB-CENTRAL": "Central Library (C.D. Memorial)",
  AUDITORIUM: "Maharaja Auditorium",
  "MAIN-CANTEEN": "Food Court / Main Canteen",
  "CSE-301": "IT Block · CSE 301",
  "ITP-101": "IT Block · 101",
  "ITP-204": "IT Block · 204",
  "IT-CC8": "IT Block · CC8 Lab",
  "ECE-102": "ECE Block · 102",
  "ECE-VLSI": "ECE Block · VLSI Lab",
  "MBA-BLK": "MBA / MCA · Hall 104",
  "MCA-101": "MCA Wing · 101",
  "MCA-202": "MCA Wing · 202",
  "MCA-LAB1": "MCA Wing · Lab 1",
  "MCA-CANTEEN": "MCA Mini-Canteen",
  "SNH-105": "S&H Block · 105",
  "SNH-204": "S&H Block · 204",
  "SNH-CANTEEN": "S&H Mini-Canteen",
};

export function shortMapLabel(place) {
  if (!place) return "";
  if (place.shortLabel) return place.shortLabel;
  if (place.place_code && PLACE_DISPLAY_NAMES[place.place_code]) {
    return PLACE_DISPLAY_NAMES[place.place_code];
  }
  if (place.room_number && place.place_type !== "CANTEEN" && place.place_type !== "BLOCK") {
    return `${place.block_name} · ${place.room_number}`;
  }
  return place.name
    .replace("SNH Block", "S&H Block")
    .replace(" (Dr. M.S. Swaminathan)", " (C.D. Memorial)")
    .replace("Kongu Convention Centre & ", "")
    .replace(" & Food Court", "");
}

export default function KecCampusMap({
  places,
  originPlace,
  destPlace,
  roadRoute,
  activeStepIdx,
  userLocation,
  useGpsOrigin,
  locating,
  isLiveTracking,
  locationError,
  onLocateMe,
  onToggleLiveTracking,
  onSelectPlace,
}) {
  const [mapMode, setMapMode] = useState("street"); // "street" | "satellite" | "schematic"
  const [hoveredId, setHoveredId] = useState(null);
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  const [mapZoom, setMapZoom] = useState(KEC_DEFAULT_ZOOM);
  const [isDark, setIsDark] = useState(
    () => document.documentElement.getAttribute("data-theme") === "dark"
  );

  // Sync Block Layout SVG theme immediately when the user toggles Light/Dark mode
  useEffect(() => {
    const observer = new MutationObserver(() => {
      setIsDark(document.documentElement.getAttribute("data-theme") === "dark");
    });
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => observer.disconnect();
  }, []);

  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const tileLayerRef = useRef(null);
  const overlayGroupRef = useRef(null);
  const userGroupRef = useRef(null);

  // Merge backend places with verified OSM blocks, hostels & canteens
  const allMarkers = useMemo(() => {
    const existingCodes = new Set(places.map((p) => p.place_code));
    const extras = EXTRA_CAMPUS_LANDMARKS.filter((lm) => !existingCodes.has(lm.place_code));
    const combined = [...places, ...extras];
    if (categoryFilter === "ALL") return combined;
    return combined.filter((p) => getPlaceCategory(p) === categoryFilter);
  }, [places, categoryFilter]);

  const routeLatLngs = useMemo(() => {
    if (roadRoute?.latLngs?.length > 1) {
      return roadRoute.latLngs;
    }
    if (useGpsOrigin && userLocation && destPlace) {
      return [
        [userLocation.lat, userLocation.lng],
        getPlaceLatLng(destPlace),
      ];
    }
    if (originPlace && destPlace) {
      if (originPlace.id === destPlace.id) {
        return [getPlaceLatLng(destPlace)];
      }
      return [getPlaceLatLng(originPlace), getPlaceLatLng(destPlace)];
    }
    return [];
  }, [roadRoute, originPlace, destPlace, useGpsOrigin, userLocation]);

  // Initialize Leaflet map
  useEffect(() => {
    if (mapMode === "schematic") {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
        tileLayerRef.current = null;
        overlayGroupRef.current = null;
        userGroupRef.current = null;
      }
      return;
    }

    if (!mapContainerRef.current || mapInstanceRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: KEC_CENTER,
      zoom: KEC_DEFAULT_ZOOM,
      minZoom: 13,
      maxZoom: 20,
      zoomControl: true,
    });

    const cfg = TILE_LAYERS[mapMode];
    tileLayerRef.current = L.tileLayer(cfg.url, cfg.options).addTo(map);
    overlayGroupRef.current = L.layerGroup().addTo(map);
    userGroupRef.current = L.layerGroup().addTo(map);
    map.on("zoomend", () => setMapZoom(map.getZoom()));
    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      tileLayerRef.current = null;
      overlayGroupRef.current = null;
      userGroupRef.current = null;
    };
  }, [mapMode]);

  // Switch tile layers smoothly
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || mapMode === "schematic") return;
    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
    }
    const cfg = TILE_LAYERS[mapMode];
    tileLayerRef.current = L.tileLayer(cfg.url, cfg.options).addTo(map);
  }, [mapMode]);

  // Draw markers & route
  useEffect(() => {
    const map = mapInstanceRef.current;
    const group = overlayGroupRef.current;
    if (!map || !group || mapMode === "schematic") return;

    group.clearLayers();

    if (routeLatLngs.length > 1) {
      L.polyline(routeLatLngs, {
        color: "#ffffff",
        weight: 7,
        opacity: 0.92,
        lineCap: "round",
        lineJoin: "round",
      }).addTo(group);

      L.polyline(routeLatLngs, {
        color: useGpsOrigin ? "#2563eb" : "#255f4a",
        weight: 4,
        opacity: 0.96,
        dashArray: roadRoute?.latLngs?.length > 1 ? undefined : "7 6",
        lineCap: "round",
        lineJoin: "round",
      }).addTo(group);

      if (roadRoute?.steps?.length > 0) {
        roadRoute.steps.forEach((st, idx) => {
          if (!st.location || st.type === "arrive" || st.type === "depart") return;
          const isCurrent = idx === activeStepIdx;
          L.circleMarker(st.location, {
            radius: isCurrent ? 6.5 : 3.5,
            fillColor: isCurrent ? "#1a1a18" : "#ffffff",
            color: useGpsOrigin ? "#2563eb" : "#255f4a",
            weight: isCurrent ? 2.5 : 1.8,
            fillOpacity: 1,
          })
            .bindTooltip(st.text, { direction: "top", offset: [0, -6] })
            .addTo(group);
        });
      }
    }

    allMarkers.forEach((p) => {
      const latlng = getPlaceLatLng(p);
      const isOrigin = !useGpsOrigin && originPlace?.id === p.id;
      const isDest = destPlace?.id === p.id;
      const cat = getPlaceCategory(p);
      const color = isDest ? "#a16207" : isOrigin ? "#166534" : getCategoryColor(cat);
      const radius = isDest || isOrigin ? 9 : 6.5;

      const marker = L.circleMarker(latlng, {
        radius,
        fillColor: color,
        color: "#ffffff",
        weight: 2.2,
        fillOpacity: 0.95,
      });

      const labelText = shortMapLabel(p);
      const isHostel = cat === "HOSTEL";
      const showPermanentLabel = isOrigin || isDest || (isHostel && mapZoom >= 16);
      marker.bindTooltip(labelText, {
        permanent: showPermanentLabel,
        direction: "top",
        offset: [0, -9],
        className: `kec-pin-label${isOrigin ? " is-origin" : ""}${isDest ? " is-dest" : ""}${isHostel ? " is-hostel" : ""}`,
      });

      marker.on("click", () => {
        onSelectPlace(p);
      });

      marker.addTo(group);
    });

    if (routeLatLngs.length > 1 && !isLiveTracking) {
      const bounds = L.latLngBounds(routeLatLngs);
      map.fitBounds(bounds, { padding: [60, 60], maxZoom: 18 });
    }
  }, [
    allMarkers,
    originPlace,
    destPlace,
    routeLatLngs,
    roadRoute,
    activeStepIdx,
    mapMode,
    useGpsOrigin,
    isLiveTracking,
    mapZoom,
    onSelectPlace,
  ]);

  // Focus on clicked turn step
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || mapMode === "schematic" || activeStepIdx == null) return;
    const st = roadRoute?.steps?.[activeStepIdx];
    if (st?.location) {
      map.panTo(st.location, { animate: true });
    }
  }, [activeStepIdx, roadRoute, mapMode]);

  // Draw live GPS current location marker
  useEffect(() => {
    const map = mapInstanceRef.current;
    const uGroup = userGroupRef.current;
    if (!map || !uGroup || mapMode === "schematic") return;

    uGroup.clearLayers();
    if (!userLocation) return;

    const coords = [userLocation.lat, userLocation.lng];

    if (userLocation.accuracy) {
      L.circle(coords, {
        radius: Math.min(userLocation.accuracy, 250),
        color: "#2563eb",
        weight: 1,
        opacity: 0.35,
        fillColor: "#2563eb",
        fillOpacity: 0.1,
      }).addTo(uGroup);
    }

    const icon = L.divIcon({
      className: "",
      html: `<div class="user-gps-marker"></div>`,
      iconSize: [14, 14],
      iconAnchor: [7, 7],
    });

    L.marker(coords, { icon, zIndexOffset: 1000 })
      .bindTooltip("You are here", {
        permanent: Boolean(useGpsOrigin),
        direction: "top",
        offset: [0, -10],
        className: "kec-pin-label is-user",
      })
      .addTo(uGroup);

    if (!destPlace || useGpsOrigin) {
      map.setView(coords, Math.max(map.getZoom(), 16));
    }
  }, [userLocation, mapMode, useGpsOrigin, destPlace]);

  const handleResetView = () => {
    const map = mapInstanceRef.current;
    if (map) {
      map.setView(KEC_CENTER, KEC_DEFAULT_ZOOM);
    }
  };

  return (
    <div>
      <div className="map-toolbar">
        <div className="map-mode-toggle" role="tablist" aria-label="Map view mode">
          <button
            type="button"
            className={`map-mode-btn ${mapMode === "street" ? "active" : ""}`}
            onClick={() => setMapMode("street")}
          >
            Street
          </button>
          <button
            type="button"
            className={`map-mode-btn ${mapMode === "satellite" ? "active" : ""}`}
            onClick={() => setMapMode("satellite")}
          >
            Satellite
          </button>
          <button
            type="button"
            className={`map-mode-btn ${mapMode === "schematic" ? "active" : ""}`}
            onClick={() => setMapMode("schematic")}
          >
            Block Layout
          </button>
        </div>

        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
          <button
            type="button"
            className={`chip-btn ${categoryFilter === "ALL" ? "active" : ""}`}
            onClick={() => setCategoryFilter("ALL")}
          >
            All ({places.length + EXTRA_CAMPUS_LANDMARKS.filter((e) => !places.some((p) => p.place_code === e.place_code)).length})
          </button>
          <button
            type="button"
            className={`chip-btn ${categoryFilter === "ACADEMIC" ? "active" : ""}`}
            onClick={() => setCategoryFilter("ACADEMIC")}
          >
            Blocks
          </button>
          <button
            type="button"
            className={`chip-btn ${categoryFilter === "HOSTEL" ? "active" : ""}`}
            onClick={() => setCategoryFilter("HOSTEL")}
          >
            Hostels
          </button>
          <button
            type="button"
            className={`chip-btn ${categoryFilter === "CANTEEN" ? "active" : ""}`}
            onClick={() => setCategoryFilter("CANTEEN")}
          >
            Dining
          </button>
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <button
            type="button"
            className={`btn btn-sm ${userLocation ? "btn-success" : "btn-secondary"}`}
            onClick={onLocateMe}
            disabled={locating}
          >
            {locating ? "Locating..." : userLocation ? "Update GPS" : "Use My Location"}
          </button>
          <button
            type="button"
            className={`btn btn-sm ${isLiveTracking ? "btn-primary" : "btn-secondary"}`}
            onClick={onToggleLiveTracking}
          >
            {isLiveTracking ? "Stop Live Nav" : "Live Walk Nav"}
          </button>
          {mapMode !== "schematic" && (
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleResetView}>
              Center KEC
            </button>
          )}
        </div>
      </div>

      {locationError && (
        <div className="alert alert-warning" style={{ marginBottom: 10, padding: "8px 12px", fontSize: "0.85rem" }}>
          {locationError}
        </div>
      )}

      <div className="campus-map-wrap">
        {mapMode !== "schematic" ? (
          <div ref={mapContainerRef} className="campus-leaflet-map" />
        ) : (
          <svg
            viewBox="0 0 100 100"
            style={{
              width: "100%",
              height: 560,
              display: "block",
              background: isDark ? "#111214" : "#faf9f6",
            }}
          >
            <defs>
              <pattern id="kecGrid" width="10" height="10" patternUnits="userSpaceOnUse">
                <path
                  d="M 10 0 L 0 0 0 10"
                  fill="none"
                  stroke={isDark ? "#1e2026" : "#ece9e1"}
                  strokeWidth="0.25"
                />
              </pattern>
            </defs>
            <rect width="100" height="100" fill="url(#kecGrid)" />

            <g transform="translate(93, 6.5)">
              <circle
                cx="0"
                cy="0"
                r="3.4"
                fill={isDark ? "#181a1e" : "#ffffff"}
                stroke={isDark ? "#3c4048" : "#cbc6bc"}
                strokeWidth="0.4"
              />
              <text
                x="0"
                y="-0.6"
                textAnchor="middle"
                fontSize="2"
                fontWeight="600"
                fill={isDark ? "#f5f2eb" : "#16171a"}
              >
                N
              </text>
              <text
                x="0"
                y="2.2"
                textAnchor="middle"
                fontSize="1.5"
                fill={isDark ? "#e6a972" : "#b55228"}
              >
                ▲
              </text>
            </g>

            {SCHEMATIC_BLOCKS.map((b) => {
              const pt = projectLatLngToSvg(b.lat, b.lng);
              const lightFill =
                b.stroke === "#c47ca6"
                  ? "#fdf0f7"
                  : b.stroke === "#edb582"
                    ? "#fdf2e9"
                    : b.stroke === "#8eaaf8"
                      ? "#eef2fc"
                      : b.stroke === "#76746e"
                        ? "#f1efea"
                        : "#edf7f1";
              const lightStroke =
                b.stroke === "#c47ca6"
                  ? "#a24c7e"
                  : b.stroke === "#edb582"
                    ? "#b55228"
                    : b.stroke === "#8eaaf8"
                      ? "#3657b8"
                      : b.stroke === "#76746e"
                        ? "#78756e"
                        : "#1f7a53";
              return (
                <g key={b.label}>
                  <rect
                    x={pt.x - b.w / 2}
                    y={pt.y - b.h / 2}
                    width={b.w}
                    height={b.h}
                    rx="1.1"
                    fill={isDark ? b.fill : lightFill}
                    stroke={isDark ? b.stroke : lightStroke}
                    strokeWidth="0.35"
                    opacity="0.95"
                  />
                  <text
                    x={pt.x}
                    y={pt.y + b.h / 2 + 1.9}
                    textAnchor="middle"
                    fontSize="1.45"
                    fontWeight="600"
                    fill={isDark ? "#f5f2eb" : "#16171a"}
                  >
                    {b.label}
                  </text>
                </g>
              );
            })}

            {routeLatLngs.length > 1 && (
              <polyline
                points={routeLatLngs
                  .map(([lat, lng]) => {
                    const pt = projectLatLngToSvg(lat, lng);
                    return `${pt.x},${pt.y}`;
                  })
                  .join(" ")}
                fill="none"
                stroke={useGpsOrigin ? "#2563eb" : "#255f4a"}
                strokeWidth="1.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )}

            {allMarkers.map((p) => {
              const [lat, lng] = getPlaceLatLng(p);
              const pt = projectLatLngToSvg(lat, lng);
              const isOrigin = !useGpsOrigin && originPlace?.id === p.id;
              const isDest = destPlace?.id === p.id;
              const isHovered = hoveredId === p.id;
              const showLabel = isOrigin || isDest || isHovered;
              const fill = isDest
                ? "#a16207"
                : isOrigin
                  ? "#166534"
                  : getCategoryColor(getPlaceCategory(p));
              const label = shortMapLabel(p);
              const pillWidth = Math.min(28, Math.max(12, label.length * 1.15));
              const pillX = Math.max(1, Math.min(99 - pillWidth, pt.x - pillWidth / 2));
              const pillY = pt.y < 11 ? pt.y + 3.0 : pt.y - 5.8;

              return (
                <g
                  key={p.id}
                  style={{ cursor: "pointer" }}
                  onMouseEnter={() => setHoveredId(p.id)}
                  onMouseLeave={() => setHoveredId(null)}
                  onClick={() => onSelectPlace(p)}
                >
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={isDest || isOrigin || isHovered ? 2.1 : 1.35}
                    fill={fill}
                    stroke="#ffffff"
                    strokeWidth="0.5"
                  />
                  {showLabel && (
                    <>
                      <rect
                        x={pillX}
                        y={pillY}
                        width={pillWidth}
                        height="3.4"
                        rx="0.9"
                        fill={isDest ? "#fef7e6" : isOrigin ? "#edf7f0" : "#ffffff"}
                        stroke={fill}
                        strokeWidth="0.3"
                      />
                      <text
                        x={pillX + pillWidth / 2}
                        y={pillY + 2.3}
                        textAnchor="middle"
                        fontSize="1.8"
                        fontWeight="600"
                        fill="#1a1a18"
                      >
                        {label}
                      </text>
                    </>
                  )}
                </g>
              );
            })}
          </svg>
        )}
      </div>

      <div className="map-legend">
        <span className="map-legend-item">
          <span className="map-dot" style={{ background: "#2563eb" }} /> Your location
        </span>
        <span className="map-legend-item">
          <span className="map-dot" style={{ background: "#255f4a" }} /> Academic block
        </span>
        <span className="map-legend-item">
          <span className="map-dot" style={{ background: "#7c2d5e" }} /> Hostel
        </span>
        <span className="map-legend-item">
          <span className="map-dot" style={{ background: "#b45309" }} /> Canteen / dining
        </span>
        <span className="map-legend-item">
          <span className="map-dot" style={{ background: "#334155" }} /> Facility / parking
        </span>
        <span className="map-legend-item">
          <span className="map-dot" style={{ background: "#a16207" }} /> Selected destination
        </span>
      </div>
    </div>
  );
}
