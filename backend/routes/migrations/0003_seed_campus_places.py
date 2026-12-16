"""Seed Kongu Engineering College campus blocks, classrooms, labs, and canteens."""

from django.db import migrations


def seed_campus_places(apps, schema_editor):
    CampusPlace = apps.get_model("routes", "CampusPlace")
    places = [
        {
            "place_code": "MAIN-GATE",
            "name": "KEC Main Entrance Gate",
            "place_type": "GATE",
            "block_name": "Campus Entrance",
            "floor": "Ground Level",
            "room_number": "",
            "landmark": "Perundurai Road Main Arch",
            "directions_steps": ["You are at the KEC Main Entrance Gate facing Administrative Avenue."],
            "map_x": 12.0,
            "map_y": 82.0,
        },
        {
            "place_code": "ADMIN-BLK",
            "name": "Administrative / Main Block",
            "place_type": "BLOCK",
            "block_name": "Main Block",
            "floor": "Ground Floor",
            "room_number": "",
            "landmark": "Central Lawn & Clock Plaza",
            "directions_steps": ["Walk straight 120m from Main Gate past the central lawn to Main Block portico."],
            "map_x": 32.0,
            "map_y": 64.0,
        },
        {
            "place_code": "LIB-CENTRAL",
            "name": "Central Library (Dr. M.S. Swaminathan Library)",
            "place_type": "FACILITY",
            "block_name": "Central Library",
            "floor": "Ground & 1st Floor",
            "room_number": "",
            "landmark": "North of Main Block",
            "directions_steps": ["Take the walkway left of Main Block for 80m to reach Central Library entrance."],
            "map_x": 28.0,
            "map_y": 38.0,
        },
        {
            "place_code": "ITP-101",
            "name": "IT Park — Classroom 101",
            "place_type": "CLASSROOM",
            "block_name": "IT Park",
            "floor": "First Floor",
            "room_number": "101",
            "landmark": "Behind Central Library",
            "directions_steps": [
                "Enter IT Park main lobby.",
                "Take the central staircase or lift to First Floor.",
                "Turn right along the East Corridor; Classroom 101 is the second door on the left.",
            ],
            "map_x": 48.0,
            "map_y": 26.0,
        },
        {
            "place_code": "ITP-204",
            "name": "IT Park — Classroom 204",
            "place_type": "CLASSROOM",
            "block_name": "IT Park",
            "floor": "Second Floor",
            "room_number": "204",
            "landmark": "IT Park North Wing",
            "directions_steps": [
                "Enter IT Park main lobby.",
                "Ascend to the Second Floor via the North Wing staircase.",
                "Walk 25m down the corridor; Classroom 204 is opposite the CSE Staff Room.",
            ],
            "map_x": 54.0,
            "map_y": 22.0,
        },
        {
            "place_code": "MCA-LAB1",
            "name": "MCA Block — Computer Lab 1",
            "place_type": "LAB",
            "block_name": "MCA Block",
            "floor": "First Floor",
            "room_number": "MCA-L1",
            "landmark": "Adjacent to MCA Mini-Canteen",
            "directions_steps": [
                "Walk past Main Block toward the East Academic Zone (180m).",
                "Enter MCA Block glass entrance.",
                "Climb to the First Floor; Lab 1 is directly ahead beside the Seminar Hall.",
            ],
            "map_x": 72.0,
            "map_y": 42.0,
        },
        {
            "place_code": "MCA-202",
            "name": "MCA Block — Classroom 202",
            "place_type": "CLASSROOM",
            "block_name": "MCA Block",
            "floor": "Second Floor",
            "room_number": "202",
            "landmark": "Above MCA Seminar Hall",
            "directions_steps": [
                "Enter MCA Block main foyer.",
                "Take the main stairs to the Second Floor.",
                "Turn left; Classroom 202 is the second classroom on the right.",
            ],
            "map_x": 76.0,
            "map_y": 36.0,
        },
        {
            "place_code": "SNH-105",
            "name": "SNH Block — Classroom 105",
            "place_type": "CLASSROOM",
            "block_name": "SNH Block",
            "floor": "First Floor",
            "room_number": "105",
            "landmark": "Near Science & Humanities Courtyard",
            "directions_steps": [
                "Head east from Main Block toward the SNH Block courtyard.",
                "Enter SNH Block central entrance and climb to First Floor.",
                "Proceed down the right wing; Classroom 105 is on the courtyard-facing side.",
            ],
            "map_x": 82.0,
            "map_y": 72.0,
        },
        {
            "place_code": "MAIN-CANTEEN",
            "name": "Main Canteen",
            "place_type": "CANTEEN",
            "block_name": "Central Dining Plaza",
            "floor": "Ground Floor",
            "room_number": "Counter 1-4",
            "landmark": "Between IT Park and Maharaja Auditorium",
            "directions_steps": [
                "Walk straight from Main Block toward the Food Court Avenue (150m).",
                "Enter Main Canteen; show your Collection PIN at the pickup counter.",
            ],
            "map_x": 52.0,
            "map_y": 54.0,
        },
        {
            "place_code": "MCA-CANTEEN",
            "name": "MCA Mini-Canteen",
            "place_type": "CANTEEN",
            "block_name": "MCA Block",
            "floor": "Ground Floor",
            "room_number": "Mini-Counter",
            "landmark": "MCA Block Ground Courtyard",
            "directions_steps": [
                "Walk to MCA Block East Courtyard.",
                "The MCA Mini-Canteen pickup counter is on the ground floor veranda.",
            ],
            "map_x": 69.0,
            "map_y": 50.0,
        },
        {
            "place_code": "SNH-CANTEEN",
            "name": "SNH Mini-Canteen",
            "place_type": "CANTEEN",
            "block_name": "SNH Block",
            "floor": "Ground Floor",
            "room_number": "Mini-Counter",
            "landmark": "SNH Block West Porch",
            "directions_steps": [
                "Proceed to SNH Block West Porch.",
                "The SNH Mini-Canteen pickup counter is next to the ground floor notice board.",
            ],
            "map_x": 78.0,
            "map_y": 78.0,
        },
        {
            "place_code": "AUDITORIUM",
            "name": "Maharaja Auditorium",
            "place_type": "FACILITY",
            "block_name": "Convention Zone",
            "floor": "Ground Floor",
            "room_number": "Main Hall",
            "landmark": "South-East of Main Canteen",
            "directions_steps": [
                "Follow the avenue south of Main Canteen for 90m to Maharaja Auditorium entrance.",
            ],
            "map_x": 56.0,
            "map_y": 78.0,
        },
    ]

    for item in places:
        CampusPlace.objects.update_or_create(place_code=item["place_code"], defaults=item)


def unseed_campus_places(apps, schema_editor):
    CampusPlace = apps.get_model("routes", "CampusPlace")
    CampusPlace.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("routes", "0002_campusplace"),
    ]

    operations = [
        migrations.RunPython(seed_campus_places, reverse_code=unseed_campus_places),
    ]
