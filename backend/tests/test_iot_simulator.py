"""
Unit tests for the IoT simulator — validates data shapes and physics constraints.
"""
import pytest
from app.realtime.iot_simulator import IoTSimulator, _fruin_level


class TestFruinLevelHelper:
    def test_low_density(self):
        assert _fruin_level(0.0) == "A"
        assert _fruin_level(0.29) == "A"

    def test_boundaries(self):
        assert _fruin_level(0.3) == "B"
        assert _fruin_level(0.7) == "C"
        assert _fruin_level(1.1) == "D"
        assert _fruin_level(1.4) == "E"
        assert _fruin_level(2.0) == "F"

    def test_extreme_density(self):
        assert _fruin_level(5.0) == "F"


@pytest.fixture
def simulator(mock_pubsub):
    sim = IoTSimulator(venue_id="demo_stadium", speed=1.0)
    # Disable Firestore writes in unit tests
    from unittest.mock import AsyncMock
    sim._db = AsyncMock()
    return sim


class TestCrowdEventGeneration:
    def test_generates_events_for_all_zones(self, simulator):
        events = simulator.generate_crowd_events()
        assert len(events) == 10   # DEMO_ZONES has 10 zones

    def test_event_has_required_fields(self, simulator):
        events = simulator.generate_crowd_events()
        required = {
            "sensor_id", "venue_id", "zone_id", "timestamp",
            "density_per_sqm", "fruin_level", "net_occupancy",
        }
        for evt in events:
            assert required.issubset(evt.keys())

    def test_density_is_non_negative(self, simulator):
        for _ in range(5):   # Multiple ticks for statistical coverage
            events = simulator.generate_crowd_events()
            for evt in events:
                assert evt["density_per_sqm"] >= 0.0

    def test_density_bounded_at_3(self, simulator):
        for _ in range(20):
            events = simulator.generate_crowd_events()
            for evt in events:
                assert evt["density_per_sqm"] <= 3.0

    def test_fruin_level_consistent_with_density(self, simulator):
        events = simulator.generate_crowd_events()
        for evt in events:
            expected = _fruin_level(evt["density_per_sqm"])
            assert evt["fruin_level"] == expected

    def test_venue_id_correct(self, simulator):
        events = simulator.generate_crowd_events()
        for evt in events:
            assert evt["venue_id"] == "demo_stadium"


class TestTicketScanGeneration:
    def test_scan_has_required_fields(self, simulator):
        scan = simulator.generate_ticket_scan()
        required = {
            "event_type", "gate_id", "venue_id", "timestamp",
            "ticket_id", "scan_result", "queue_length_estimate", "scans_per_minute",
        }
        assert required.issubset(scan.keys())

    def test_scan_result_valid(self, simulator):
        scan = simulator.generate_ticket_scan()
        assert scan["scan_result"] == "VALID"

    def test_queue_length_non_negative(self, simulator):
        for _ in range(10):
            scan = simulator.generate_ticket_scan()
            assert scan["queue_length_estimate"] >= 0

    def test_gate_id_from_known_set(self, simulator):
        from app.realtime.iot_simulator import DEMO_GATES
        for _ in range(20):
            scan = simulator.generate_ticket_scan()
            assert scan["gate_id"] in DEMO_GATES


class TestParkingEventGeneration:
    def test_generates_all_lots(self, simulator):
        events = simulator.generate_parking_events()
        from app.realtime.iot_simulator import DEMO_LOTS
        assert len(events) == len(DEMO_LOTS)

    def test_occupancy_consistent(self, simulator):
        events = simulator.generate_parking_events()
        for evt in events:
            assert evt["occupied_spaces"] + evt["available_spaces"] == evt["total_spaces"]
            assert 0.0 <= evt["occupancy_pct"] <= 100.0
