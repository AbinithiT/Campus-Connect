import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { routesApi } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";
import { useAuth } from "../../context/AuthContext";

const CAMPUS_BUILDINGS = [
  { x: 4, y: 76, w: 13, h: 12, label: "Main Gate", fill: "#e0e7ff" },
  { x: 4, y: 55, w: 13, h: 14, label: "Parking Bay", fill: "#f1f5f9" },
  { x: 20, y: 56, w: 16, h: 15, label: "Main Block", fill: "#ede9fe" },
  { x: 20, y: 78, w: 16, h: 12, label: "Mech Block", fill: "#f3f4f6" },
  { x: 16, y: 28, w: 16, h: 15, label: "Central Library", fill: "#e0f2fe" },
  { x: 34, y: 7, w: 23, h: 25, label: "IT Park (CSE / IT)", fill: "#dbeafe" },
  { x: 58, y: 10, w: 12, h: 23, label: "ECE Block", fill: "#fce7f3" },
  { x: 71, y: 12, w: 25, h: 35, label: "MBA / MCA PG Complex", fill: "#dcfce7" },
  { x: 41, y: 42, w: 16, h: 15, label: "Main Canteen", fill: "#fef3c7" },
  { x: 41, y: 66, w: 18, h: 18, label: "Convention Centre", fill: "#fae8ff" },
  { x: 68, y: 59, w: 26, h: 29, label: "SNH Block & Mini-Canteen", fill: "#ffedd5" },
];

const BLOCK_FILTERS = [
  { label: "All Campus", query: "" },
  { label: "MBA / MCA Block", query: "MBA / MCA" },
  { label: "IT Park", query: "IT Park" },
  { label: "SNH Block", query: "SNH" },
  { label: "ECE Block", query: "ECE" },
  { label: "Canteens", query: "Canteen" },
];

function shortMapLabel(place) {
  if (place.place_code === "MBA-BLK") return "MBA • Hall 104";
  if (place.place_code === "MCA-101") return "MCA • 101";
  if (place.place_code === "MCA-202") return "MCA • 202";
  if (place.place_code === "MCA-LAB1") return "MCA • Lab 1";
  if (place.place_code === "MCA-CANTEEN") return "MCA Canteen";
  if (place.room_number && place.place_type !== "CANTEEN" && place.place_type !== "BLOCK") {
    return `${place.block_name.replace(" Block", "")} • ${place.room_number}`;
  }
  return place.name
    .replace(" (Dr. M.S. Swaminathan)", "")
    .replace("Kongu Convention Centre & ", "")
    .replace(" & Food Court", "")
    .replace("KEC ", "");
}

export default function RouteManagementPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const activeRoles = user?.active_roles || [];
  const isManager = activeRoles.includes("ROUTE_MANAGER") || activeRoles.includes("MAIN_ADMIN");

  const [tab, setTab] = useState("map");
  const [allPlaces, setAllPlaces] = useState([]);
  const [places, setPlaces] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [searchQuery, setSearchQuery] = useState(searchParams.get("search") || "");
  const [typeFilter, setTypeFilter] = useState("");
  const [blockChip, setBlockChip] = useState("");
  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState(searchParams.get("to") || "");
  const [navResult, setNavResult] = useState(null);

  const [placeForm, setPlaceForm] = useState({
    place_code: "",
    name: "",
    place_type: "CLASSROOM",
    block_name: "",
    floor: "First Floor",
    room_number: "",
    landmark: "",
    stepsText: "",
    map_x: 50,
    map_y: 50,
  });

  const [routeForm, setRouteForm] = useState({
    route_code: "",
    route_name: "",
    origin: "",
    destination: "KEC Main Gate",
    stopsText: "",
    departure_time: "07:30",
    arrival_time: "08:30",
    vehicle_number: "",
  });

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadPlaces = async (q = searchQuery, pType = typeFilter, initialLoad = false) => {
    try {
      const params = {};
      if (q) params.search = q;
      if (pType) params.place_type = pType;
      const res = await routesApi.listPlaces(params);
      const list = res.results || res;
      setPlaces(list);
      if (initialLoad) {
        setAllPlaces(list);
        const gate = list.find((p) => p.place_code === "MAIN-GATE") || list[0];
        if (gate) setFromId(String(gate.id));
      }
      return list;
    } catch (err) {
      setError(err.message);
      return [];
    }
  };

  const loadRoutes = async () => {
    try {
      const res = await routesApi.listRoutes();
      setRoutes(res.results || res);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadPlaces("", "", true).then((list) => {
      const initialTo = searchParams.get("to");
      if (initialTo) {
        handleNavigate("", initialTo);
      } else if (list.length > 1) {
        const dest = list.find((p) => p.place_code === "ITP-204") || list[1];
        if (dest) {
          setToId(String(dest.id));
          handleNavigate("", String(dest.id));
        }
      }
    });
    loadRoutes();
  }, []);

  const handleNavigate = async (originVal = fromId, destVal = toId) => {
    if (!destVal) {
      setError("Select a destination classroom, lab, block, or canteen.");
      return;
    }
    setError("");
    try {
      const res = await routesApi.navigate(originVal, destVal);
      setNavResult(res);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSearch = (e) => {
    e.preventDefault();
    setBlockChip("");
    loadPlaces(searchQuery, typeFilter);
  };

  const handleBlockChip = (query) => {
    setBlockChip(query);
    setSearchQuery(query);
    loadPlaces(query, typeFilter);
  };

  const handleCreatePlace = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      await routesApi.createPlace({
        place_code: placeForm.place_code.trim().toUpperCase(),
        name: placeForm.name.trim(),
        place_type: placeForm.place_type,
        block_name: placeForm.block_name.trim(),
        floor: placeForm.floor.trim(),
        room_number: placeForm.room_number.trim(),
        landmark: placeForm.landmark.trim(),
        directions_steps: placeForm.stepsText
          .split("\n")
          .map((s) => s.trim())
          .filter(Boolean),
        map_x: Number(placeForm.map_x) || 50,
        map_y: Number(placeForm.map_y) || 50,
      });
      setPlaceForm({
        ...placeForm,
        place_code: "",
        name: "",
        room_number: "",
        landmark: "",
        stepsText: "",
      });
      setMessage("Campus place / classroom added to map.");
      await loadPlaces("", "", true);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreateRoute = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      await routesApi.createRoute({
        route_code: routeForm.route_code.trim().toUpperCase(),
        route_name: routeForm.route_name.trim(),
        origin: routeForm.origin.trim(),
        destination: routeForm.destination.trim(),
        stops: routeForm.stopsText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        departure_time: routeForm.departure_time,
        arrival_time: routeForm.arrival_time,
        vehicle_number: routeForm.vehicle_number.trim(),
      });
      setRouteForm({
        ...routeForm,
        route_code: "",
        route_name: "",
        origin: "",
        stopsText: "",
        vehicle_number: "",
      });
      setMessage("Campus bus route created.");
      await loadRoutes();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleActive = async (route) => {
    setError("");
    try {
      await routesApi.updateRoute(route.id, { is_active: !route.is_active });
      await loadRoutes();
    } catch (err) {
      setError(err.message);
    }
  };

  const originPlace = navResult?.origin;
  const destPlace = navResult?.destination;
  const visibleMapPlaces = places.length > 0 ? places : allPlaces;

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="student-header">
        <div>
          <strong>CampusConnect • KEC Campus Map &amp; Classroom Navigator</strong>
          <div style={{ fontSize: 13.5, color: "#cbd5e1" }}>
            {isManager
              ? "Route & Campus Map Manager Operations"
              : "Detailed Kongu Engineering College Block, Floor & Classroom Wayfinding"}
          </div>
        </div>
        <nav className="student-nav">
          <Link to="/workspace">← Workspace</Link>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={async () => {
              await logout();
              navigate("/login", { replace: true });
            }}
          >
            Sign Out
          </button>
        </nav>
      </header>

      <main className="portal-content" style={{ flex: 1 }}>
        <div className="page-header">
          <div>
            <h2>Kongu Engineering College — Interactive Campus Map</h2>
            <div style={{ fontSize: "0.94rem", color: "var(--text-secondary)" }}>
              Select any block, classroom, lab, or canteen pin to get step-by-step walking directions
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className={`btn ${tab === "map" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setTab("map")}
            >
              Campus &amp; Classroom Map
            </button>
            <button
              type="button"
              className={`btn ${tab === "bus" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setTab("bus")}
            >
              Bus / Shuttle Routes
            </button>
          </div>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}
        {message && <div className="alert alert-success">{message}</div>}

        {tab === "map" && (
          <>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
              {BLOCK_FILTERS.map((chip) => (
                <button
                  key={chip.label}
                  type="button"
                  className={`btn btn-sm ${blockChip === chip.query ? "btn-primary" : "btn-secondary"}`}
                  onClick={() => handleBlockChip(chip.query)}
                >
                  {chip.label}
                </button>
              ))}
            </div>

            <div className="grid-2">
              <div className="card">
                <h3 className="card-title">Detailed Campus Layout (Blocks, Labs &amp; Classrooms)</h3>
                <div className="campus-map-wrap">
                  <svg viewBox="0 0 100 100" style={{ width: "100%", height: 470, display: "block" }}>
                    {/* Perundurai Main Road & Green Quadrangle */}
                    <rect x="0" y="92" width="100" height="8" fill="#cbd5e1" />
                    <text x="50" y="97" textAnchor="middle" fontSize="2.5" fontWeight="700" fill="#334155">
                      PERUNDURAI – ERODE MAIN ROAD
                    </text>
                    <ellipse cx="32" cy="50" rx="10" ry="7" fill="#dcfce7" stroke="#86efac" strokeWidth="0.4" />
                    <text x="32" y="50.7" textAnchor="middle" fontSize="2.1" fontWeight="600" fill="#166534">
                      Central Lawn
                    </text>

                    {/* Compass Rose */}
                    <g transform="translate(93, 9)">
                      <circle cx="0" cy="0" r="4.5" fill="#ffffff" stroke="#cbd5e1" strokeWidth="0.4" />
                      <text x="0" y="-1.2" textAnchor="middle" fontSize="2.4" fontWeight="700" fill="#4338ca">
                        N
                      </text>
                      <text x="0" y="2.8" textAnchor="middle" fontSize="1.9" fill="#64748b">
                        ▲
                      </text>
                    </g>

                    {/* Paved Campus Walkways */}
                    <path
                      d="M10,82 L14,64 L28,65 L28,78 M28,65 L26,40 L45,31 L62,32 L75,46 M28,65 L49,52 L45,31 M49,52 L75,46 L74,68 M28,65 L50,72 L49,52 M50,72 L74,68 L49,52"
                      stroke="#94a3b8"
                      strokeWidth="1.2"
                      fill="none"
                      strokeDasharray="1.8 1.2"
                    />

                    {/* Named Building Footprints */}
                    {CAMPUS_BUILDINGS.map((b) => (
                      <g key={b.label}>
                        <rect
                          x={b.x}
                          y={b.y}
                          width={b.w}
                          height={b.h}
                          rx="1.8"
                          fill={b.fill}
                          stroke="#94a3b8"
                          strokeWidth="0.45"
                        />
                        <text
                          x={b.x + b.w / 2}
                          y={b.y + b.h - 1.4}
                          textAnchor="middle"
                          fontSize="2.0"
                          fontWeight="700"
                          fill="#334155"
                        >
                          {b.label}
                        </text>
                      </g>
                    ))}

                    {/* Active Multi-Waypoint Walking Route */}
                    {navResult?.polyline_points?.length > 1 && (
                      <>
                        <polyline
                          points={navResult.polyline_points.map((pt) => `${pt.x},${pt.y}`).join(" ")}
                          fill="none"
                          stroke="#4f46e5"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                        {navResult.polyline_points.slice(1, -1).map((pt, i) => (
                          <circle
                            key={i}
                            cx={pt.x}
                            cy={pt.y}
                            r="1.1"
                            fill="#ffffff"
                            stroke="#4f46e5"
                            strokeWidth="0.6"
                          />
                        ))}
                      </>
                    )}

                    {/* Detailed Place Pins with Readable Names */}
                    {visibleMapPlaces.map((p) => {
                      const isOrigin = originPlace?.id === p.id;
                      const isDest = destPlace?.id === p.id;
                      const fill = isDest ? "#d97706" : isOrigin ? "#15803d" : "#4338ca";
                      const label = shortMapLabel(p);
                      const pillWidth = Math.min(26, Math.max(12, label.length * 1.18));
                      return (
                        <g
                          key={p.id}
                          style={{ cursor: "pointer" }}
                          onClick={() => {
                            setToId(String(p.id));
                            handleNavigate(fromId, String(p.id));
                          }}
                        >
                          {isDest && (
                            <circle
                              cx={p.map_x}
                              cy={p.map_y}
                              r="4.2"
                              fill="rgba(217, 119, 6, 0.22)"
                            />
                          )}
                          <circle
                            cx={p.map_x}
                            cy={p.map_y}
                            r={isDest || isOrigin ? 2.6 : 1.9}
                            fill={fill}
                            stroke="#ffffff"
                            strokeWidth="0.6"
                          />
                          <rect
                            x={p.map_x - pillWidth / 2}
                            y={p.map_y - 5.9}
                            width={pillWidth}
                            height="3.2"
                            rx="1.2"
                            fill={isDest ? "#fef3c7" : isOrigin ? "#dcfce7" : "rgba(255,255,255,0.92)"}
                            stroke={fill}
                            strokeWidth="0.3"
                          />
                          <text
                            x={p.map_x}
                            y={p.map_y - 3.6}
                            textAnchor="middle"
                            fontSize="2.0"
                            fontWeight="700"
                            fill="#0f172a"
                          >
                            {label}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                </div>
                <div style={{ display: "flex", gap: 16, marginTop: 12, fontSize: "0.9rem", color: "var(--text-secondary)", flexWrap: "wrap" }}>
                  <span>🟢 Green: Start Location</span>
                  <span>🟠 Amber: Selected Classroom / Destination</span>
                  <span>🟣 Indigo: Click any named pin to navigate</span>
                </div>
              </div>

              <div className="card">
                <h3 className="card-title">Step-by-Step Classroom &amp; Block Directions</h3>
                <div className="grid-2" style={{ gap: 12 }}>
                  <div className="form-group">
                    <label>Starting Point (From)</label>
                    <select
                      className="form-control"
                      value={fromId}
                      onChange={(e) => {
                        setFromId(e.target.value);
                        if (toId) handleNavigate(e.target.value, toId);
                      }}
                    >
                      {(allPlaces.length ? allPlaces : places).map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label>Destination (Classroom / Lab / Block)</label>
                    <select
                      className="form-control"
                      value={toId}
                      onChange={(e) => {
                        setToId(e.target.value);
                        handleNavigate(fromId, e.target.value);
                      }}
                    >
                      <option value="">Select destination</option>
                      {(allPlaces.length ? allPlaces : places).map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({p.floor})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  style={{ marginBottom: 16 }}
                  onClick={() => handleNavigate(fromId, toId)}
                >
                  Show Navigation Steps
                </button>

                {navResult ? (
                  <div>
                    <div className="alert alert-info">
                      <strong>Destination:</strong> {navResult.destination.name}
                      <br />
                      <strong>Building &amp; Floor:</strong> {navResult.destination.block_name} •{" "}
                      {navResult.destination.floor}
                      {navResult.destination.room_number
                        ? ` • Room ${navResult.destination.room_number}`
                        : ""}
                      {navResult.destination.landmark
                        ? ` (Near ${navResult.destination.landmark})`
                        : ""}
                      <br />
                      <strong>Estimated Walk:</strong> ~{navResult.distance_meters} m (
                      {navResult.estimated_minutes} min)
                    </div>
                    <ol className="step-list">
                      {navResult.steps.map((s, idx) => (
                        <li key={idx}>{s}</li>
                      ))}
                    </ol>
                  </div>
                ) : (
                  <p style={{ color: "var(--text-secondary)" }}>
                    Choose a destination classroom, lab, or canteen or click a named pin on the map.
                  </p>
                )}
              </div>
            </div>

            <div className="card">
              <div className="page-header" style={{ marginBottom: 14 }}>
                <h3 className="card-title" style={{ margin: 0 }}>
                  Directory: Classrooms, Labs, Blocks &amp; Canteens ({places.length})
                </h3>
                <form onSubmit={handleSearch} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <input
                    className="form-control"
                    style={{ width: 230 }}
                    placeholder="Room 204, VLSI, MCA, SNH..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                  <select
                    className="form-control"
                    style={{ width: 170 }}
                    value={typeFilter}
                    onChange={(e) => {
                      setTypeFilter(e.target.value);
                      loadPlaces(searchQuery, e.target.value);
                    }}
                  >
                    <option value="">All Types</option>
                    <option value="CLASSROOM">Classrooms</option>
                    <option value="LAB">Labs</option>
                    <option value="BLOCK">Blocks</option>
                    <option value="CANTEEN">Canteens</option>
                    <option value="FACILITY">Facilities</option>
                  </select>
                  <button type="submit" className="btn btn-primary btn-sm">
                    Search
                  </button>
                </form>
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Code</th>
                      <th>Place / Classroom Name</th>
                      <th>Block, Floor &amp; Room</th>
                      <th>Landmark</th>
                      <th>Navigate</th>
                    </tr>
                  </thead>
                  <tbody>
                    {places.map((p) => (
                      <tr key={p.id}>
                        <td>
                          <strong>{p.place_code}</strong>
                        </td>
                        <td>
                          <strong>{p.name}</strong>
                          <div style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                            {p.place_type_display}
                          </div>
                        </td>
                        <td>
                          {p.block_name} • {p.floor}
                          {p.room_number ? ` • Room ${p.room_number}` : ""}
                        </td>
                        <td>{p.landmark || "—"}</td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => {
                              setToId(String(p.id));
                              handleNavigate(fromId, String(p.id));
                              window.scrollTo({ top: 0, behavior: "smooth" });
                            }}
                          >
                            Guide Me
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {isManager && (
              <div className="card">
                <h3 className="card-title">Add Classroom / Block / Lab to Campus Map</h3>
                <form onSubmit={handleCreatePlace}>
                  <div className="grid-2" style={{ gap: 12 }}>
                    <div className="form-group">
                      <label>Code</label>
                      <input
                        className="form-control"
                        placeholder="e.g. ECE-301"
                        value={placeForm.place_code}
                        onChange={(e) => setPlaceForm({ ...placeForm, place_code: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Name</label>
                      <input
                        className="form-control"
                        placeholder="e.g. ECE Block — Classroom 301"
                        value={placeForm.name}
                        onChange={(e) => setPlaceForm({ ...placeForm, name: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Type</label>
                      <select
                        className="form-control"
                        value={placeForm.place_type}
                        onChange={(e) => setPlaceForm({ ...placeForm, place_type: e.target.value })}
                      >
                        <option value="CLASSROOM">Classroom</option>
                        <option value="LAB">Laboratory</option>
                        <option value="BLOCK">Academic Block</option>
                        <option value="CANTEEN">Canteen</option>
                        <option value="FACILITY">Facility</option>
                      </select>
                    </div>
                    <div className="form-group">
                      <label>Block Name</label>
                      <input
                        className="form-control"
                        value={placeForm.block_name}
                        onChange={(e) => setPlaceForm({ ...placeForm, block_name: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Floor</label>
                      <input
                        className="form-control"
                        value={placeForm.floor}
                        onChange={(e) => setPlaceForm({ ...placeForm, floor: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Room Number</label>
                      <input
                        className="form-control"
                        value={placeForm.room_number}
                        onChange={(e) => setPlaceForm({ ...placeForm, room_number: e.target.value })}
                      />
                    </div>
                  </div>
                  <div className="form-group">
                    <label>Step-by-Step Walking Directions (one step per line)</label>
                    <textarea
                      className="form-control"
                      rows={3}
                      value={placeForm.stepsText}
                      onChange={(e) => setPlaceForm({ ...placeForm, stepsText: e.target.value })}
                    />
                  </div>
                  <button type="submit" className="btn btn-primary btn-sm">
                    Add to Campus Map
                  </button>
                </form>
              </div>
            )}
          </>
        )}

        {tab === "bus" && (
          <>
            {isManager && (
              <div className="card">
                <h3 className="card-title">Add Campus Bus Route</h3>
                <form onSubmit={handleCreateRoute}>
                  <div className="grid-2" style={{ gap: 12 }}>
                    <div className="form-group">
                      <label>Route Code</label>
                      <input
                        className="form-control"
                        placeholder="e.g. KEC-R02"
                        value={routeForm.route_code}
                        onChange={(e) => setRouteForm({ ...routeForm, route_code: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Route Name</label>
                      <input
                        className="form-control"
                        value={routeForm.route_name}
                        onChange={(e) => setRouteForm({ ...routeForm, route_name: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Origin</label>
                      <input
                        className="form-control"
                        value={routeForm.origin}
                        onChange={(e) => setRouteForm({ ...routeForm, origin: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Destination</label>
                      <input
                        className="form-control"
                        value={routeForm.destination}
                        onChange={(e) => setRouteForm({ ...routeForm, destination: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Departure Time</label>
                      <input
                        type="time"
                        className="form-control"
                        value={routeForm.departure_time}
                        onChange={(e) => setRouteForm({ ...routeForm, departure_time: e.target.value })}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Arrival Time</label>
                      <input
                        type="time"
                        className="form-control"
                        value={routeForm.arrival_time}
                        onChange={(e) => setRouteForm({ ...routeForm, arrival_time: e.target.value })}
                        required
                      />
                    </div>
                  </div>
                  <div className="grid-2" style={{ gap: 12 }}>
                    <div className="form-group">
                      <label>Stops (comma-separated)</label>
                      <input
                        className="form-control"
                        value={routeForm.stopsText}
                        onChange={(e) => setRouteForm({ ...routeForm, stopsText: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Vehicle Number</label>
                      <input
                        className="form-control"
                        value={routeForm.vehicle_number}
                        onChange={(e) => setRouteForm({ ...routeForm, vehicle_number: e.target.value })}
                      />
                    </div>
                  </div>
                  <button type="submit" className="btn btn-primary btn-sm">
                    Create Route
                  </button>
                </form>
              </div>
            )}

            <div className="card">
              <h3 className="card-title">Campus Bus &amp; Shuttle Routes</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Code</th>
                      <th>Route</th>
                      <th>Timing</th>
                      <th>Stops</th>
                      <th>Status</th>
                      {isManager && <th>Action</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {routes.map((r) => (
                      <tr key={r.id}>
                        <td>
                          <strong>{r.route_code}</strong>
                        </td>
                        <td>
                          <strong>{r.route_name}</strong>
                          <div style={{ fontSize: "0.86rem", color: "var(--text-secondary)" }}>
                            {r.origin} → {r.destination}
                          </div>
                        </td>
                        <td>
                          {r.departure_time} – {r.arrival_time}
                        </td>
                        <td>{(r.stops || []).join(" • ") || "Direct"}</td>
                        <td>
                          <StatusBadge status={r.is_active ? "APPROVED" : "CANCELLED"} />
                        </td>
                        {isManager && (
                          <td>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => toggleActive(r)}
                            >
                              {r.is_active ? "Disable" : "Enable"}
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                    {routes.length === 0 && (
                      <tr>
                        <td colSpan={isManager ? 6 : 5}>No bus routes configured.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
