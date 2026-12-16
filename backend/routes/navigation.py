"""Dijkstra campus walkway pathfinder and indoor classroom navigation generator."""

import heapq
import math

# Walkable campus walkway junctions (coordinates on 0..100 map)
JUNCTIONS = {
    "J_GATE": {"x": 10.0, "y": 82.0, "label": "Main Gate Plaza"},
    "J_PARK": {"x": 14.0, "y": 64.0, "label": "Entrance Driveway"},
    "J_CLOCK": {"x": 28.0, "y": 65.0, "label": "Central Clock Plaza (Main Block)"},
    "J_MECH": {"x": 28.0, "y": 78.0, "label": "South Academic Walkway"},
    "J_LIB": {"x": 26.0, "y": 40.0, "label": "Central Library Crossroads"},
    "J_ITP": {"x": 45.0, "y": 31.0, "label": "IT Park Atrium Entrance"},
    "J_ECE": {"x": 62.0, "y": 32.0, "label": "ECE Block Walkway"},
    "J_CANTEEN": {"x": 49.0, "y": 52.0, "label": "Central Dining Plaza (Main Canteen)"},
    "J_PG": {"x": 75.0, "y": 46.0, "label": "MBA / MCA PG Complex Courtyard"},
    "J_CONV": {"x": 50.0, "y": 72.0, "label": "Convention Avenue"},
    "J_SNH": {"x": 74.0, "y": 68.0, "label": "SNH Block Courtyard"},
}

EDGES = [
    ("J_GATE", "J_PARK"),
    ("J_PARK", "J_CLOCK"),
    ("J_CLOCK", "J_MECH"),
    ("J_CLOCK", "J_LIB"),
    ("J_CLOCK", "J_CANTEEN"),
    ("J_CLOCK", "J_CONV"),
    ("J_LIB", "J_ITP"),
    ("J_ITP", "J_ECE"),
    ("J_ITP", "J_CANTEEN"),
    ("J_ECE", "J_PG"),
    ("J_CANTEEN", "J_PG"),
    ("J_CANTEEN", "J_CONV"),
    ("J_CANTEEN", "J_SNH"),
    ("J_PG", "J_SNH"),
    ("J_CONV", "J_SNH"),
]

BLOCK_TO_JUNCTION = {
    "Campus Entrance": "J_GATE",
    "Main Block": "J_CLOCK",
    "Mechanical Block": "J_MECH",
    "Central Library": "J_LIB",
    "IT Park": "J_ITP",
    "ECE Block": "J_ECE",
    "MBA / MCA Block": "J_PG",
    "Central Dining Plaza": "J_CANTEEN",
    "Convention Zone": "J_CONV",
    "SNH Block": "J_SNH",
}


def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _nearest_junction(place) -> str:
    if place.place_code == "PARKING":
        return "J_PARK"
    if place.block_name in BLOCK_TO_JUNCTION:
        return BLOCK_TO_JUNCTION[place.block_name]
    best_key = "J_CLOCK"
    best_d = float("inf")
    for k, j in JUNCTIONS.items():
        d = _dist((place.map_x, place.map_y), (j["x"], j["y"]))
        if d < best_d:
            best_d = d
            best_key = k
    return best_key


def _shortest_junction_path(start_key: str, end_key: str) -> list[str]:
    adj: dict[str, list[tuple[str, float]]] = {k: [] for k in JUNCTIONS}
    for u, v in EDGES:
        w = _dist(
            (JUNCTIONS[u]["x"], JUNCTIONS[u]["y"]),
            (JUNCTIONS[v]["x"], JUNCTIONS[v]["y"]),
        )
        adj[u].append((v, w))
        adj[v].append((u, w))

    pq = [(0.0, start_key, [start_key])]
    visited: dict[str, float] = {}
    while pq:
        cost, node, path = heapq.heappop(pq)
        if node == end_key:
            return path
        if node in visited and visited[node] <= cost:
            continue
        visited[node] = cost
        for nxt, w in adj[node]:
            if nxt not in visited or visited[nxt] > cost + w:
                heapq.heappush(pq, (cost + w, nxt, path + [nxt]))
    return [start_key, end_key]


def build_campus_navigation(origin, destination) -> dict:
    """Compute a walkable multi-waypoint path, distance, walk time, and turn-by-turn steps."""
    if origin is None or origin.id == destination.id:
        steps = [f"Starting at {destination.name} ({destination.block_name}, {destination.floor})."]
        if destination.directions_steps:
            steps.extend(destination.directions_steps)
        return {
            "polyline_points": [{"x": destination.map_x, "y": destination.map_y, "label": destination.name}],
            "distance_meters": 0,
            "estimated_minutes": 1,
            "steps": steps,
        }

    start_j = _nearest_junction(origin)
    end_j = _nearest_junction(destination)

    polyline_points = [{"x": origin.map_x, "y": origin.map_y, "label": origin.name}]
    steps = [f"Start at {origin.name} ({origin.block_name}, {origin.floor})."]

    if origin.block_name == destination.block_name:
        # Same complex / building navigation (e.g. MBA Wing -> MCA Wing or Room 101 -> Room 204)
        steps.append(
            f"Stay inside/around {destination.block_name} and head toward {destination.landmark or destination.floor}."
        )
    else:
        if origin.floor not in ("Ground Level", "Ground Floor"):
            steps.append(f"Take the stairs or elevator down to Ground Floor and exit {origin.block_name}.")
        j_path = _shortest_junction_path(start_j, end_j)
        for jk in j_path:
            j = JUNCTIONS[jk]
            polyline_points.append({"x": j["x"], "y": j["y"], "label": j["label"]})
        if len(j_path) == 1:
            steps.append(f"Walk across {JUNCTIONS[j_path[0]]['label']} toward {destination.block_name}.")
        else:
            via_labels = [JUNCTIONS[jk]["label"] for jk in j_path]
            steps.append(f"Walk from {via_labels[0]} to {via_labels[-1]}" + (f" via {' → '.join(via_labels[1:-1])}." if len(via_labels) > 2 else "."))

    polyline_points.append({"x": destination.map_x, "y": destination.map_y, "label": destination.name})

    if destination.directions_steps:
        steps.extend(destination.directions_steps)
    else:
        steps.append(
            f"Enter {destination.block_name} and proceed to {destination.floor}"
            + (f", Room {destination.room_number}." if destination.room_number else ".")
        )

    # Approximate campus scale: 1 map unit ~= 5.5 meters
    total_units = sum(
        _dist(
            (polyline_points[i]["x"], polyline_points[i]["y"]),
            (polyline_points[i + 1]["x"], polyline_points[i + 1]["y"]),
        )
        for i in range(len(polyline_points) - 1)
    )
    distance_meters = max(15, int(round(total_units * 5.5)))
    estimated_minutes = max(1, int(math.ceil(distance_meters / 70.0)))

    return {
        "polyline_points": polyline_points,
        "distance_meters": distance_meters,
        "estimated_minutes": estimated_minutes,
        "steps": steps,
    }
