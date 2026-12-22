import csv
import json
import os
import re
import doctest
from functools import reduce

DATA_DIR = "routeready_data"


def parse_time_mins(time_str):
    """
    Converts a 24-hour HH:MM string into total minutes from midnight.

   cuz python cant subtract time to find trip duration. so we're converting into mathematical form
    """
    parts = time_str.strip().split(":")
    return int(parts[0]) * 60 + int(parts[1])


def safe_input_int(prompt, min_val=None):
    while True:
        try:
            val = int(input(prompt).strip())
            if min_val is not None and val < min_val:
                print(f"Error: Value must be >= {min_val}.")
                continue
            return val
        except ValueError:
            print("Error: Please enter a valid integer.")


def safe_input_float(prompt, min_val=None):
    while True:
        try:
            val = float(input(prompt).strip())
            if min_val is not None and val < min_val:
                print(f"Error: Value must be >= {min_val}.")
                continue
            return val
        except ValueError:
            print("Error: Please enter a valid number.")


def safe_input_pattern(prompt, pattern, error_msg, allow_empty=False):
    while True:
        val = input(prompt).strip()
        if allow_empty and val == "":
            return ""
        if re.match(pattern, val):
            return val
        print(f"Error: {error_msg}")


# ==================== DATA MODELS (OOP) ====================

class Bus:
    def __init__(self, bus_id, reg_no, bus_type, capacity, status="Active", assigned_route_id=""):
        self.bus_id = bus_id.strip()
        self.reg_no = reg_no.strip()
        self.bus_type = bus_type.strip()
        self.capacity = int(capacity)
        self.status = status.strip()  # Active / Maintenance / Inactive
        self.assigned_route_id = assigned_route_id.strip()

    def to_dict(self):
        return self.__dict__


class Driver:
    def __init__(self, driver_id, name, licence_no, contact, availability="Available", assigned_route_id=""):
        self.driver_id = driver_id.strip()
        self.name = name.strip()
        self.licence_no = licence_no.strip()
        self.contact = contact.strip()
        self.availability = availability.strip()  # Available / Assigned / On Leave
        self.assigned_route_id = assigned_route_id.strip()

    def to_dict(self):
        return self.__dict__


class Route:
    def __init__(self, route_id, route_name, start_point, destination, total_distance):
        self.route_id = route_id.strip()
        self.route_name = route_name.strip()
        self.start_point = start_point.strip()
        self.destination = destination.strip()
        self.total_distance = float(total_distance)

    def to_dict(self):
        return self.__dict__


class Stop:
    def __init__(self, stop_id, route_id, stop_name, sequence_no, scheduled_time):
        self.stop_id = stop_id.strip()
        self.route_id = route_id.strip()
        self.stop_name = stop_name.strip()
        self.sequence_no = int(sequence_no)
        self.scheduled_time = scheduled_time.strip()  # HH:MM

    def to_dict(self):
        return self.__dict__


class Passenger:
    def __init__(self, passenger_id, name, department, contact, pickup_stop, route_id):
        self.passenger_id = passenger_id.strip()
        self.name = name.strip()
        self.department = department.strip()
        self.contact = contact.strip()
        self.pickup_stop = pickup_stop.strip()
        self.route_id = route_id.strip()

    def to_dict(self):
        return self.__dict__


class Fee:
    def __init__(self, fee_id, passenger_id, academic_period, amount, payment_date, status="Paid"):
        self.fee_id = fee_id.strip()
        self.passenger_id = passenger_id.strip()
        self.academic_period = academic_period.strip()
        self.amount = float(amount)
        self.payment_date = payment_date.strip()  # YYYY-MM-DD
        self.status = status.strip()  # Paid / Pending

    def to_dict(self):
        return self.__dict__


class Trip:
    def __init__(self, trip_id, route_id, bus_id, driver_id, trip_date,
                 scheduled_departure, scheduled_arrival="", actual_departure="",
                 actual_arrival="", status="Scheduled"):
        self.trip_id = trip_id.strip()
        self.route_id = route_id.strip()
        self.bus_id = bus_id.strip()
        self.driver_id = driver_id.strip()
        self.trip_date = trip_date.strip()  # YYYY-MM-DD
        self.scheduled_departure = scheduled_departure.strip()
        self.scheduled_arrival = scheduled_arrival.strip()
        self.actual_departure = actual_departure.strip()
        self.actual_arrival = actual_arrival.strip()
        self.status = status.strip()  # Scheduled / In Progress / Completed / Cancelled

    def to_dict(self):
        return self.__dict__


class Boarding:
    def __init__(self, trip_id, passenger_id, boarding_stop, attendance_status="Present"):
        self.trip_id = trip_id.strip()
        self.passenger_id = passenger_id.strip()
        self.boarding_stop = boarding_stop.strip()
        self.attendance_status = attendance_status.strip()  # Present / Absent

    def to_dict(self):
        return self.__dict__


# ==================== MAIN SYSTEM CONTROLLER ====================

class RouteReadySystem:
    def __init__(self, data_dir=DATA_DIR):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)

        self.buses = {}       # bus_id -> Bus
        self.drivers = {}     # driver_id -> Driver
        self.routes = {}      # route_id -> Route
        self.stops = {}       # stop_id -> Stop
        self.passengers = {}  # passenger_id -> Passenger
        self.fees = {}        # fee_id -> Fee
        self.trips = {}       # trip_id -> Trip
        self.boardings = []   # list of Boarding

        self.load_all()

    # ---------- File Handling (CSV & JSON) ----------
    def _path(self, filename):
        return os.path.join(self.data_dir, filename)

    def _save_csv(self, filename, objects, fieldnames):
        with open(self._path(filename), "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows([obj.to_dict() for obj in objects])

    def _load_csv(self, filename, cls, key_attr):
        path = self._path(filename)
        result = {}
        if not os.path.exists(path):
            return result
        try:
            with open(path, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    obj = cls(**row)
                    result[getattr(obj, key_attr)] = obj
        except Exception as e:
            print(f"Warning: Could not load {filename}: {e}")
        return result

    def _save_json(self, filename, data):
        with open(self._path(filename), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    def _load_json(self, filename, default):
        path = self._path(filename)
        if not os.path.exists(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Warning: Could not load {filename}: {e}")
            return default

    def save_all(self):
        self._save_csv("buses.csv", self.buses.values(),
                       ["bus_id", "reg_no", "bus_type", "capacity", "status", "assigned_route_id"])
        self._save_csv("drivers.csv", self.drivers.values(),
                       ["driver_id", "name", "licence_no", "contact", "availability", "assigned_route_id"])
        self._save_csv("routes.csv", self.routes.values(),
                       ["route_id", "route_name", "start_point", "destination", "total_distance"])
        self._save_csv("stops.csv", self.stops.values(),
                       ["stop_id", "route_id", "stop_name", "sequence_no", "scheduled_time"])
        self._save_csv("passengers.csv", self.passengers.values(),
                       ["passenger_id", "name", "department", "contact", "pickup_stop", "route_id"])

        self._save_json("fees.json", [f.to_dict() for f in self.fees.values()])
        self._save_json("trips.json", [t.to_dict() for t in self.trips.values()])
        self._save_json("boardings.json", [b.to_dict() for b in self.boardings])
        print("All records saved successfully.")

    def load_all(self):
        self.buses = self._load_csv("buses.csv", Bus, "bus_id")
        self.drivers = self._load_csv("drivers.csv", Driver, "driver_id")
        self.routes = self._load_csv("routes.csv", Route, "route_id")
        self.stops = self._load_csv("stops.csv", Stop, "stop_id")
        self.passengers = self._load_csv("passengers.csv", Passenger, "passenger_id")

        for item in self._load_json("fees.json", []):
            fee = Fee(**item)
            self.fees[fee.fee_id] = fee
        for item in self._load_json("trips.json", []):
            trip = Trip(**item)
            self.trips[trip.trip_id] = trip
        self.boardings = [Boarding(**item) for item in self._load_json("boardings.json", [])]

    # ---------- Utility Methods (Functional Programming) ----------
    def route_capacity(self, route_id):
        caps = [b.capacity for b in self.buses.values()
                if b.assigned_route_id == route_id and b.status == "Active"]
        return reduce(lambda a, b: a + b, caps, 0)

    def route_passenger_count(self, route_id):
        return len(list(filter(lambda p: p.route_id == route_id, self.passengers.values())))

    # ---------- Section A: Bus, Driver, Route & Stop Management ----------
    def add_bus(self):
        bus_id = input("Bus ID: ").strip()
        if not bus_id or bus_id in self.buses:
            print("Error: Invalid or duplicate Bus ID.")
            return
        reg_no = input("Registration Number: ")
        bus_type = input("Bus Type (AC/Non-AC/Mini): ")
        cap = safe_input_int("Seating Capacity: ", min_val=1)
        status = input("Operational Status (Active/Maintenance/Inactive) [Active]: ").strip() or "Active"
        self.buses[bus_id] = Bus(bus_id, reg_no, bus_type, cap, status)
        print(f"Bus {bus_id} registered.")

    def add_driver(self):
        driver_id = input("Driver ID: ").strip()
        if not driver_id or driver_id in self.drivers:
            print("Error: Invalid or duplicate Driver ID.")
            return
        name = input("Driver Name: ")
        licence = input("Licence Number: ")
        contact = safe_input_pattern("Contact Number (10 digits): ", r"^\d{10}$",
                                     "Enter exactly 10 digits.")
        avail = input("Availability (Available/Assigned/On Leave) [Available]: ").strip() or "Available"
        self.drivers[driver_id] = Driver(driver_id, name, licence, contact, avail)
        print(f"Driver {driver_id} added.")

    def add_route(self):
        route_id = input("Route ID: ").strip()
        if not route_id or route_id in self.routes:
            print("Error: Invalid or duplicate Route ID.")
            return
        name = input("Route Name: ")
        start = input("Starting Point: ")
        dest = input("Destination: ")
        dist = safe_input_float("Total Distance (km): ", min_val=0.1)
        self.routes[route_id] = Route(route_id, name, start, dest, dist)
        print(f"Route {route_id} created.")

    def add_stop(self):
        stop_id = input("Stop ID: ").strip()
        if not stop_id or stop_id in self.stops:
            print("Error: Invalid or duplicate Stop ID.")
            return
        route_id = input("Route ID: ").strip()
        if route_id not in self.routes:
            print("Error: Route ID does not exist.")
            return
        stop_name = input("Stop Name: ")
        seq = safe_input_int("Sequence Number: ", min_val=1)
        sched_time = safe_input_pattern("Scheduled Time (HH:MM): ",
                                        r"^([01]\d|2[0-3]):[0-5]\d$",
                                        "Use valid 24-hour HH:MM format (e.g., 08:30).")
        self.stops[stop_id] = Stop(stop_id, route_id, stop_name, seq, sched_time)
        print(f"Stop {stop_id} added to route {route_id}.")

    def assign_bus_driver_to_route(self):
        route_id = input("Route ID to assign to: ").strip()
        if route_id not in self.routes:
            print("Error: Route not found.")
            return

        avail_buses = [b for b in self.buses.values() if b.status == "Active"]
        avail_drivers = [d for d in self.drivers.values() if d.availability in ("Available", "Assigned")]

        print("\nActive Buses:")
        for b in avail_buses:
            print(f"  {b.bus_id} | {b.reg_no} | Cap: {b.capacity} | Route: {b.assigned_route_id or 'None'}")
        bus_id = input("Select Bus ID: ").strip()
        if bus_id not in self.buses or self.buses[bus_id].status != "Active":
            print("Error: Bus not found or not Active.")
            return

        print("\nAvailable Drivers:")
        for d in avail_drivers:
            print(f"  {d.driver_id} | {d.name} | Status: {d.availability} | Route: {d.assigned_route_id or 'None'}")
        driver_id = input("Select Driver ID: ").strip()
        if driver_id not in self.drivers or self.drivers[driver_id].availability == "On Leave":
            print("Error: Driver not found or On Leave.")
            return

        pax = self.route_passenger_count(route_id)
        if self.buses[bus_id].capacity < pax:
            print(f"Warning: Bus capacity ({self.buses[bus_id].capacity}) < registered passengers ({pax}).")

        self.buses[bus_id].assigned_route_id = route_id
        self.drivers[driver_id].assigned_route_id = route_id
        self.drivers[driver_id].availability = "Assigned"
        print(f"Bus {bus_id} and Driver {driver_id} assigned to Route {route_id}.")

    def _pick_collection(self):
        print("Entity: 1. Bus  2. Driver  3. Route  4. Stop")
        opt = input("Select: ").strip()
        return {"1": self.buses, "2": self.drivers, "3": self.routes, "4": self.stops}.get(opt), opt

    def manage_records_menu(self):
        while True:
            print("\n--- A. Bus, Driver, Route & Stop Management ---")
            print("1. Add Bus          2. Add Driver        3. Add Route         4. Add Stop")
            print("5. View All         6. Search by ID      7. Update Record     8. Delete Record")
            print("9. Assign Bus & Driver to Route          0. Back")
            ch = input("Choice: ").strip()
            if ch == "1":
                self.add_bus()
            elif ch == "2":
                self.add_driver()
            elif ch == "3":
                self.add_route()
            elif ch == "4":
                self.add_stop()
            elif ch == "5":
                col, _ = self._pick_collection()
                if col is not None:
                    if not col:
                        print("No records found.")
                    for obj in col.values():
                        print(obj.to_dict())
            elif ch == "6":
                col, _ = self._pick_collection()
                if col is not None:
                    rec_id = input("Enter ID to search: ").strip()
                    print(col[rec_id].to_dict() if rec_id in col else "Record not found.")
            elif ch == "7":
                col, opt = self._pick_collection()
                if col is not None:
                    rec_id = input("Enter ID to update: ").strip()
                    if rec_id not in col:
                        print("Record not found.")
                    else:
                        obj = col[rec_id]
                        if opt == "1":
                            obj.status = input(f"New Status [{obj.status}]: ").strip() or obj.status
                            cap = input(f"New Capacity [{obj.capacity}]: ").strip()
                            if cap.isdigit() and int(cap) > 0:
                                obj.capacity = int(cap)
                        elif opt == "2":
                            obj.contact = input(f"New Contact [{obj.contact}]: ").strip() or obj.contact
                            obj.availability = input(f"New Availability [{obj.availability}]: ").strip() or obj.availability
                        elif opt == "3":
                            obj.route_name = input(f"New Name [{obj.route_name}]: ").strip() or obj.route_name
                        elif opt == "4":
                            obj.scheduled_time = input(f"New Scheduled Time HH:MM [{obj.scheduled_time}]: ").strip() or obj.scheduled_time
                        print("Record updated.")
            elif ch == "8":
                col, _ = self._pick_collection()
                if col is not None:
                    rec_id = input("Enter ID to delete: ").strip()
                    if rec_id in col:
                        del col[rec_id]
                        print(f"Deleted {rec_id}.")
                    else:
                        print("Record not found.")
            elif ch == "9":
                self.assign_bus_driver_to_route()
            elif ch == "0":
                break
            else:
                print("Invalid choice.")

    # ---------- Section B: Passenger Registration & Trip Management ----------
    def register_passenger(self): #(self) gives access to system's stores data
        pid = input("Passenger ID / SRN: ").strip()
        if not pid or pid in self.passengers:
            print("Error: Invalid or duplicate Passenger ID.")
            return
        route_id = input("Route ID: ").strip()
        if route_id not in self.routes:
            print("Error: Route ID does not exist.")
            return

        cap = self.route_capacity(route_id)
        current = self.route_passenger_count(route_id)
        if cap == 0:
            print("Error: No active bus assigned to this route. Assign a bus first.")
            return
        if current >= cap:
            print(f"Error: Bus capacity full on Route {route_id} ({current}/{cap}). Registration denied.")
            return

        name = input("Name: ")
        dept = input("Department: ")
        contact = safe_input_pattern("Contact Number (10 digits): ", r"^\d{10}$",
                                     "Enter exactly 10 digits.")#re module
        stop = input("Pickup Stop Name: ")
        self.passengers[pid] = Passenger(pid, name, dept, contact, stop, route_id)
        """
 Creates a new Passenger object using all six details
 and stores it inside the self.passengers dictionary with pid as the key
       """
        print(f"Passenger {pid} registered on Route {route_id} ({current + 1}/{cap} seats filled).")

    def record_fee(self):
        fee_id = input("Fee ID: ").strip()
        if not fee_id or fee_id in self.fees:
            print("Error: Invalid or duplicate Fee ID.")
            return
        pid = input("Passenger ID / SRN: ").strip()
        if pid not in self.passengers:
            print("Error: Passenger not found.")
            return
        period = input("Academic Period (e.g., 2026-27 Sem 1): ")
        amount = safe_input_float("Amount (INR): ", min_val=0)
        pdate = safe_input_pattern("Payment Date (YYYY-MM-DD): ",
                                   r"^\d{4}-\d{2}-\d{2}$",
                                   "Use YYYY-MM-DD format (e.g., 2026-12-22).")
        status = input("Status (Paid/Pending) [Paid]: ").strip() or "Paid"
        self.fees[fee_id] = Fee(fee_id, pid, period, amount, pdate, status)
        print(f"Fee record {fee_id} saved.")

    def schedule_trip(self):
        tid = input("Trip ID: ").strip()
        if not tid or tid in self.trips:
            print("Error: Invalid or duplicate Trip ID.")
            return
        route_id = input("Route ID: ").strip()
        bus_id = input("Bus ID: ").strip()
        driver_id = input("Driver ID: ").strip()

        if route_id not in self.routes or bus_id not in self.buses or driver_id not in self.drivers:
            print("Error: Route, Bus, or Driver ID does not exist.")
            return
        bus = self.buses[bus_id]
        driver = self.drivers[driver_id]

        if bus.assigned_route_id != route_id or driver.assigned_route_id != route_id:
            print("Error: Bus and Driver must both be assigned to this Route first.")
            return
        if bus.status != "Active" or driver.availability == "On Leave":
            print("Error: Bus must be Active and Driver must not be On Leave.")
            return

        tdate = safe_input_pattern("Trip Date (YYYY-MM-DD): ",
                                   r"^\d{4}-\d{2}-\d{2}$",
                                   "Use YYYY-MM-DD format (e.g., 2026-12-22).")
        s_dep = safe_input_pattern("Scheduled Departure (HH:MM): ",
                                   r"^([01]\d|2[0-3]):[0-5]\d$",
                                   "Use valid 24-hour HH:MM format.")
        s_arr = safe_input_pattern("Scheduled Arrival (HH:MM): ",
                                   r"^([01]\d|2[0-3]):[0-5]\d$",
                                   "Use valid 24-hour HH:MM format.")
        self.trips[tid] = Trip(tid, route_id, bus_id, driver_id, tdate, s_dep, s_arr, status="Scheduled")
        print(f"Trip {tid} scheduled successfully.")

    def record_boarding(self):
        tid = input("Trip ID: ").strip()
        if tid not in self.trips:
            print("Error: Trip not found.")
            return
        pid = input("Passenger ID / SRN: ").strip()
        if pid not in self.passengers:
            print("Error: Passenger not found.")
            return
        stop = input("Boarding Stop: ")
        status = input("Attendance Status (Present/Absent) [Present]: ").strip() or "Present"
        self.boardings.append(Boarding(tid, pid, stop, status))
        print(f"Boarding recorded for {pid} on trip {tid}.")

    def update_trip_status_and_times(self):
        tid = input("Trip ID: ").strip()
        if tid not in self.trips:
            print("Error: Trip not found.")
            return
        trip = self.trips[tid]
        print(f"Current Status: {trip.status}")
        new_status = input("New Status (Scheduled/In Progress/Completed/Cancelled): ").strip()
        if new_status not in ("Scheduled", "In Progress", "Completed", "Cancelled"):
            print("Error: Invalid status.")
            return
        trip.status = new_status
        if new_status == "Completed":
            trip.actual_departure = safe_input_pattern("Actual Departure (HH:MM): ",
                                                       r"^([01]\d|2[0-3]):[0-5]\d$",
                                                       "Use valid 24-hour HH:MM format.")
            trip.actual_arrival = safe_input_pattern("Actual Arrival (HH:MM): ",
                                                     r"^([01]\d|2[0-3]):[0-5]\d$",
                                                     "Use valid 24-hour HH:MM format.")
            if trip.scheduled_arrival:
                delay = parse_time_mins(trip.actual_arrival) - parse_time_mins(trip.scheduled_arrival)
                print(f"Trip completed. Calculated arrival delay: {delay} min(s).")
        else:
            print(f"Trip {tid} updated to {new_status}.")

    def generate_route_passenger_lists(self):
        for rid, route in self.routes.items():
            pax = [p for p in self.passengers.values() if p.route_id == rid]
            print(f"\nRoute {rid} - {route.route_name} ({len(pax)} passengers):")
            for p in pax:
                print(f"  {p.passenger_id} | {p.name} | {p.department} | Stop: {p.pickup_stop}")

    def passenger_trip_menu(self):
        while True:
            print("\n--- B. Passenger Registration & Trip Management ---")
            print("1. Register Passenger       2. Record Transport Fee     3. Schedule Trip")
            print("4. Record Boarding          5. Update Trip Status/Times 6. Route Passenger Lists")
            print("0. Back")
            ch = input("Choice: ").strip()
            if ch == "1":
                self.register_passenger()
            elif ch == "2":
                self.record_fee()
            elif ch == "3":
                self.schedule_trip()
            elif ch == "4":
                self.record_boarding()
            elif ch == "5":
                self.update_trip_status_and_times()
            elif ch == "6":
                self.generate_route_passenger_lists()
            elif ch == "0":
                break
            else:
                print("Invalid choice.")

    # ---------- Section C: Transport & Route Analytics ----------
    def show_analytics(self):
        print("\n================ TRANSPORT & ROUTE ANALYTICS ================")
        completed_trips = list(filter(lambda t: t.status == "Completed", self.trips.values()))

        # 1. Passenger count & seating utilization per route
        print("\n1. Route Passenger Count & Seating Utilization:")
        route_stats = []
        for rid, route in self.routes.items():
            pax_cnt = self.route_passenger_count(rid)
            cap = self.route_capacity(rid)
            util = (pax_cnt / cap * 100) if cap > 0 else 0.0
            comp_cnt = len([t for t in completed_trips if t.route_id == rid])
            route_stats.append((rid, route.route_name, pax_cnt, cap, util, comp_cnt))
            print(f"   {rid} ({route.route_name}): {pax_cnt}/{cap} seats ({util:.1f}% utilization)")

        # 2. Top 3 routes by passengers & completed trips
        print("\n2. Top 3 Routes (by Registered Passengers & Completed Trips):")
        top3 = sorted(route_stats, key=lambda x: (x[2], x[5]), reverse=True)[:3]
        for rank, r in enumerate(top3, 1):
            print(f"   #{rank} {r[0]} ({r[1]}) - {r[2]} passengers, {r[5]} completed trips")

        # 3 & 7. Average trip duration, average delay & punctuality (Cancelled excluded)
        print("\n3. Average Trip Duration, Delay & Punctuality (Completed Trips Only):")
        total_on_time = 0
        total_timed_trips = 0
        for rid in self.routes:
            rtrips = [t for t in completed_trips if t.route_id == rid and t.actual_departure and t.actual_arrival]
            if not rtrips:
                print(f"   {rid}: No completed trips with timing data.")
                continue
            durations = [parse_time_mins(t.actual_arrival) - parse_time_mins(t.actual_departure) for t in rtrips]
            delays = [parse_time_mins(t.actual_arrival) - parse_time_mins(t.scheduled_arrival)
                      for t in rtrips if t.scheduled_arrival]
            avg_dur = reduce(lambda a, b: a + b, durations, 0) / len(durations)
            avg_delay = reduce(lambda a, b: a + b, delays, 0) / len(delays) if delays else 0.0
            on_time = len([d for d in delays if d <= 5])
            total_on_time += on_time
            total_timed_trips += len(delays)
            print(f"   {rid}: Avg Duration = {avg_dur:.1f} min | Avg Delay = {avg_delay:.1f} min | On-Time (<=5 min) = {on_time}/{len(delays)}")

        if total_timed_trips > 0:
            print(f"   Overall Punctuality Rate: {total_on_time / total_timed_trips * 100:.1f}%")

        # 4. Buses with highest & lowest utilization
        print("\n4. Bus Utilization Extremes:")
        bus_utils = []
        for b in self.buses.values():
            pax = self.route_passenger_count(b.assigned_route_id) if b.assigned_route_id else 0
            u = (pax / b.capacity * 100) if b.capacity > 0 else 0.0
            bus_utils.append((b.bus_id, b.reg_no, u))
        if bus_utils:
            highest = max(bus_utils, key=lambda x: x[2])
            lowest = min(bus_utils, key=lambda x: x[2])
            print(f"   Highest: {highest[0]} ({highest[1]}) -> {highest[2]:.1f}%")
            print(f"   Lowest:  {lowest[0]} ({lowest[1]}) -> {lowest[2]:.1f}%")
        else:
            print("   No buses registered.")

        # 5. Total transport fee collection & outstanding fees (using reduce)
        paid_list = [f.amount for f in self.fees.values() if f.status.lower() == "paid"]
        pend_list = [f.amount for f in self.fees.values() if f.status.lower() != "paid"]
        paid_total = reduce(lambda a, b: a + b, paid_list, 0.0)
        pending_total = reduce(lambda a, b: a + b, pend_list, 0.0)
        print(f"\n5. Transport Fees: Collected = ₹{paid_total:,.2f} | Outstanding = ₹{pending_total:,.2f}")

        # 6. Passengers with repeated absence (>= 2 absences) using dict
        print("\n6. Passengers with Repeated Absence (>= 2):")
        abs_counts = {}
        for b in self.boardings:
            if b.attendance_status.lower() == "absent":
                abs_counts[b.passenger_id] = abs_counts.get(b.passenger_id, 0) + 1
        repeat_abs = [pid for pid, cnt in abs_counts.items() if cnt >= 2]
        if repeat_abs:
            for pid in repeat_abs:
                name = self.passengers[pid].name if pid in self.passengers else "Unknown"
                print(f"   {pid} ({name}): {abs_counts[pid]} absences")
        else:
            print("   None.")

        # 8. Routes where demand exceeds available seating capacity
        print("\n8. Over-Demand Routes (Passengers > Available Capacity):")
        over = [r for r in route_stats if r[2] > r[3]]
        if over:
            for r in over:
                print(f"   {r[0]} ({r[1]}): Demand {r[2]} > Capacity {r[3]}")
        else:
            print("   None.")

    # ---------- Section D: Reports & Data Management ----------
    def reports_menu(self):
        while True:
            print("\n--- D. Reports & Data Management ---")
            print("1. Passenger-wise Transport & Payment Report")
            print("2. Route-wise Passenger, Trip, Delay & Utilization Report")
            print("3. Monthly Transport Summary Report (YYYY-MM)")
            print("4. Save All Data Now")
            print("5. Run Built-in Doctests")
            print("0. Back")
            ch = input("Choice: ").strip()
            if ch == "1":
                for pid, p in self.passengers.items():
                    pfees = [f for f in self.fees.values() if f.passenger_id == pid]
                    paid = sum(f.amount for f in pfees if f.status.lower() == "paid")
                    pend = sum(f.amount for f in pfees if f.status.lower() != "paid")
                    print(f"{pid} | {p.name} | Route: {p.route_id} | Paid: ₹{paid:.2f} | Pending: ₹{pend:.2f}")
            elif ch == "2":
                self.show_analytics()
            elif ch == "3":
                ym = safe_input_pattern("Enter Month (YYYY-MM): ",
                                        r"^\d{4}-\d{2}$",
                                        "Use YYYY-MM format (e.g., 2026-12).")
                mtrips = [t for t in self.trips.values() if t.trip_date.startswith(ym)]
                comp = [t for t in mtrips if t.status == "Completed"]
                canc = [t for t in mtrips if t.status == "Cancelled"]
                mfees = sum(f.amount for f in self.fees.values()
                            if f.payment_date.startswith(ym) and f.status.lower() == "paid")
                delays = [parse_time_mins(t.actual_arrival) - parse_time_mins(t.scheduled_arrival)
                          for t in comp if t.actual_arrival and t.scheduled_arrival]
                avg_delay = sum(delays) / len(delays) if delays else 0.0
                print(f"\nMonthly Report ({ym}):")
                print(f"  Completed Trips : {len(comp)}")
                print(f"  Cancelled Trips : {len(canc)}")
                print(f"  Total Passengers: {len(self.passengers)}")
                print(f"  Fee Collection  : ₹{mfees:,.2f}")
                print(f"  Average Delay   : {avg_delay:.1f} min")
            elif ch == "4":
                self.save_all()
            elif ch == "5":
                print("\nRunning doctests on parse_time_mins()...")
                doctest.testmod(verbose=True)
            elif ch == "0":
                break
            else:
                print("Invalid choice.")

    # ---------- Main Menu Loop ----------
    def run(self):
        while True:
            print("\n============================================================")
            print("  ROUTEREADY — CAMPUS BUS SCHEDULING & TRANSPORT ANALYTICS")
            print("============================================================")
            print("1. Bus, Driver, Route & Stop Management")
            print("2. Passenger Registration & Trip Management")
            print("3. Transport & Route Analytics")
            print("4. Reports & Data Management")
            print("5. Save & Exit")
            ch = input("Select an option: ").strip()
            if ch == "1":
                self.manage_records_menu()
            elif ch == "2":
                self.passenger_trip_menu()
            elif ch == "3":
                self.show_analytics()
            elif ch == "4":
                self.reports_menu()
            elif ch == "5":
                self.save_all()
                print("Exiting RouteReady. Goodbye!")
                break
            else:
                print("Invalid option. Please enter 1–5.")


if __name__ == "__main__":
    app = RouteReadySystem()
    app.run()
