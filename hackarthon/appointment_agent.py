import json
from langchain_ollama import OllamaLLM

# Use a lightweight model
llm = OllamaLLM(model="tinyllama")

# Load schedule
with open("schedule.json", "r") as file:
    schedules = json.load(file)


def suggest_specialization(symptom):
    prompt = f"""
You are a medical triage assistant.

Patient symptoms:
{symptom}

Choose ONLY ONE specialization from the list below.

Cardiologist
Dermatologist
Orthopedic
General Physician

Return ONLY the specialization name.
Do not explain.
Do not write sentences.
"""

    try:
        result = llm.invoke(prompt).strip()

        if "Cardiologist" in result:
            return "Cardiologist"
        elif "Dermatologist" in result:
            return "Dermatologist"
        elif "Orthopedic" in result:
            return "Orthopedic"
        elif "General Physician" in result:
            return "General Physician"

    except Exception:
        pass

    # Fallback rule-based logic
    symptom = symptom.lower()

    if any(word in symptom for word in
           ["chest pain", "heart", "shortness of breath", "palpitations"]):
        return "Cardiologist"

    elif any(word in symptom for word in
             ["skinrash", "itching", "allergy" ,"fever"]):
        return "Dermatologist"

    elif any(word in symptom for word in
             ["bone", "joint", "fracture", "knee pain", "back pain"]):
        return "Orthopedic"

    return "General Physician"


def get_available_slot(specialization):
    if specialization in schedules:
        slots = schedules[specialization]

        if slots:
            return slots[0]

    return None


def confirm_booking(patient_name, specialization, slot):
    print("\n" + "=" * 45)
    print("        APPOINTMENT CONFIRMED")
    print("=" * 45)

    print(f"Patient Name : {patient_name}")
    print(f"Doctor       : {slot['doctor']}")
    print(f"Specialist   : {specialization}")
    print(f"Date         : {slot['date']}")
    print(f"Time         : {slot['time']}")
    print("Status       : Confirmed")

    print("=" * 45)

    print("\nMock SMS Sent:")
    print(
        f"Dear {patient_name}, your appointment with "
        f"{slot['doctor']} is confirmed on "
        f"{slot['date']} at {slot['time']}."
    )


def main():
    print("\n===== Doctor Appointment Assistant =====\n")

    patient_name = input("Enter Patient Name: ")

    symptom = input(
        "Describe your symptoms "
        "(e.g. chest pain, skin rash, fever): "
    )

    specialization = suggest_specialization(symptom)

    print(f"\nSuggested Specialist: {specialization}")

    slot = get_available_slot(specialization)

    if not slot:
        print("\nNo appointments available.")
        return

    print("\nAvailable Appointment")
    print("-" * 30)
    print(f"Doctor : {slot['doctor']}")
    print(f"Date   : {slot['date']}")
    print(f"Time   : {slot['time']}")

    confirm = input(
        "\nDo you want to confirm this appointment? (yes/no): "
    ).lower()

    if confirm == "yes":
        confirm_booking(
            patient_name,
            specialization,
            slot
        )
    else:
        print("\nAppointment cancelled.")


if __name__ == "__main__":
    main()