import math
from datetime import datetime, timedelta
from sqlalchemy import delete
from sqlalchemy.future import select
from models import Event
from db import async_session


def distance_km(lat1, lng1, lat2, lng2):
    R = 6371
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng/2)**2
    c = 2 * math.asin(math.sqrt(a))
    return R * c


def get_bounding_box(lat, lng, radius_km):
    delta_lat = radius_km / 111.32
    delta_lng = radius_km / (111.32 * math.cos(math.radians(lat)))
    return lat - delta_lat, lat + delta_lat, lng - delta_lng, lng + delta_lng


async def get_events_near(lat, lng, radius_km=2, limit=10, offset=0):
    search_radius = min(radius_km, 5)
    min_lat, max_lat, min_lng, max_lng = get_bounding_box(lat, lng, search_radius)
    
    async with async_session() as session:
        query = await session.execute(
            select(Event)
            .where(Event.lat.between(min_lat, max_lat))
            .where(Event.lng.between(min_lng, max_lng))
            .limit(limit + 1)
            .offset(offset)
        )
        events = query.scalars().all()
        
    has_more = len(events) > limit

    return events[:limit], has_more


async def create_event(event: Event):
    async with async_session() as session:
        session.add(event)
        await session.commit()
        await session.refresh(event)
    return event


async def delete_old_events(days=2):
    cutoff = datetime.now() - timedelta(days=days)
    async with async_session() as session:
        await session.execute(
            delete(Event).where(Event.event_time < cutoff)
        )
        await session.commit()