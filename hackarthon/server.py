import json
import os
import sys
import uuid
from urllib.parse import urlparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import appointment_agent

PORT = 8000

class AppointmentHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Silent logger to prevent terminal clutter, or customize if needed
        sys.stderr.write("%s - - [%s] %s\n" %
                         (self.address_string(),
                          self.log_date_time_string(),
                          format%args))

    def _set_headers(self, content_type="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        # Enable CORS for convenience
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers(status=204)

    def do_GET(self):
        parsed_path = urlparse(self.path)
        path = parsed_path.path

        # Serve Frontend Landing & Triage Page
        if path == "/" or path == "/index.html":
            try:
                with open("index.html", "r", encoding="utf-8") as f:
                    content = f.read()
                self._set_headers("text/html")
                self.wfile.write(content.encode("utf-8"))
            except FileNotFoundError:
                self._set_headers("text/plain", 404)
                self.wfile.write(b"index.html not found.")
            return

        # Serve Confirm Screen Page
        elif path == "/confirm" or path == "/confirm.html":
            try:
                with open("confirm.html", "r", encoding="utf-8") as f:
                    content = f.read()
                self._set_headers("text/html")
                self.wfile.write(content.encode("utf-8"))
            except FileNotFoundError:
                self._set_headers("text/plain", 404)
                self.wfile.write(b"confirm.html not found.")
            return

        # Serve Secure Payment Success Screen Page
        elif path == "/payment_success" or path == "/payment_success.html":
            try:
                with open("payment_success.html", "r", encoding="utf-8") as f:
                    content = f.read()
                self._set_headers("text/html")
                self.wfile.write(content.encode("utf-8"))
            except FileNotFoundError:
                self._set_headers("text/plain", 404)
                self.wfile.write(b"payment_success.html not found.")
            return

        # API: Get Schedule
        elif path == "/api/schedule":
            try:
                with open("schedule.json", "r", encoding="utf-8") as f:
                    schedules = json.load(f)
                self._set_headers()
                self.wfile.write(json.dumps(schedules).encode("utf-8"))
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
            return

        # API: Get Appointments
        elif path == "/api/appointments":
            try:
                if not os.path.exists("appointments.json"):
                    with open("appointments.json", "w", encoding="utf-8") as f:
                        json.dump([], f)
                
                with open("appointments.json", "r", encoding="utf-8") as f:
                    appointments = json.load(f)
                self._set_headers()
                self.wfile.write(json.dumps(appointments).encode("utf-8"))
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
            return

        # Default fallback
        self._set_headers("text/plain", 404)
        self.wfile.write(b"404 Not Found")

    def do_POST(self):
        parsed_path = urlparse(self.path)
        path = parsed_path.path

        # Get Content Length to read body
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)
        
        try:
            body = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception:
            self._set_headers(status=400)
            self.wfile.write(json.dumps({"error": "Invalid JSON body"}).encode("utf-8"))
            return

        # API: Symptom Triage
        if path == "/api/triage":
            symptom = body.get("symptom", "")
            if not symptom:
                self._set_headers(status=400)
                self.wfile.write(json.dumps({"error": "Symptom description is required"}).encode("utf-8"))
                return
            
            try:
                # Call langchain agent logic
                specialization = appointment_agent.suggest_specialization(symptom)
                self._set_headers()
                self.wfile.write(json.dumps({"specialization": specialization}).encode("utf-8"))
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
            return

        # API: Book Appointment
        elif path == "/api/book":
            patient_name = body.get("patientName", "").strip()
            patient_email = body.get("patientEmail", "").strip()
            patient_phone = body.get("patientPhone", "").strip()
            specialization = body.get("specialization", "")
            selected_slot = body.get("slot", {})

            if not (patient_name and specialization and selected_slot):
                self._set_headers(status=400)
                self.wfile.write(json.dumps({"error": "Missing booking details (patientName, specialization, slot)"}).encode("utf-8"))
                return

            try:
                # Load Current Schedule
                with open("schedule.json", "r", encoding="utf-8") as f:
                    schedules = json.load(f)

                # Check and remove slot
                spec_slots = schedules.get(specialization, [])
                slot_found = False
                updated_slots = []
                
                for slot in spec_slots:
                    if (slot["doctor"] == selected_slot["doctor"] and 
                        slot["date"] == selected_slot["date"] and 
                        slot["time"] == selected_slot["time"]):
                        slot_found = True
                    else:
                        updated_slots.append(slot)

                if not slot_found:
                    self._set_headers(status=400)
                    self.wfile.write(json.dumps({"error": "Selected appointment slot is no longer available"}).encode("utf-8"))
                    return

                # Save updated schedules back
                schedules[specialization] = updated_slots
                with open("schedule.json", "w", encoding="utf-8") as f:
                    json.dump(schedules, f, indent=2)

                # Create booking entry
                appointment_id = "apt_" + str(uuid.uuid4())[:8]
                new_booking = {
                    "id": appointment_id,
                    "patientName": patient_name,
                    "patientEmail": patient_email,
                    "patientPhone": patient_phone,
                    "specialization": specialization,
                    "doctor": selected_slot["doctor"],
                    "date": selected_slot["date"],
                    "time": selected_slot["time"],
                    "status": "Confirmed"
                }

                # Load and Update Appointments
                if not os.path.exists("appointments.json"):
                    appointments = []
                else:
                    with open("appointments.json", "r", encoding="utf-8") as f:
                        appointments = json.load(f)

                appointments.append(new_booking)
                with open("appointments.json", "w", encoding="utf-8") as f:
                    json.dump(appointments, f, indent=2)

                self._set_headers()
                self.wfile.write(json.dumps({"success": True, "booking": new_booking}).encode("utf-8"))
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
            return

        # API: Cancel Appointment
        elif path == "/api/cancel":
            appointment_id = body.get("appointmentId", "")
            if not appointment_id:
                self._set_headers(status=400)
                self.wfile.write(json.dumps({"error": "Appointment ID is required"}).encode("utf-8"))
                return

            try:
                # Load current appointments
                if not os.path.exists("appointments.json"):
                    self._set_headers(status=404)
                    self.wfile.write(json.dumps({"error": "No appointments found"}).encode("utf-8"))
                    return

                with open("appointments.json", "r", encoding="utf-8") as f:
                    appointments = json.load(f)

                # Find booking
                booking_to_cancel = None
                updated_appointments = []
                for apt in appointments:
                    if apt["id"] == appointment_id:
                        booking_to_cancel = apt
                    else:
                        updated_appointments.append(apt)

                if not booking_to_cancel:
                    self._set_headers(status=404)
                    self.wfile.write(json.dumps({"error": "Appointment not found"}).encode("utf-8"))
                    return

                # Save updated appointments
                with open("appointments.json", "w", encoding="utf-8") as f:
                    json.dump(updated_appointments, f, indent=2)

                # Put slot back to schedule.json
                with open("schedule.json", "r", encoding="utf-8") as f:
                    schedules = json.load(f)

                specialization = booking_to_cancel["specialization"]
                returned_slot = {
                    "doctor": booking_to_cancel["doctor"],
                    "date": booking_to_cancel["date"],
                    "time": booking_to_cancel["time"]
                }

                if specialization not in schedules:
                    schedules[specialization] = []
                
                # Check if it's already there to prevent duplicates
                exists = False
                for slot in schedules[specialization]:
                    if (slot["doctor"] == returned_slot["doctor"] and
                        slot["date"] == returned_slot["date"] and
                        slot["time"] == returned_slot["time"]):
                        exists = True
                        break

                if not exists:
                    schedules[specialization].append(returned_slot)

                with open("schedule.json", "w", encoding="utf-8") as f:
                    json.dump(schedules, f, indent=2)

                self._set_headers()
                self.wfile.write(json.dumps({"success": True}).encode("utf-8"))
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
            return

        self._set_headers("text/plain", 404)
        self.wfile.write(b"404 Not Found")

def run(server_class=HTTPServer, handler_class=AppointmentHandler, port=PORT):
    server_address = ('', port)
    httpd = server_class(server_address, handler_class)
    print(f"Doctor Appointment Assistant server running at http://localhost:{port}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    print("Server stopped.")

if __name__ == "__main__":
    run()
