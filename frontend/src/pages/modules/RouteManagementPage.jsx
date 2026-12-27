import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { routesApi } from "../../api/client";
import KecCampusMap, {
  EXTRA_CAMPUS_LANDMARKS,
  getPlaceLatLng,
  haversineMeters,
} from "../../components/KecCampusMap";
import KecLogo from "../../components/KecLogo";
import ThemeToggle from "../../components/ThemeToggle";
import { useAuth } from "../../context/AuthContext";
import { fetchWalkingRoute } from "../../utils/osrmRouting";

const BLOCK_FILTERS = [
  { label: "All Campus", query: "" },
  { label: "MBA / MCA Block", query: "MBA / MCA" },
  { label: "IT Park", query: "IT Park" },
  { label: "SNH Block", query: "SNH" },
  { label: "ECE Block", query: "ECE" },
  { label: "Canteens", query: "Canteen" },
];

export default function RouteManagementPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const activeRoles = user?.active_roles || [];
  const isManager = activeRoles.includes("ROUTE_MANAGER") || activeRoles.includes("MAIN_ADMIN");

  const [allPlaces, setAllPlaces] = useState([]);
  const [places, setPlaces] = useState([]);
  const [searchQuery, setSearchQuery] = useState(searchParams.get("search") || "");
  const [typeFilter, setTypeFilter] = useState("");
  const [blockChip, setBlockChip] = useState("");
  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState(searchParams.get("to") || "");
  const [navResult, setNavResult] = useState(null);
  const [userLocation, setUserLocation] = useState(null);
  const [useGpsOrigin, setUseGpsOrigin] = useState(false);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState("");
  const [isLiveTracking, setIsLiveTracking] = useState(false);
  const [roadRoute, setRoadRoute] = useState(null);
  const [routingLoading, setRoutingLoading] = useState(false);
  const [routingError, setRoutingError] = useState("");
  const [activeStepIdx, setActiveStepIdx] = useState(null);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [showAllSteps, setShowAllSteps] = useState(false);
  const watchIdRef = useRef(null);

  const speakText = (text) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window) || !text) return;
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = "en-IN";
      utter.rate = 0.96;
      window.speechSynthesis.speak(utter);
    } catch {
      // Ignore browsers that block autoplay speech
    }
  };

  useEffect(() => {
    return () => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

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
  }, []);

  const stopLiveTracking = () => {
    if (watchIdRef.current !== null && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
    }
    setIsLiveTracking(false);
  };

  useEffect(() => {
    return () => stopLiveTracking();
  }, []);

  const handleToggleLiveTracking = () => {
    if (isLiveTracking) {
      stopLiveTracking();
      return;
    }
    if (!navigator.geolocation) {
      setLocationError("Geolocation is not supported by this browser.");
      return;
    }
    setLocationError("");
    setUseGpsOrigin(true);
    setFromId("__GPS__");
    setIsLiveTracking(true);
    watchIdRef.current = navigator.geolocation.watchPosition(
      (pos) => {
        setUserLocation({
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        });
      },
      (err) => {
        stopLiveTracking();
        if (err.code === 1) {
          setLocationError("Location permission denied. Allow location access to enable live navigation.");
        } else {
          setLocationError("Unable to track live GPS position right now.");
        }
      },
      { enableHighAccuracy: true, maximumAge: 3000, timeout: 15000 }
    );
  };

  const handleLocateMe = () => {
    if (!navigator.geolocation) {
      setLocationError("Geolocation is not supported by this browser.");
      return;
    }
    setLocating(true);
    setLocationError("");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const loc = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        };
        setUserLocation(loc);
        setUseGpsOrigin(true);
        setFromId("__GPS__");
        setLocating(false);
      },
      (err) => {
        setLocating(false);
        if (err.code === 1) {
          setLocationError("Location permission denied. Allow location access in your browser to see your position.");
        } else if (err.code === 2) {
          setLocationError("Current location is unavailable right now. Try again outside or check device GPS.");
        } else {
          setLocationError("Location request timed out. Please try again.");
        }
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 15000 }
    );
  };

  const handleNavigate = async (originVal = fromId, destVal = toId) => {
    if (!destVal) {
      setError("Select a destination classroom, lab, block, hostel, or canteen.");
      return;
    }
    setError("");

    const originList = allPlaces.length ? allPlaces : places;
    const isExtOrigin = String(originVal).startsWith("ext-");
    const isExtDest = String(destVal).startsWith("ext-");

    // For OSM landmarks (hostels, EEE, Chemical & Food, etc.) not yet in backend DB,
    // handle navigation locally using their verified OSM coordinates + OpenRouteService.
    if (isExtOrigin || isExtDest) {
      const originObj =
        originVal === "__GPS__"
          ? null
          : isExtOrigin
            ? EXTRA_CAMPUS_LANDMARKS.find((p) => p.id === originVal)
            : originList.find((p) => String(p.id) === String(originVal));
      const destObj = isExtDest
        ? EXTRA_CAMPUS_LANDMARKS.find((p) => p.id === destVal)
        : originList.find((p) => String(p.id) === String(destVal));

      if (!destObj) return;
      const dist =
        originObj && destObj
          ? haversineMeters(getPlaceLatLng(originObj), getPlaceLatLng(destObj))
          : 0;
      setNavResult({
        origin: originObj,
        destination: destObj,
        distance_meters: dist,
        estimated_minutes: Math.max(1, Math.ceil(dist / 75)),
        steps: destObj.directions_steps || [`Walk directly to ${destObj.name}.`],
      });
      return;
    }

    const apiOrigin = originVal === "__GPS__" ? "" : originVal;
    try {
      const res = await routesApi.navigate(apiOrigin, destVal);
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

  const basePlaces = allPlaces.length ? allPlaces : places;
  const allSelectablePlaces = [
    ...basePlaces,
    ...EXTRA_CAMPUS_LANDMARKS.filter(
      (lm) => !basePlaces.some((p) => p.place_code === lm.place_code)
    ),
  ];

  const originPlace = navResult?.origin;
  const destPlace =
    navResult?.destination ||
    allSelectablePlaces.find((p) => String(p.id) === String(toId));
  const visibleMapPlaces = places.length > 0 ? places : allPlaces;

  // Fetch real high-resolution curved pedestrian route from OSRM (captures every slight bend & turn)
  useEffect(() => {
    if (!destPlace) {
      setRoadRoute(null);
      setRoutingError("");
      setActiveStepIdx(null);
      return;
    }

    const originLatLng =
      useGpsOrigin && userLocation
        ? [userLocation.lat, userLocation.lng]
        : originPlace
          ? getPlaceLatLng(originPlace)
          : null;

    if (!originLatLng) return;

    const destLatLng = getPlaceLatLng(destPlace);
    if (!useGpsOrigin && originPlace?.id === destPlace.id) {
      setRoadRoute(null);
      setRoutingError("");
      setActiveStepIdx(null);
      return;
    }

    const controller = new AbortController();
    setRoutingLoading(true);
    setRoutingError("");

    fetchWalkingRoute(originLatLng, destLatLng, controller.signal, destPlace.name)
      .then((res) => {
        setRoadRoute(res);
        setActiveStepIdx(res.steps.length > 0 ? 0 : null);
        setRoutingLoading(false);
        if (voiceEnabled && res.steps.length > 0) {
          speakText(res.steps[0].text);
        }
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setRoadRoute(null);
        setRoutingError("Live road-path router unavailable right now; showing campus directions.");
        setRoutingLoading(false);
      });

    return () => controller.abort();
  }, [
    destPlace?.id,
    originPlace?.id,
    useGpsOrigin,
    userLocation ? Math.round(userLocation.lat * 10000) : null,
    userLocation ? Math.round(userLocation.lng * 10000) : null,
  ]);

  const gpsDistanceMeters =
    useGpsOrigin && userLocation && destPlace
      ? haversineMeters([userLocation.lat, userLocation.lng], getPlaceLatLng(destPlace))
      : null;
  const gpsMinutes = gpsDistanceMeters !== null ? Math.max(1, Math.ceil(gpsDistanceMeters / 75)) : null;

  // Build indoor floor guidance so voice explicitly announces "Go to First Floor / Second Floor"
  const indoorFloorSteps = destPlace
    ? (() => {
        const list = [];
        const hasFloor =
          destPlace.floor &&
          !["All Floors", "Campus Block", "Hostel Block", "Ground Level"].includes(destPlace.floor);
        if (hasFloor) {
          list.push(
            `Inside ${destPlace.block_name}, go to ${destPlace.floor}${
              destPlace.room_number ? `, Room ${destPlace.room_number}` : ""
            }.`
          );
        }
        if (destPlace.directions_steps?.length) {
          destPlace.directions_steps.forEach((s) => {
            if (!list.includes(s)) list.push(s);
          });
        }
        return list;
      })()
    : [];

  const handleToggleVoice = () => {
    if (voiceEnabled) {
      setVoiceEnabled(false);
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
      return;
    }
    setVoiceEnabled(true);
    const activeOutdoor = roadRoute?.steps?.[activeStepIdx ?? 0];
    const parts = [];
    if (activeOutdoor) parts.push(activeOutdoor.text);
    if (indoorFloorSteps.length > 0) parts.push(indoorFloorSteps[0]);
    if (parts.length > 0) speakText(parts.join(". "));
  };

  const handleSpeakFullRoute = () => {
    const allTexts = [
      ...(roadRoute?.steps?.map((s) => s.text) || []),
      ...indoorFloorSteps,
    ];
    if (allTexts.length === 0) return;
    setVoiceEnabled(true);
    speakText(allTexts.join(". "));
  };

  const handleStepClick = (idx) => {
    setActiveStepIdx(idx);
    const st = roadRoute?.steps?.[idx];
    if (st && voiceEnabled) {
      speakText(st.text);
    }
  };

  const googleMapsUrl = destPlace
    ? (() => {
        const [dLat, dLng] = getPlaceLatLng(destPlace);
        const base = `https://www.google.com/maps/dir/?api=1&travelmode=walking&destination=${dLat},${dLng}`;
        if (useGpsOrigin && userLocation) {
          return `${base}&origin=${userLocation.lat},${userLocation.lng}`;
        }
        if (originPlace) {
          const [oLat, oLng] = getPlaceLatLng(originPlace);
          return `${base}&origin=${oLat},${oLng}`;
        }
        return base;
      })()
    : null;

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="student-header">
        <KecLogo
          subtitle={
            isManager
              ? "Kongu Engineering College · Map & Route Management"
              : "Kongu Engineering College · Campus Map"
          }
        />
        <nav className="student-nav">
          <Link to="/workspace">Workspace</Link>
          <ThemeToggle />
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
            <h2>Campus Map &amp; Directions</h2>
            <div style={{ fontSize: "0.92rem", color: "var(--text-secondary)", marginTop: 4 }}>
              Find your current location, pick any block or classroom, and follow step-by-step directions.
            </div>
          </div>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}
        {message && <div className="alert alert-success">{message}</div>}

        <div className="chip-row">
              {BLOCK_FILTERS.map((chip) => (
                <button
                  key={chip.label}
                  type="button"
                  className={`chip-btn ${blockChip === chip.query ? "active" : ""}`}
                  onClick={() => handleBlockChip(chip.query)}
                >
                  {chip.label}
                </button>
              ))}
            </div>

            <div className="campus-map-layout">
              <div className="card" style={{ marginBottom: 0 }}>
                <KecCampusMap
                  places={visibleMapPlaces}
                  originPlace={originPlace}
                  destPlace={destPlace}
                  roadRoute={roadRoute}
                  activeStepIdx={activeStepIdx}
                  userLocation={userLocation}
                  useGpsOrigin={useGpsOrigin}
                  locating={locating}
                  isLiveTracking={isLiveTracking}
                  locationError={locationError}
                  onLocateMe={handleLocateMe}
                  onToggleLiveTracking={handleToggleLiveTracking}
                  onSelectPlace={(p) => {
                    setToId(String(p.id));
                    handleNavigate(fromId, String(p.id));
                  }}
                />
              </div>

              <div className="card campus-directions-card" style={{ marginBottom: 0 }}>
                <h3 className="card-title">Directions</h3>
                <div className="form-group">
                  <label>Starting point</label>
                  <select
                    className="form-control"
                    value={fromId}
                    onChange={(e) => {
                      const val = e.target.value;
                      if (val === "__GPS__") {
                        setFromId("__GPS__");
                        if (!userLocation) {
                          handleLocateMe();
                        } else {
                          setUseGpsOrigin(true);
                        }
                        return;
                      }
                      setUseGpsOrigin(false);
                      setFromId(val);
                      if (toId) handleNavigate(val, toId);
                    }}
                  >
                    <option value="__GPS__">
                      {userLocation
                        ? `My Current Location (GPS ±${Math.round(userLocation.accuracy || 0)} m)`
                        : "My Current Location (use GPS)"}
                    </option>
                    {allSelectablePlaces.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Destination</label>
                  <select
                    className="form-control"
                    value={toId}
                    onChange={(e) => {
                      setToId(e.target.value);
                      handleNavigate(fromId, e.target.value);
                    }}
                  >
                    <option value="">Select destination</option>
                    {allSelectablePlaces.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.floor})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="dir-action-row">
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => handleNavigate(fromId, toId)}
                  >
                    Show Directions
                  </button>
                  <button
                    type="button"
                    className={`btn btn-sm ${voiceEnabled ? "btn-success" : "btn-secondary"}`}
                    onClick={handleToggleVoice}
                  >
                    {voiceEnabled ? "Voice On" : "Voice Off"}
                  </button>
                  {destPlace && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={handleSpeakFullRoute}
                    >
                      Speak Route
                    </button>
                  )}
                  {googleMapsUrl && (
                    <a
                      href={googleMapsUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-secondary btn-sm"
                    >
                      Google Maps
                    </a>
                  )}
                </div>

                {destPlace && navResult ? (
                  <div>
                    {roadRoute?.steps?.length > 0 && (
                      <div className="nav-banner">
                        <span className="nav-banner-icon">
                          {(roadRoute.steps[activeStepIdx ?? 0] || roadRoute.steps[0]).symbol}
                        </span>
                        <div className="nav-banner-main">
                          <div className="nav-banner-title">
                            {(roadRoute.steps[activeStepIdx ?? 0] || roadRoute.steps[0]).text}
                          </div>
                          <div className="nav-banner-meta">
                            Step {(activeStepIdx ?? 0) + 1} of {roadRoute.steps.length} ·{" "}
                            {roadRoute.distanceLabel} · ~{roadRoute.durationMinutes} min walk
                            {isLiveTracking ? " · Live GPS" : ""}
                          </div>
                        </div>
                        <div style={{ display: "flex", gap: 4 }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{
                              background: "rgba(255,255,255,0.16)",
                              color: "#fff",
                              padding: "4px 8px",
                            }}
                            disabled={(activeStepIdx ?? 0) <= 0}
                            onClick={() => handleStepClick(Math.max(0, (activeStepIdx ?? 0) - 1))}
                            title="Previous step"
                          >
                            ‹
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{
                              background: "rgba(255,255,255,0.16)",
                              color: "#fff",
                              padding: "4px 8px",
                            }}
                            disabled={(activeStepIdx ?? 0) >= roadRoute.steps.length - 1}
                            onClick={() =>
                              handleStepClick(
                                Math.min(roadRoute.steps.length - 1, (activeStepIdx ?? 0) + 1)
                              )
                            }
                            title="Next step"
                          >
                            ›
                          </button>
                        </div>
                      </div>
                    )}

                    <div className="alert alert-info">
                      <strong>{destPlace.name}</strong>
                      <div style={{ marginTop: 4, fontSize: "0.87rem" }}>
                        {destPlace.block_name} · {destPlace.floor}
                        {destPlace.room_number ? ` · Room ${destPlace.room_number}` : ""}
                      </div>
                      {destPlace.landmark && (
                        <div style={{ marginTop: 2, fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                          Near {destPlace.landmark}
                        </div>
                      )}
                      <div style={{ marginTop: 6, fontSize: "0.86rem", fontWeight: 600 }}>
                        {routingLoading
                          ? "Finding shortest campus & walkway route..."
                          : roadRoute
                            ? `${roadRoute.distanceLabel} via ${roadRoute.source?.includes("Campus") ? "inside campus walkways" : "walkways"} (~${roadRoute.durationMinutes} min walk)${roadRoute.savedMeters > 15 ? ` · ${roadRoute.savedMeters} m shorter than road` : ""}`
                            : gpsDistanceMeters !== null
                              ? `Approx. ${gpsDistanceMeters >= 1000 ? `${(gpsDistanceMeters / 1000).toFixed(2)} km` : `${gpsDistanceMeters} m`} straight-line (~${gpsMinutes} min walk)`
                              : `Approx. ${navResult.distance_meters} m (${navResult.estimated_minutes} min walk)`}
                      </div>
                    </div>

                    {routingError && (
                      <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: 10 }}>
                        {routingError}
                      </div>
                    )}

                    {roadRoute?.steps?.length > 0 ? (
                      <>
                        <button
                          type="button"
                          className="steps-toggle-btn"
                          onClick={() => setShowAllSteps((v) => !v)}
                        >
                          <span>
                            {showAllSteps
                              ? "Hide full route steps"
                              : `Show all steps (${roadRoute.steps.length + indoorFloorSteps.length})`}
                          </span>
                          <span>{showAllSteps ? "▴" : "▾"}</span>
                        </button>

                        {showAllSteps && (
                          <div style={{ marginTop: 10 }}>
                            <div style={{ fontSize: "0.76rem", fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: 6 }}>
                              Turn-by-turn route (click to focus)
                            </div>
                            <ul className="turn-list">
                              {roadRoute.steps.map((st, idx) => (
                                <li
                                  key={idx}
                                  className={`turn-item ${idx === activeStepIdx ? "is-active" : ""}`}
                                  style={{ cursor: "pointer" }}
                                  onClick={() => handleStepClick(idx)}
                                >
                                  <span className="turn-icon">{st.symbol}</span>
                                  <div className="turn-body">
                                    <div>{st.text}</div>
                                    {st.distanceMeters > 0 && (
                                      <div className="turn-dist">{st.distanceLabel}</div>
                                    )}
                                  </div>
                                </li>
                              ))}
                            </ul>

                            {indoorFloorSteps.length > 0 && (
                              <div style={{ marginTop: 12 }}>
                                <div style={{ fontSize: "0.76rem", fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: 6 }}>
                                  Inside {destPlace.block_name} (tap to hear)
                                </div>
                                <ol className="step-list">
                                  {indoorFloorSteps.map((s, idx) => (
                                    <li
                                      key={idx}
                                      style={{ cursor: "pointer" }}
                                      onClick={() => speakText(s)}
                                    >
                                      {s}
                                    </li>
                                  ))}
                                </ol>
                              </div>
                            )}
                          </div>
                        )}
                      </>
                    ) : (
                      <ol className="step-list">
                        {useGpsOrigin && userLocation && (
                          <li>
                            Walk from your current GPS position ({userLocation.lat.toFixed(5)}, {userLocation.lng.toFixed(5)}) toward {destPlace.block_name}.
                          </li>
                        )}
                        {(useGpsOrigin && destPlace.directions_steps?.length
                          ? destPlace.directions_steps
                          : navResult.steps
                        ).map((s, idx) => (
                          <li key={idx}>{s}</li>
                        ))}
                      </ol>
                    )}
                  </div>
                ) : (
                  <p style={{ color: "var(--text-secondary)", fontSize: "0.92rem" }}>
                    Select a destination or click any pin on the map to view walking steps.
                  </p>
                )}
              </div>
            </div>

            {isManager && (
              <div className="card" style={{ marginTop: 22 }}>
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
      </main>
    </div>
  );
}
