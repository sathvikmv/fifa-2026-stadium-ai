"""
StadiumIQ — IoT Sensor Simulator
Generates realistic sensor data for development and demo purposes.
In production this is replaced by actual IoT sensor MQTT streams.

Run standalone:
  python -m app.realtime.iot_simulator --venue demo_stadium --speed 1.0
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import random
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from app.config import get_settings
from app.services.firestore_service import FirestoreService
from app.services.pubsub_service import PubSubService

log = logging.getLogger(__name__)
settings = get_settings()

# ── Sensor data models ────────────────────────────────────────────────────────

@dataclass
class CrowdSensorReading:
    sensor_id: str
    venue_id: str
    zone_id: str
    sensor_type: str
    timestamp: str
    count_in_last_30s: int
    cumulative_in: int
    cumulative_out: int
    net_occupancy: int
    density_per_sqm: float
    fruin_level: str
    signal_quality: float
    battery_pct: int


@dataclass
class TicketScanEvent:
    event_type: str
    gate_id: str
    venue_id: str
    timestamp: str
    ticket_id: str
    fan_tier: str
    scan_result: str
    cumulative_scans_this_gate: int
    queue_length_estimate: int
    scans_per_minute: float
    minutes_to_kickoff: int


@dataclass
class ParkingSensorReading:
    lot_id: str
    venue_id: str
    timestamp: str
    total_spaces: int
    occupied_spaces: int
    available_spaces: int
    occupancy_pct: float
    accessible_spaces_available: int
    ev_chargers_available: int
    current_entry_rate: int
    walking_minutes_to_gate: float


# ── Zone configuration ────────────────────────────────────────────────────────

DEMO_ZONES = {
    "ZONE_01": {"capacity": 500,  "base_density": 0.15, "lat": 32.7473, "lng": -97.0945},
    "ZONE_02": {"capacity": 800,  "base_density": 0.25, "lat": 32.7474, "lng": -97.0944},
    "ZONE_03": {"capacity": 600,  "base_density": 0.45, "lat": 32.7475, "lng": -97.0943},
    "ZONE_04": {"capacity": 700,  "base_density": 0.65, "lat": 32.7473, "lng": -97.0942},
    "ZONE_05": {"capacity": 900,  "base_density": 0.85, "lat": 32.7472, "lng": -97.0941},
    "ZONE_06": {"capacity": 400,  "base_density": 1.0,  "lat": 32.7471, "lng": -97.0945},
    "ZONE_07": {"capacity": 500,  "base_density": 1.15, "lat": 32.7470, "lng": -97.0944},
    "ZONE_08": {"capacity": 300,  "base_density": 0.5,  "lat": 32.7469, "lng": -97.0943},
    "ZONE_09": {"capacity": 600,  "base_density": 0.3,  "lat": 32.7468, "lng": -97.0942},
    "ZONE_10": {"capacity": 450,  "base_density": 0.2,  "lat": 32.7467, "lng": -97.0941},
}

DEMO_GATES = {
    "GATE_A": {"total_scans": 0, "scans_per_min": 18.0},
    "GATE_B": {"total_scans": 0, "scans_per_min": 12.0},
    "GATE_C": {"total_scans": 0, "scans_per_min": 22.0},
    "GATE_D": {"total_scans": 0, "scans_per_min": 8.0},
}

DEMO_LOTS = {
    "LOT_A": {"total": 800,  "occupied": 712, "accessible": 6,  "ev": 12, "walk_min": 5.0},
    "LOT_B": {"total": 1200, "occupied": 684, "accessible": 14, "ev": 8,  "walk_min": 9.0},
    "LOT_C": {"total": 2000, "occupied": 890, "accessible": 20, "ev": 4,  "walk_min": 14.0},
    "LOT_D": {"total": 120,  "occupied": 48,  "accessible": 72, "ev": 6,  "walk_min": 3.0},
}


def _fruin_level(density: float) -> str:
    if density < 0.3: return "A"
    if density < 0.7: return "B"
    if density < 1.1: return "C"
    if density < 1.4: return "D"
    if density < 2.0: return "E"
    return "F"


class IoTSimulator:
    """Simulates realistic IoT sensor data streams."""

    def __init__(self, venue_id: str, speed: float = 1.0):
        self.venue_id = venue_id
        self.speed = speed
        self._ps = PubSubService()
        self._db = FirestoreService()
        self._tick = 0
        self._zone_state = {
            zid: {"density": cfg["base_density"], "cumulative": 0}
            for zid, cfg in DEMO_ZONES.items()
        }

    def _simulate_density(self, zone_id: str, base_density: float) -> float:
        """Simulate realistic density variation with sinusoidal crowd flow patterns."""
        t = self._tick
        # Pre-match surge (ticks 0-60), halftime surge (ticks 90-120), post-match drain
        match_phase = (t % 180) / 180  # 0.0 → 1.0 over a simulated match period
        surge = 0.3 * math.sin(math.pi * match_phase)
        noise = random.gauss(0, 0.04)
        density = max(0.0, min(3.0, base_density + surge + noise))

        # Zone 7 artificially elevated for demo alert purposes
        if zone_id == "ZONE_07":
            density = max(density, 1.1 + random.uniform(0, 0.3))

        return round(density, 3)

    def generate_crowd_events(self) -> list[dict]:
        """Generate one batch of crowd sensor readings (all zones)."""
        events = []
        now = datetime.now(timezone.utc).isoformat()

        for zone_id, config in DEMO_ZONES.items():
            density = self._simulate_density(zone_id, config["base_density"])
            self._zone_state[zone_id]["density"] = density

            cap = config["capacity"]
            occupancy = int(density * cap * 0.6)
            count_30s = int(occupancy * 0.02 * (1 + random.uniform(-0.2, 0.2)))

            event = asdict(CrowdSensorReading(
                sensor_id=f"{self.venue_id}_{zone_id}_COUNTER_001",
                venue_id=self.venue_id,
                zone_id=zone_id,
                sensor_type="infrared_counter",
                timestamp=now,
                count_in_last_30s=max(0, count_30s),
                cumulative_in=self._zone_state[zone_id]["cumulative"] + count_30s,
                cumulative_out=int(self._zone_state[zone_id]["cumulative"] * 0.3),
                net_occupancy=occupancy,
                density_per_sqm=density,
                fruin_level=_fruin_level(density),
                signal_quality=round(random.uniform(0.90, 0.99), 2),
                battery_pct=random.randint(70, 100),
            ))
            self._zone_state[zone_id]["cumulative"] += max(0, count_30s)
            events.append(event)

        return events

    def generate_ticket_scan(self) -> dict:
        """Generate a single ticket scan event."""
        gate_id = random.choice(list(DEMO_GATES.keys()))
        gate = DEMO_GATES[gate_id]
        gate["total_scans"] += 1

        return asdict(TicketScanEvent(
            event_type="ticket_scan",
            gate_id=gate_id,
            venue_id=self.venue_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            ticket_id=f"TKT_2026_{random.randint(10000, 99999):05d}",
            fan_tier=random.choice(["Category1", "Category2", "Category3", "Accessible"]),
            scan_result="VALID",
            cumulative_scans_this_gate=gate["total_scans"],
            queue_length_estimate=random.randint(5, 150),
            scans_per_minute=gate["scans_per_min"] + random.uniform(-2, 2),
            minutes_to_kickoff=max(0, 90 - self._tick),
        ))

    def generate_parking_events(self) -> list[dict]:
        """Generate parking sensor readings for all lots."""
        events = []
        now = datetime.now(timezone.utc).isoformat()

        for lot_id, config in DEMO_LOTS.items():
            # Gradually fill lots over time
            fill_rate = min(config["total"], config["occupied"] + random.randint(0, 3))
            available = config["total"] - fill_rate
            occupancy = round(fill_rate / config["total"] * 100, 1)

            event = asdict(ParkingSensorReading(
                lot_id=lot_id,
                venue_id=self.venue_id,
                timestamp=now,
                total_spaces=config["total"],
                occupied_spaces=fill_rate,
                available_spaces=max(0, available),
                occupancy_pct=occupancy,
                accessible_spaces_available=config["accessible"],
                ev_chargers_available=config["ev"],
                current_entry_rate=random.randint(1, 15),
                walking_minutes_to_gate=config["walk_min"],
            ))
            DEMO_LOTS[lot_id]["occupied"] = fill_rate  # update state
            events.append(event)

        return events

    async def run(self, interval_seconds: float = 30.0) -> None:
        """Main simulation loop. Publishes to Pub/Sub and updates Firestore."""
        actual_interval = interval_seconds / self.speed
        log.info(
            "IoT Simulator started: venue=%s  interval=%.1fs  speed=%.1fx",
            self.venue_id, actual_interval, self.speed,
        )

        while True:
            try:
                await self._tick_cycle()
                self._tick += 1
                await asyncio.sleep(actual_interval)
            except asyncio.CancelledError:
                log.info("IoT Simulator stopped.")
                break
            except Exception as exc:
                log.error("Simulator tick error: %s", exc)
                await asyncio.sleep(5)

    async def _tick_cycle(self) -> None:
        """Execute one simulation tick."""
        # Crowd events → Pub/Sub + Firestore
        crowd_events = self.generate_crowd_events()
        try:
            self._ps.publish_crowd_event(crowd_events)
        except Exception as exc:
            log.debug("Pub/Sub publish failed (expected in dev): %s", exc)

        # Update Firestore zone densities directly (real-time frontend)
        for event in crowd_events:
            try:
                await self._db.update_zone_density(
                    venue_id=self.venue_id,
                    zone_id=event["zone_id"],
                    data={
                        "zone_id": event["zone_id"],
                        "zone_name": f"Zone {event['zone_id'].split('_')[1]}",
                        "density_per_sqm": event["density_per_sqm"],
                        "fruin_level": event["fruin_level"],
                        "people_count": event["net_occupancy"],
                        "capacity": DEMO_ZONES[event["zone_id"]]["capacity"],
                        "trend": "stable",
                        "lat": DEMO_ZONES[event["zone_id"]]["lat"],
                        "lng": DEMO_ZONES[event["zone_id"]]["lng"],
                        "width_m": 50.0,
                        "height_m": 50.0,
                        "updated_at": datetime.utcnow(),
                    }
                )
            except Exception as exc:
                log.debug("Firestore zone update failed: %s", exc)

        # Ticket scan events (every tick, 1 scan)
        if self._tick % 3 == 0:
            scan = self.generate_ticket_scan()
            try:
                self._ps.publish_ticket_scan(scan)
            except Exception:
                pass

        # Parking events (every 2 ticks)
        if self._tick % 2 == 0:
            parking_events = self.generate_parking_events()
            for lot in parking_events:
                try:
                    await self._db.update_parking_lot(
                        venue_id=self.venue_id,
                        lot_id=lot["lot_id"],
                        data={
                            **lot,
                            "lot_name": f"Lot {lot['lot_id'].split('_')[1]}",
                        }
                    )
                except Exception as exc:
                    log.debug("Firestore parking update failed: %s", exc)

        log.debug("Simulation tick %d complete", self._tick)


# ── CLI runner ─────────────────────────────────────────────────────────────────

async def main():
    parser = argparse.ArgumentParser(description="StadiumIQ IoT Simulator")
    parser.add_argument("--venue", default="demo_stadium")
    parser.add_argument("--speed", type=float, default=1.0,
                        help="Simulation speed multiplier (2.0 = 2× faster)")
    parser.add_argument("--interval", type=float, default=30.0,
                        help="Real-world interval between ticks in seconds")
    args = parser.parse_args()

    simulator = IoTSimulator(venue_id=args.venue, speed=args.speed)
    await simulator.run(interval_seconds=args.interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
