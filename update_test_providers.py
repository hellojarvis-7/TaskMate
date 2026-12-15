
from datetime import time

from users.models import User
from servicers.models import ProviderProfile

providers = [
    {
        "username": "provider04",
        "bio": "Professional house cleaner specializing in deep home cleaning, kitchen cleaning, bathroom sanitation and regular household maintenance. Focused on hygienic and reliable service.",
        "skills": "Deep cleaning, kitchen cleaning, bathroom cleaning, floor cleaning, dust removal, household sanitation",
        "area": "Bhaktapur, Madhyapur Thimi",
        "experience": 3,
        "phone": "9800000001",
    },
    {
        "username": "provider05",
        "bio": "Experienced sofa cleaning specialist providing fabric sofa washing, stain removal, steam cleaning and upholstery care for homes and offices.",
        "skills": "Sofa steam washing, upholstery cleaning, stain removal, fabric care, furniture cleaning",
        "area": "Kathmandu, Baneshwor",
        "experience": 4,
        "phone": "9800000002",
    },
    {
        "username": "provider06",
        "bio": "AC technician experienced in air conditioner servicing, cooling problems, installation support and routine maintenance for residential spaces.",
        "skills": "AC servicing, cooling inspection, AC maintenance, troubleshooting, installation support",
        "area": "Lalitpur, Satdobato",
        "experience": 5,
        "phone": "9800000003",
    },
    {
        "username": "provider07",
        "bio": "Professional plumber handling water leakage, tap installation, pipe repairs, bathroom fittings and common household plumbing problems.",
        "skills": "Pipe repair, tap installation, leakage repair, bathroom plumbing, drainage maintenance",
        "area": "Bhaktapur, Suryabinayak",
        "experience": 6,
        "phone": "9800000004",
    },
    {
        "username": "provider08",
        "bio": "Fan repair technician providing ceiling fan inspection, electrical connection checks, fan servicing and troubleshooting.",
        "skills": "Ceiling fan repair, fan installation, wiring checks, motor inspection, fan maintenance",
        "area": "Kathmandu, Koteshwor",
        "experience": 2,
        "phone": "9800000005",
    },
    {
        "username": "provider09",
        "bio": "Washing machine technician experienced in diagnosing washing machine faults, drainage problems, spinning issues and general appliance maintenance.",
        "skills": "Washing machine repair, drainage troubleshooting, spin cycle repair, appliance inspection, maintenance",
        "area": "Lalitpur, Imadol",
        "experience": 4,
        "phone": "9800000006",
    },
    {
        "username": "provider10",
        "bio": "Refrigerator technician specializing in cooling problems, refrigerator inspection, door seal issues and general refrigerator maintenance.",
        "skills": "Refrigerator repair, cooling inspection, appliance troubleshooting, maintenance, door seal checks",
        "area": "Kathmandu, Chabahil",
        "experience": 7,
        "phone": "9800000007",
    },
    {
        "username": "provider11",
        "bio": "Qualified electrical service provider handling household wiring repairs, electrical fault inspection and safe electrical maintenance.",
        "skills": "Electrical wiring, fault detection, switchboard repair, electrical maintenance, safety inspection",
        "area": "Bhaktapur, Thimi",
        "experience": 5,
        "phone": "9800000008",
    },
    {
        "username": "provider12",
        "bio": "Geyser repair technician experienced in diagnosing heating problems, checking electrical connections and maintaining household water heaters.",
        "skills": "Geyser repair, water heater inspection, heating troubleshooting, electrical checks, maintenance",
        "area": "Kathmandu, Kalanki",
        "experience": 3,
        "phone": "9800000009",
    },
    {
        "username": "provider13",
        "bio": "Technician specializing in repairing lights, switches, sockets and common household electrical connection problems.",
        "skills": "Light installation, switch repair, socket repair, wiring inspection, electrical troubleshooting",
        "area": "Lalitpur, Jawalakhel",
        "experience": 6,
        "phone": "9800000010",
    },
]

working_days = [
    "Sunday", "Monday", "Tuesday",
    "Wednesday", "Thursday", "Friday"
]

for item in providers:
    user = User.objects.get(username=item["username"])
    user.phone_number = item["phone"]
    user.location_address = item["area"]
    user.is_approved = True
    user.save()

    profile = ProviderProfile.objects.get(user=user)
    profile.bio = item["bio"]
    profile.skills = item["skills"]
    profile.years_experience = item["experience"]
    profile.service_area = item["area"]
    profile.working_days = working_days
    profile.working_start_time = time(9, 0)
    profile.working_end_time = time(17, 0)
    profile.save()

    print(f"Updated profile: {item['username']}")

print("All 10 provider profiles updated successfully.")
