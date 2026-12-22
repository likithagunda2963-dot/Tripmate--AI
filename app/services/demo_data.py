"""Curated Demo Mode datasets and dynamic travel generators.

Provides realistic, culturally accurate flights, hotels, day-by-day itineraries,
food spots, and travel tips when external API keys are unset or unavailable.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any


CITY_CODES: dict[str, str] = {
    "hyderabad": "HYD",
    "goa": "GOI",
    "north goa": "GOX",
    "south goa": "GOI",
    "panaji": "GOI",
    "mumbai": "BOM",
    "delhi": "DEL",
    "new delhi": "DEL",
    "bengaluru": "BLR",
    "bangalore": "BLR",
    "chennai": "MAA",
    "kolkata": "CCU",
    "pune": "PNQ",
    "jaipur": "JAI",
    "udaipur": "UDR",
    "kochi": "COK",
    "cochin": "COK",
    "kerala": "COK",
    "munnar": "COK",
    "alleppey": "COK",
    "trivandrum": "TRV",
    "thiruvananthapuram": "TRV",
    "manali": "KUU",
    "shimla": "SLV",
    "leh": "IXL",
    "ladakh": "IXL",
    "varanasi": "VNS",
    "agra": "AGR",
    "amritsar": "ATQ",
    "ahmedabad": "AMD",
    "guwahati": "GAU",
    "andaman": "IXZ",
    "port blair": "IXZ",
    "rishikesh": "DED",
    "dehradun": "DED",
    "ooty": "CJB",
    "coorg": "IXE",
    "pondicherry": "PNY",
    "dubai": "DXB",
    "bangkok": "BKK",
    "singapore": "SIN",
    "bali": "DPS",
    "maldives": "MLE",
    "paris": "CDG",
    "london": "LHR",
    "tokyo": "NRT",
    "rome": "FCO",
    "switzerland": "ZRH",
    "zurich": "ZRH",
    "phuket": "HKT",
    "kuala lumpur": "KUL",
    "colombo": "CMB",
    "kathmandu": "KTM",
    "visakhapatnam": "VTZ",
    "vizag": "VTZ",
    "vijayawada": "VGA",
    "tirupati": "TIR",
}

DESTINATION_IMAGES: dict[str, list[str]] = {
    "goa": [
        "https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1571896349842-33c89424de2d?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=900&q=80",
    ],
    "jaipur": [
        "https://images.unsplash.com/photo-1599661046289-e31897846e41?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1542314831-068cd1dbfeeb?auto=format&fit=crop&w=900&q=80",
    ],
    "manali": [
        "https://images.unsplash.com/photo-1626621341517-bbf3d9990a23?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1587061949409-02df41d5e562?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=900&q=80",
    ],
    "kerala": [
        "https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1571003123894-1f0594d2b5d9?auto=format&fit=crop&w=900&q=80",
    ],
    "default": [
        "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=900&q=80",
    ],
}

HOTEL_GALLERY = [
    "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1582719508461-905c673771fd?auto=format&fit=crop&w=900&q=80",
]


def get_iata_code(city: str) -> str:
    key = city.strip().lower()
    if key in CITY_CODES:
        return CITY_CODES[key]
    for name, code in CITY_CODES.items():
        if name in key or key in name:
            return code
    letters = "".join(ch for ch in city.upper() if ch.isalpha())
    return (letters[:3] or "DST").ljust(3, "X")


def is_international(origin: str, destination: str) -> bool:
    intl = {
        "dubai", "bangkok", "singapore", "bali", "maldives", "paris", "london",
        "tokyo", "rome", "switzerland", "zurich", "phuket", "kuala lumpur",
        "colombo", "kathmandu",
    }
    o_intl = any(k in origin.lower() for k in intl)
    d_intl = any(k in destination.lower() for k in intl)
    return o_intl != d_intl


def get_demo_flights(
    origin: str,
    origin_code: str,
    destination: str,
    destination_code: str,
    travelers: int,
    travel_style: str = "Standard",
    budget: float = 50000.0,
) -> list[dict[str, Any]]:
    """Return realistic round-trip flight options scaled to the route and budget."""
    intl = is_international(origin, destination)
    dest_lower = destination.lower()

    if intl:
        base_fares = [24500, 27800, 32900, 41500]
        airlines = [
            ("IndiGo", "6E-1421", "05:40", "10:15", "4h 35m", "Non-stop"),
            ("Air India", "AI-963", "09:15", "13:55", "4h 40m", "Non-stop"),
            ("Vistara", "UK-201", "14:10", "19:00", "4h 50m", "1 stop"),
            ("Emirates", "EK-527", "10:05", "14:25", "4h 20m", "Non-stop"),
        ]
    elif "goa" in dest_lower:
        # Tuned so Hyderabad -> Goa for 2 people fits cleanly inside ₹50,000!
        base_fares = [5800, 6400, 7200, 8900]
        airlines = [
            ("IndiGo", "6E-6412", "06:25", "07:50", "1h 25m", "Non-stop"),
            ("Air India Express", "IX-2814", "10:15", "11:45", "1h 30m", "Non-stop"),
            ("Akasa Air", "QP-1308", "14:40", "16:10", "1h 30m", "Non-stop"),
            ("Air India", "AI-843", "18:20", "19:50", "1h 30m", "Non-stop"),
        ]
    else:
        base_fares = [6600, 7400, 8500, 10200]
        airlines = [
            ("IndiGo", "6E-512", "06:50", "08:55", "2h 05m", "Non-stop"),
            ("Air India Express", "IX-1142", "11:10", "13:25", "2h 15m", "Non-stop"),
            ("Akasa Air", "QP-1504", "15:30", "17:40", "2h 10m", "Non-stop"),
            ("Air India", "AI-541", "19:05", "21:15", "2h 10m", "Non-stop"),
        ]

    # Pick recommended flight based on style / budget
    recommended_idx = 0
    if travel_style == "Luxury":
        recommended_idx = 3
    elif travel_style in ("Standard", "Family") and budget >= base_fares[1] * travelers * 3.5:
        recommended_idx = 1

    badges = ["Lowest Fare", "Best Balance", "Flexible Timing", "Full Service"]
    notes_pool = [
        "Round-trip estimate per traveller. Early morning departure gives you almost a full Day 1.",
        "Round-trip estimate per traveller. Ideal mid-morning slot with reliable on-time record.",
        "Round-trip estimate per traveller. Convenient afternoon flight with comfortable seating.",
        "Round-trip estimate per traveller. Includes complimentary hot meal and priority check-in.",
    ]

    flights: list[dict[str, Any]] = []
    for idx, (airline, number, dep, arr, dur, stops) in enumerate(airlines):
        pp = float(base_fares[idx])
        flights.append(
            {
                "id": f"demo-flt-{idx + 1}",
                "airline": airline,
                "flight_number": number,
                "origin": origin.title(),
                "origin_code": origin_code,
                "destination": destination.title(),
                "destination_code": destination_code,
                "departure_time": dep,
                "arrival_time": arr,
                "duration": dur,
                "stops": stops,
                "cabin_class": "Business" if travel_style == "Luxury" and idx == 3 else "Economy",
                "price_per_person": pp,
                "total_price": pp * max(1, travelers),
                "baggage": "25 kg check-in + 7 kg cabin" if idx == 3 else "15 kg check-in + 7 kg cabin",
                "recommended": idx == recommended_idx,
                "badge": "Recommended" if idx == recommended_idx else badges[idx],
                "source": "Demo Data",
                "notes": notes_pool[idx],
            }
        )
    return flights


def get_demo_hotels(
    destination: str,
    nights: int,
    travelers: int,
    travel_style: str = "Standard",
    budget: float = 50000.0,
) -> list[dict[str, Any]]:
    """Return Budget, Recommended, and Premium hotel options for the destination."""
    nights = max(1, nights)
    rooms = max(1, (travelers + 1) // 2)
    dest_lower = destination.lower()

    # Use curated Goa hotels for the signature demo scenario
    if "goa" in dest_lower:
        raw_hotels = [
            {
                "id": "hotel-budget",
                "name": "Zostel Goa (Anjuna Private Room)",
                "category": "Budget",
                "location": "Anjuna, North Goa",
                "area": "10 min walk to Anjuna Beach",
                "rating": 4.4,
                "reviews_count": 1240,
                "price_per_night": 2100.0,
                "amenities": ["Free Wi-Fi", "Pool", "Cafe", "Scooter Rental", "AC"],
                "highlights": "Social, clean boutique stay near cliffs, flea markets, and sunset cafes.",
                "image_url": HOTEL_GALLERY[0],
            },
            {
                "id": "hotel-recommended",
                "name": "Casa Baga Boutique Resort",
                "category": "Recommended",
                "location": "Calangute–Baga Belt, North Goa",
                "area": "400 m from Baga Beach",
                "rating": 4.6,
                "reviews_count": 865,
                "price_per_night": 3200.0,
                "amenities": ["Breakfast Included", "Swimming Pool", "Free Wi-Fi", "Beach Access", "Travel Desk"],
                "highlights": "Best balance of comfort, beach proximity, and value for couples and small groups.",
                "image_url": HOTEL_GALLERY[1],
            },
            {
                "id": "hotel-premium",
                "name": "Taj Fort Aguada Resort & Spa",
                "category": "Premium",
                "location": "Sinquerim, North Goa",
                "area": "Cliffside above Sinquerim Beach",
                "rating": 4.8,
                "reviews_count": 2180,
                "price_per_night": 7800.0,
                "amenities": ["Private Beach", "Infinity Pool", "Luxury Spa", "Fine Dining", "Sea-View Suites"],
                "highlights": "Iconic seaside luxury resort with Portuguese-Goan charm and sunset lawns.",
                "image_url": HOTEL_GALLERY[2],
            },
        ]
    elif "jaipur" in dest_lower:
        raw_hotels = [
            {
                "id": "hotel-budget",
                "name": "Moustache Jaipur Heritage Hostel",
                "category": "Budget",
                "location": "MI Road, Jaipur",
                "area": "Central Pink City",
                "rating": 4.5,
                "reviews_count": 980,
                "price_per_night": 1900.0,
                "amenities": ["Rooftop Cafe", "Free Wi-Fi", "AC", "City Tours"],
                "highlights": "Stylish budget stay with Nahargarh Fort sunset views from the terrace.",
                "image_url": HOTEL_GALLERY[0],
            },
            {
                "id": "hotel-recommended",
                "name": "Alsisar Haveli Heritage Hotel",
                "category": "Recommended",
                "location": "Sansar Chandra Road, Jaipur",
                "area": "Near Old City Bazaars",
                "rating": 4.6,
                "reviews_count": 740,
                "price_per_night": 3800.0,
                "amenities": ["Courtyard Pool", "Breakfast Included", "Heritage Architecture", "Free Wi-Fi"],
                "highlights": "Authentic Rajasthani haveli blending royal decor with modern amenities.",
                "image_url": HOTEL_GALLERY[1],
            },
            {
                "id": "hotel-premium",
                "name": "Rambagh Palace Retreat",
                "category": "Premium",
                "location": "Bhawani Singh Road, Jaipur",
                "area": "Royal Heritage Quarter",
                "rating": 4.9,
                "reviews_count": 1650,
                "price_per_night": 11500.0,
                "amenities": ["Royal Spa", "Gardens", "Fine Dining", "Pool", "Butler Service"],
                "highlights": "Unmatched palatial luxury experience surrounded by manicured gardens.",
                "image_url": HOTEL_GALLERY[2],
            },
        ]
    elif "manali" in dest_lower:
        raw_hotels = [
            {
                "id": "hotel-budget",
                "name": "The Hosteller Old Manali",
                "category": "Budget",
                "location": "Old Manali",
                "area": "Riverside Cafe Lane",
                "rating": 4.4,
                "reviews_count": 820,
                "price_per_night": 1700.0,
                "amenities": ["Mountain View", "Free Wi-Fi", "Cafe", "Bonfire", "Heating"],
                "highlights": "Cosy wooden interiors overlooking apple orchards and snow peaks.",
                "image_url": HOTEL_GALLERY[0],
            },
            {
                "id": "hotel-recommended",
                "name": "Snow Valley Resorts & Spa",
                "category": "Recommended",
                "location": "Log Huts Area, Manali",
                "area": "Quiet Pine Forest Slope",
                "rating": 4.6,
                "reviews_count": 1120,
                "price_per_night": 3400.0,
                "amenities": ["Valley View Balcony", "Breakfast Included", "Heated Rooms", "Travel Desk", "Spa"],
                "highlights": "Panoramic Himalayan views close to Mall Road yet peacefully tucked away.",
                "image_url": HOTEL_GALLERY[1],
            },
            {
                "id": "hotel-premium",
                "name": "The Himalayan Luxury Castle",
                "category": "Premium",
                "location": "Hadimba Road, Manali",
                "area": "Near Hadimba Temple",
                "rating": 4.8,
                "reviews_count": 690,
                "price_per_night": 8400.0,
                "amenities": ["Fireplace Suites", "Outdoor Pool", "Fine Dining", "Orchard Walks", "Spa"],
                "highlights": "Gothic-style mountain resort framed by deodar trees and alpine peaks.",
                "image_url": HOTEL_GALLERY[2],
            },
        ]
    elif any(k in dest_lower for k in ("kerala", "munnar", "alleppey", "kochi")):
        raw_hotels = [
            {
                "id": "hotel-budget",
                "name": "Fort Kochi Heritage Homestay",
                "category": "Budget",
                "location": "Fort Kochi / Munnar Town",
                "area": "Walkable Cafe District",
                "rating": 4.5,
                "reviews_count": 560,
                "price_per_night": 1850.0,
                "amenities": ["Homemade Breakfast", "Free Wi-Fi", "AC", "Garden Terrace"],
                "highlights": "Warm local hospitality with authentic Kerala breakfast included.",
                "image_url": HOTEL_GALLERY[0],
            },
            {
                "id": "hotel-recommended",
                "name": "Tea County & Backwater Resort",
                "category": "Recommended",
                "location": "Scenic Hill & Lagoon Belt",
                "area": "Panoramic Plantation Views",
                "rating": 4.6,
                "reviews_count": 910,
                "price_per_night": 3500.0,
                "amenities": ["Breakfast Included", "Ayurvedic Spa", "Pool", "Nature Walks", "Free Wi-Fi"],
                "highlights": "Serene retreat surrounded by misty hills and lush tropical greenery.",
                "image_url": HOTEL_GALLERY[1],
            },
            {
                "id": "hotel-premium",
                "name": "Kumarakom Lake Luxury Resort",
                "category": "Premium",
                "location": "Vembanad Lakefront",
                "area": "Private Backwater Cove",
                "rating": 4.9,
                "reviews_count": 1430,
                "price_per_night": 9200.0,
                "amenities": ["Infinity Pool", "Private Boat", "Ayurveda Center", "Fine Dining", "Lagoon Villas"],
                "highlights": "World-class backwater resort offering sunset cruises and heritage villas.",
                "image_url": HOTEL_GALLERY[2],
            },
        ]
    else:
        city = destination.title()
        target_mid = max(2400.0, min(6500.0, (budget * 0.28) / max(1, nights * rooms)))
        budget_ppn = round(max(1600.0, target_mid * 0.62) / 100) * 100
        rec_ppn = round(target_mid / 100) * 100
        prem_ppn = round(max(5800.0, target_mid * 2.15) / 100) * 100
        raw_hotels = [
            {
                "id": "hotel-budget",
                "name": f"{city} Urban Stay Boutique Inn",
                "category": "Budget",
                "location": f"Central {city}",
                "area": "Close to transit & cafes",
                "rating": 4.3,
                "reviews_count": 640,
                "price_per_night": float(budget_ppn),
                "amenities": ["Free Wi-Fi", "AC", "24h Check-in", "Tour Desk"],
                "highlights": f"Smart, clean, well-connected stay ideal for exploring {city} on a budget.",
                "image_url": HOTEL_GALLERY[0],
            },
            {
                "id": "hotel-recommended",
                "name": f"Grand Meridian {city} Resort",
                "category": "Recommended",
                "location": f"Prime District, {city}",
                "area": "Near top attractions",
                "rating": 4.6,
                "reviews_count": 1120,
                "price_per_night": float(rec_ppn),
                "amenities": ["Breakfast Included", "Swimming Pool", "Free Wi-Fi", "Airport Shuttle", "Restaurant"],
                "highlights": f"Top-rated comfort stay combining ideal location and great reviews in {city}.",
                "image_url": HOTEL_GALLERY[1],
            },
            {
                "id": "hotel-premium",
                "name": f"The Aurelia Signature {city}",
                "category": "Premium",
                "location": f"Waterfront / Heritage Quarter, {city}",
                "area": "Panoramic city skyline views",
                "rating": 4.8,
                "reviews_count": 950,
                "price_per_night": float(prem_ppn),
                "amenities": ["Luxury Spa", "Rooftop Infinity Pool", "Fine Dining", "Concierge", "Suites"],
                "highlights": f"Refined 5-star sanctuary with signature dining and indulgent wellness facilities in {city}.",
                "image_url": HOTEL_GALLERY[2],
            },
        ]

    # Decide which category gets the Recommended badge
    preferred_cat = "Recommended"
    if travel_style == "Budget":
        preferred_cat = "Budget"
    elif travel_style == "Luxury":
        preferred_cat = "Premium"

    hotels: list[dict[str, Any]] = []
    for h in raw_hotels:
        total = float(h["price_per_night"] * nights * rooms)
        entry = {
            **h,
            "total_price": total,
            "recommended": h["category"] == preferred_cat,
            "source": "Demo Data",
        }
        hotels.append(entry)
    return hotels


def _date_str(start_date: str, offset: int) -> str:
    try:
        d = date.fromisoformat(start_date) + timedelta(days=offset)
        return d.isoformat()
    except Exception:
        return start_date


def get_demo_itinerary(
    destination: str,
    start_date: str,
    duration_days: int,
    travelers: int,
    interests: list[str],
    travel_style: str = "Standard",
) -> list[dict[str, Any]]:
    """Build a rich, realistic day-by-day Morning / Afternoon / Evening itinerary."""
    dest_lower = destination.lower()

    if "goa" in dest_lower:
        goa_days = [
            {
                "theme": "Arrival, Calangute Coast & Sunset Vibes",
                "summary": "Land in Goa, pick up your scooter, unwind by the Arabian Sea, and taste classic Goan seafood.",
                "transport_tip": "Take a prepaid GoaMiles taxi from airport (~₹900) then rent a scooter (₹400/day).",
                "activities": [
                    {
                        "time_of_day": "Morning",
                        "time_range": "09:30 AM – 12:30 PM",
                        "title": "Check-in & Fresh Beachside Brunch",
                        "description": "Arrive at your hotel, freshen up, drop bags, and kick off the trip with kokum cooler and Goan breakfast near Calangute.",
                        "location": "Calangute / Baga Belt",
                        "duration": "3 hrs",
                        "estimated_cost": 700,
                        "category": "Relaxation",
                        "weather_backup": "Relax at the hotel poolside lounge or nearby indoor artisan cafe.",
                        "food_recommendation": "Infantaria for Goan sausage poi & fresh pastries.",
                    },
                    {
                        "time_of_day": "Afternoon",
                        "time_range": "02:30 PM – 05:30 PM",
                        "title": "Calangute to Baga Beach Walk & Leisure",
                        "description": "Stroll the golden shoreline, rent beach loungers, enjoy a refreshing swim, and browse breezy resort boutiques.",
                        "location": "Baga Beach",
                        "duration": "3 hrs",
                        "estimated_cost": 500,
                        "category": "Beaches",
                        "weather_backup": "Visit Goa Science Centre or Snow Park in Calangute.",
                        "food_recommendation": "Fresh kingfish rava fry & tender coconut at Britto's Shack.",
                    },
                    {
                        "time_of_day": "Evening",
                        "time_range": "06:30 PM – 09:30 PM",
                        "title": "Sunset View & Coastal Dinner at Tito's Lane",
                        "description": "Watch the crimson sunset from Baga shoreline followed by live acoustic music and authentic coastal dinner.",
                        "location": "Baga & Tito's Lane",
                        "duration": "3 hrs",
                        "estimated_cost": 1100,
                        "category": "Local Food",
                        "weather_backup": "Indoor live-music bistro dining in Assagao or Candolim.",
                        "food_recommendation": "Goan prawn curry, steamed rice & bebinca dessert.",
                    },
                ],
            },
            {
                "theme": "Water Sports, Aguada Fort & Candolim Thrills",
                "summary": "An action-packed coastal day mixing adrenaline water adventures with iconic 17th-century sea forts.",
                "transport_tip": "Use your rented scooter along the scenic Sinquerim–Candolim coastal road.",
                "activities": [
                    {
                        "time_of_day": "Morning",
                        "time_range": "09:00 AM – 12:30 PM",
                        "title": "Grand Water Sports Combo at Candolim",
                        "description": "Experience parasailing, jet skiing, banana boat ride, and bumper ride with certified local operators.",
                        "location": "Candolim / Sinquerim Beach",
                        "duration": "3.5 hrs",
                        "estimated_cost": 2200,
                        "category": "Adventure",
                        "weather_backup": "Swap for indoor bouldering/vr arcade or heritage museum visit if seas are rough.",
                        "food_recommendation": "Light breakfast toast & smoothie bowls at Artjuna or Babka.",
                    },
                    {
                        "time_of_day": "Afternoon",
                        "time_range": "02:30 PM – 05:00 PM",
                        "title": "Fort Aguada Lighthouse & Sinquerim Point",
                        "description": "Explore the historic Portuguese sea fort, take panoramic ocean photographs, and admire the lighthouse cliffs.",
                        "location": "Fort Aguada, Sinquerim",
                        "duration": "2.5 hrs",
                        "estimated_cost": 300,
                        "category": "Sightseeing",
                        "weather_backup": "Tour Reis Magos Fort covered galleries across the river.",
                        "food_recommendation": "Goan fish thali at Fisherman's Cove or Vinayak Family Restaurant.",
                    },
                    {
                        "time_of_day": "Evening",
                        "time_range": "06:00 PM – 09:30 PM",
                        "title": "Mandovi River Sunset Cruise",
                        "description": "Enjoy a breezy river cruise with Goan folk dances (Fugdi & Dekhni), DJ music, and illuminated Panaji views.",
                        "location": "Panaji Jetty, Mandovi River",
                        "duration": "3 hrs",
                        "estimated_cost": 1200,
                        "category": "Adventure",
                        "weather_backup": "Lower covered deck seating on the cruise or Fontainhas indoor cafe hop.",
                        "food_recommendation": "Dinner at Ritz Classic Panaji for legendary fish thali.",
                    },
                ],
            },
            {
                "theme": "North Goa Hidden Beaches, Cliffs & Flea Market",
                "summary": "Ride north past red-laterite cliffs, turquoise coves, bohemian cafes, and golden-hour viewpoints.",
                "transport_tip": "Scenic 25-minute scooter ride from Baga up to Anjuna, Vagator, and Chapora.",
                "activities": [
                    {
                        "time_of_day": "Morning",
                        "time_range": "09:00 AM – 12:00 PM",
                        "title": "Anjuna Beach & Cliffside Walk",
                        "description": "Explore rocky tidal pools, browse vibrant local handicrafts at the flea market lane, and sip specialty coffee.",
                        "location": "Anjuna Beach",
                        "duration": "3 hrs",
                        "estimated_cost": 600,
                        "category": "Beaches",
                        "weather_backup": "Ceramic painting workshop or boutique shopping in Assagao.",
                        "food_recommendation": "Cold brew & avocado sourdough at Eva Cafe overlooking the sea.",
                    },
                    {
                        "time_of_day": "Afternoon",
                        "time_range": "01:30 PM – 04:30 PM",
                        "title": "Vagator Red Cliffs & Ozran Cove",
                        "description": "Unwind at scenic Little Vagator beach, swim in calm coves, and soak in Mediterranean-inspired cliff cafe vibes.",
                        "location": "Vagator Beach",
                        "duration": "3 hrs",
                        "estimated_cost": 500,
                        "category": "Relaxation",
                        "weather_backup": "Extended lunch and board games at a covered Assagao garden cafe.",
                        "food_recommendation": "Wood-fired pizza or Goan cafreal chicken at Thalassa / Antares.",
                    },
                    {
                        "time_of_day": "Evening",
                        "time_range": "05:15 PM – 09:00 PM",
                        "title": "Chapora Fort Sunset & Night Food Trail",
                        "description": "Catch sweeping 360-degree views from the iconic hilltop fort, then explore lively night market stalls for local eats.",
                        "location": "Chapora Fort & Vagator",
                        "duration": "3.5 hrs",
                        "estimated_cost": 900,
                        "category": "Local Food",
                        "weather_backup": "Covered rooftop tapas bar in Vagator with sunset views.",
                        "food_recommendation": "Ros omelette, chorizo pav & local craft drinks.",
                    },
                ],
            },
            {
                "theme": "Heritage Old Goa, Latin Quarter & Spice Farm",
                "summary": "Discover Goa's UNESCO churches, pastel-painted Fontainhas lanes, and fragrant spice plantations.",
                "transport_tip": "Hire a private half-day cab (~₹1,500 split between travellers) for a comfortable cultural circuit.",
                "activities": [
                    {
                        "time_of_day": "Morning",
                        "time_range": "09:00 AM – 12:00 PM",
                        "title": "Old Goa UNESCO Heritage Trail",
                        "description": "Visit Basilica of Bom Jesus, Se Cathedral, and St. Augustine Tower ruins steeped in centuries-old Indo-Portuguese history.",
                        "location": "Old Goa",
                        "duration": "3 hrs",
                        "estimated_cost": 250,
                        "category": "Culture",
                        "weather_backup": "Mostly indoor churches and the Museum of Christian Art.",
                        "food_recommendation": "Traditional Goan pao & chai at a local bakery near Old Goa.",
                    },
                    {
                        "time_of_day": "Afternoon",
                        "time_range": "01:00 PM – 04:30 PM",
                        "title": "Tropical Spice Plantation & Buffet Lunch",
                        "description": "Guided aromatic walk past cardamom, vanilla, cinnamon, and cashew trees, ending with a leaf-served Goan buffet.",
                        "location": "Ponda (Sahakari Spice Farm)",
                        "duration": "3.5 hrs",
                        "estimated_cost": 1200,
                        "category": "Local Food",
                        "weather_backup": "Covered dining pavilion and spice distillation demo.",
                        "food_recommendation": "Authentic Saraswat vegetarian & fish curry buffet served on banana leaf.",
                    },
                    {
                        "time_of_day": "Evening",
                        "time_range": "05:30 PM – 08:30 PM",
                        "title": "Fontainhas Latin Quarter Walk & Bakery Stop",
                        "description": "Wander photogenic cobalt, yellow, and terracotta Portuguese streets with art galleries and heritage bakeries.",
                        "location": "Fontainhas, Panaji",
                        "duration": "3 hrs",
                        "estimated_cost": 650,
                        "category": "Culture",
                        "weather_backup": "Visit Gitanjali Gallery and cozy vintage cafes inside Fontainhas.",
                        "food_recommendation": "Warm beef/veg croquettes & serradura at Confeitaria 31 de Janeiro.",
                    },
                ],
            },
            {
                "theme": "Quiet Morning Cove, Souvenirs & Departure",
                "summary": "Soak in one final peaceful beach morning, pick up Goan cashews and spices, and head home refreshed.",
                "transport_tip": "Leave for airport 2.5 hours prior to flight to comfortably return your rental vehicle.",
                "activities": [
                    {
                        "time_of_day": "Morning",
                        "time_range": "08:00 AM – 11:00 AM",
                        "title": "Sunrise Kayak or Quiet Beach Dip",
                        "description": "Enjoy a calm morning paddle or quiet final walk along the sand before checking out from your resort.",
                        "location": "Baga / Candolim Backwaters",
                        "duration": "3 hrs",
                        "estimated_cost": 700,
                        "category": "Adventure",
                        "weather_backup": "Relaxing Ayurvedic spa session or leisurely resort breakfast.",
                        "food_recommendation": "Fresh tropical fruit platter & masala chai overlooking the sea.",
                    },
                    {
                        "time_of_day": "Afternoon",
                        "time_range": "12:00 PM – 02:30 PM",
                        "title": "Mapusa Market Souvenir & Cashew Shopping",
                        "description": "Pick up roasted salted Goan cashews, bebinca boxes, Kokum syrup, and handmade pottery to bring home.",
                        "location": "Mapusa Market / Panaji",
                        "duration": "2.5 hrs",
                        "estimated_cost": 800,
                        "category": "Shopping",
                        "weather_backup": "Shop at air-conditioned Velha Goa Galeria or Mall de Goa.",
                        "food_recommendation": "Quick Goan cutlet pav & fresh lime soda before airport transfer.",
                    },
                    {
                        "time_of_day": "Evening",
                        "time_range": "03:30 PM – 06:30 PM",
                        "title": "Airport Transfer & Flight Home",
                        "description": "Head smoothly to Goa Airport for check-in, carrying unforgettable beach memories and coastal flavors.",
                        "location": "Goa International Airport (GOI/GOX)",
                        "duration": "3 hrs",
                        "estimated_cost": 0,
                        "category": "Travel",
                        "weather_backup": "Airport lounge coffee and relaxed browsing of local Goa duty-free.",
                        "food_recommendation": "Grab a light snack at the airport terminal cafe.",
                    },
                ],
            },
        ]

        itinerary = []
        for idx in range(duration_days):
            template = goa_days[idx] if idx < len(goa_days) else {
                "theme": f"South Goa Exploration Day {idx + 1}",
                "summary": "Discover serene turquoise bays like Palolem, Colva, and hidden forest waterfalls.",
                "transport_tip": "Rent a scooter or private day cab to hop comfortably between South Goa beaches.",
                "activities": [
                    {
                        "time_of_day": "Morning",
                        "time_range": "08:30 AM – 11:30 AM",
                        "title": "Palolem Beach Kayaking & Dolphin Spotting",
                        "description": "Glide through calm crescent waters past Butterfly Island and spot playful morning dolphins.",
                        "location": "Palolem Beach, South Goa",
                        "duration": "3 hrs",
                        "estimated_cost": 1000,
                        "category": "Adventure",
                        "weather_backup": "Explore Cabo de Rama viewpoints and indoor sea-facing cafes.",
                        "food_recommendation": "Fresh banana pancakes & filter coffee by the bay.",
                    },
                    {
                        "time_of_day": "Afternoon",
                        "time_range": "01:30 PM – 04:30 PM",
                        "title": "Cabo de Rama Fort & Cola Lagoon",
                        "description": "Admire dramatic cliffside vistas and relax where a freshwater lagoon meets the ocean.",
                        "location": "Cola Beach",
                        "duration": "3 hrs",
                        "estimated_cost": 600,
                        "category": "Beaches",
                        "weather_backup": "Lunch & relaxation at a beachfront shack in Agonda.",
                        "food_recommendation": "Grilled seafood platter at Fisherman's Wharf South Goa.",
                    },
                    {
                        "time_of_day": "Evening",
                        "time_range": "06:00 PM – 09:00 PM",
                        "title": "Agonda Silent Sunset & Candlelit Dinner",
                        "description": "Unwind under swaying palms with live soft guitar music and fresh coastal delicacies.",
                        "location": "Agonda Beach",
                        "duration": "3 hrs",
                        "estimated_cost": 900,
                        "category": "Local Food",
                        "weather_backup": "Indoor veranda dining overlooking the ocean rain.",
                        "food_recommendation": "Lobster butter garlic or vegetarian xacuti with sannas.",
                    },
                ],
            }
            daily_cost = sum(a["estimated_cost"] for a in template["activities"])
            itinerary.append(
                {
                    "day_number": idx + 1,
                    "date": _date_str(start_date, idx),
                    "theme": template["theme"],
                    "summary": template["summary"],
                    "activities": template["activities"],
                    "daily_estimated_cost": float(daily_cost),
                    "transport_tip": template["transport_tip"],
                }
            )
        return itinerary

    # Generic smart itinerary builder for any destination worldwide
    city = destination.title()
    primary_interests = interests or ["Sightseeing", "Local Food", "Culture"]
    themes = [
        f"Arrival & First Taste of {city}",
        f"Iconic Landmarks & Heritage of {city}",
        f"{primary_interests[0].title()} & Hidden Gems",
        f"Nature, Adventure & Local Flavours",
        f"Markets, Relaxation & Departure",
        f"Day Excursion Around {city}",
    ]
    itinerary = []
    for idx in range(duration_days):
        theme = themes[idx] if idx < len(themes) else f"Curated {city} Discovery Day {idx + 1}"
        is_first = idx == 0
        is_last = idx == duration_days - 1
        interest_tag = primary_interests[idx % len(primary_interests)]

        activities = [
            {
                "time_of_day": "Morning",
                "time_range": "09:00 AM – 12:00 PM",
                "title": f"Hotel Check-in & Orientation Stroll" if is_first else (
                    f"Morning Leisure & Local Cafe Walk" if is_last else f"Top {city} {interest_tag.title()} Experience"
                ),
                "description": (
                    f"Settle into your hotel in {city}, grab a welcome coffee, and take a relaxed walk through the surrounding neighbourhood."
                    if is_first
                    else (
                        f"Enjoy a slow final morning soaking up {city}'s atmosphere, picking up postcards and artisanal treats."
                        if is_last
                        else f"Start early to beat crowds and explore one of {city}'s signature {interest_tag.lower()} highlights."
                    )
                ),
                "location": f"Central {city}",
                "duration": "3 hrs",
                "estimated_cost": 600 if not is_last else 400,
                "category": interest_tag,
                "weather_backup": f"Explore a popular indoor museum, gallery, or heritage cafe in {city}.",
                "food_recommendation": f"Signature local breakfast platter at a well-rated {city} cafe.",
            },
            {
                "time_of_day": "Afternoon",
                "time_range": "01:30 PM – 05:00 PM",
                "title": f"Souvenir Shopping & Final Lunch" if is_last else f"Guided {city} Sightseeing & Culture Circuit",
                "description": (
                    f"Visit local markets for authentic handicrafts and regional specialties before packing for your return journey."
                    if is_last
                    else f"Discover architectural landmarks, scenic viewpoints, and authentic neighbourhoods aligned with your {travel_style.lower()} style."
                ),
                "location": f"Historic Quarter, {city}",
                "duration": "3.5 hrs",
                "estimated_cost": 900 if not is_last else 700,
                "category": "Sightseeing" if not is_last else "Shopping",
                "weather_backup": f"Guided indoor palace, cultural centre, or artisan market tour.",
                "food_recommendation": f"Traditional regional lunch thali or street-food tasting flight.",
            },
            {
                "time_of_day": "Evening",
                "time_range": "06:00 PM – 09:00 PM",
                "title": f"Airport Transfer & Departure" if is_last else f"Sunset Point & {city} Culinary Trail",
                "description": (
                    f"Head smoothly to the airport with plenty of buffer time for check-in after your memorable {city} escape."
                    if is_last
                    else f"Catch golden hour at {city}'s favourite lookout, then enjoy dinner featuring authentic local cuisine and desserts."
                ),
                "location": f"{city} Airport" if is_last else f"Promenade & Old Bazaar, {city}",
                "duration": "3 hrs",
                "estimated_cost": 0 if is_last else 1000,
                "category": "Travel" if is_last else "Local Food",
                "weather_backup": f"Cozy indoor restaurant dinner with live regional music.",
                "food_recommendation": f"Chef's tasting menu of {city} specialties and local dessert.",
            },
        ]
        daily_cost = sum(a["estimated_cost"] for a in activities)
        itinerary.append(
            {
                "day_number": idx + 1,
                "date": _date_str(start_date, idx),
                "theme": theme,
                "summary": f"A balanced {travel_style.lower()}-paced day experiencing the best of {city}.",
                "activities": activities,
                "daily_estimated_cost": float(daily_cost),
                "transport_tip": f"Use app cabs or local rentals for short hops within {city}; keep 20 min buffer during evening peak hours.",
            }
        )
    return itinerary


def get_demo_travel_tips(destination: str) -> dict[str, Any]:
    dest_lower = destination.lower()
    if "goa" in dest_lower:
        return {
            "best_time_to_visit": "November to February offers pleasant sunny days (21°C–32°C), calm seas for water sports, and vibrant evening vibes. March–May is warmer with fewer crowds and lower hotel rates.",
            "local_transportation": [
                "Rent a scooter (₹350–₹450/day) for effortless beach hopping — carry a valid driver's license.",
                "Use GoaMiles app for transparent, fixed-rate airport and long-distance taxis.",
                "Book a half-day private cab (~₹1,500) when visiting Old Goa and Ponda spice plantations.",
            ],
            "packing_suggestions": [
                "Light cotton/linen clothes, swimwear, and a quick-dry towel.",
                "SPF 50+ reef-safe sunscreen, polarized sunglasses, and wide-brim hat.",
                "Waterproof phone pouch for kayaking and water sports.",
                "Comfortable sandals for beaches plus modest attire for churches.",
            ],
            "safety_tips": [
                "Always wear a helmet on scooters and avoid night rides on unlit coastal lanes.",
                "Swim only in designated lifeguard zones; watch beach warning flags.",
                "Keep small cash handy for local shacks, parking, and market stalls.",
                "Verify certified life-jacket gear before booking water sports combos.",
            ],
            "local_food_recommendations": [
                "Goan Fish Curry & Rice with kingfish or pomfret at Ritz Classic or Vinayak.",
                "Chorizo Poi & Ros Omelette from authentic roadside evening carts.",
                "Chicken Cafreal, Pork Vindaloo, or Mushroom Xacuti with fluffy sannas.",
                "Bebinca & Serradura desserts paired with refreshing kokum soda.",
            ],
        }

    city = destination.title()
    return {
        "best_time_to_visit": f"Check seasonal peaks for {city}; shoulder months typically deliver the best blend of pleasant weather, lighter crowds, and better hotel pricing.",
        "local_transportation": [
            f"Use official airport taxis or trusted ride-hailing apps when arriving in {city}.",
            "Cluster nearby attractions on the same day to save time and cab fares.",
            "Confirm day-tour cab rates upfront before setting out on full-day circuits.",
        ],
        "packing_suggestions": [
            "Layered breathable clothing suited to morning and evening temperature shifts.",
            "Comfortable walking shoes for sightseeing trails and markets.",
            "Power bank, universal adapter, reusable water bottle, and basic first-aid kit.",
            "Daypack plus digital & printed copies of hotel and flight confirmations.",
        ],
        "safety_tips": [
            "Keep valuables secure in crowded bazaars and public transit stations.",
            "Save offline maps and local emergency numbers before heading out.",
            "Drink sealed bottled or filtered water and eat at busy, high-turnover eateries.",
            "Share your live itinerary details with a trusted friend or family member.",
        ],
        "local_food_recommendations": [
            f"Start your trip with a traditional regional breakfast thali in {city}.",
            "Explore busy family-run eateries recommended by locals near heritage districts.",
            "Sample at least two iconic street snacks during an evening market walk.",
            f"Try {city}'s signature regional sweet or craft beverage before departing.",
        ],
    }
