# import aiohttp

# api_key = ""

# session = aiohttp.clientsession()


# async def geocode_address(address: str):
#     try:
#         url = "https://maps.googleapis.com/maps/api/geocode/json"
#         params = {"address": address, "key": api_key}
#         async with session.get(url, params=params) as resp:
#             res = await resp.json()
#         if res["status"] != "ok":
#             return none
#         result = res["results"][0]
#         return {
#             "lat": result["geometry"]["location"]["lat"],
#             "lng": result["geometry"]["location"]["lng"],
#             "address": result["formatted_address"]
#         }
#     except exception:
#         return none


# async def reverse_geocode(lat: float, lng: float):
#     try:
#         url = "https://maps.googleapis.com/maps/api/geocode/json"
#         params = {"latlng": f"{lat},{lng}", "key": api_key}
#         async with session.get(url, params=params) as resp:
#             res = await resp.json()
#         if res["status"] != "ok":
#             return none
#         return res["results"][0]["formatted_address"]
#     except exception:
#         return none

import aiohttp
import os
from dotenv import load_dotenv

load_dotenv()

HEADERS = {
    "User-Agent": f"{os.getenv('NOMINATIM_USER_AGENT', 'MyTelegramWeatherBot/1.0')}"
}

async def geocode_address(address: str):

    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": address,
        "format": "json",
        "limit": 1
    }
    
    try:
        async with aiohttp.ClientSession(headers=HEADERS) as session:
            async with session.get(url, params=params) as resp:
                if resp.status != 200:
                    return None
                res = await resp.json()
                
                if not res:
                    return None
                
                result = res[0]
                return {
                    "lat": float(result["lat"]),
                    "lng": float(result["lon"]),
                    "address": result["display_name"]
                }
    except Exception:
        return None

async def reverse_geocode(lat: float, lng: float):

    url = "https://nominatim.openstreetmap.org/reverse"
    params = {
        "lat": lat,
        "lon": lng,
        "format": "json"
    }
    
    try:
        async with aiohttp.ClientSession(headers=HEADERS) as session:
            async with session.get(url, params=params) as resp:
                if resp.status != 200:
                    return None
                res = await resp.json()
                
                if "display_name" in res:
                    return res["display_name"]
                return None
    except Exception:
        return None