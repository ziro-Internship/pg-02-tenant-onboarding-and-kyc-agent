'''
"""Day 4: make synthetic (fake) data for your agent. Never use real people's data.

Run: python scripts/generate_data.py --rows 200
Change FIELDS to match your DATA_SCHEMA.md. Use an LLM for longer text (notes, messages) if you need it.
"""
import argparse
import json
import random
from pathlib import Path

from faker import Faker

CITIES = ["Hyderabad", "Bengaluru", "Chennai", "Pune", "Mumbai", "Delhi", "Vijayawada", "Visakhapatnam", "Kochi", "Jaipur"]


def make_rows(n: int, seed: int = 42) -> list[dict]:
    fake = Faker("en_IN")
    Faker.seed(seed)
    random.seed(seed)
    return [
        {
            "id": f"R{i:04d}",
            "name": fake.name(),
            "city": random.choice(CITIES),
            "amount_inr": random.randrange(500, 50_000, 50),
            "status": random.choice(["new", "active", "pending", "closed"]),
            "created_on": fake.date_between(start_date="-180d", end_date="today").isoformat(),
        }
        for i in range(1, n + 1)
    ]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=50)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    out = Path(__file__).resolve().parents[1] / "data" / "sample.json"
    out.write_text(json.dumps(make_rows(args.rows, args.seed), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {args.rows} rows to {out}")
'''


import csv
import random
from pathlib import Path
from faker import Faker

# Reproducible synthetic data
SEED = 42
random.seed(SEED)
Faker.seed(SEED)

fake = Faker("en_IN")

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def save_csv(filename, records):
    """Save a list of dictionaries as a CSV file."""
    if not records:
        return

    file_path = DATA_DIR / filename

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    print(f"Generated {filename}: {len(records)} records")


def generate_properties():
    """Generate three fictional PG properties."""

    property_names = [
        "Sunrise Residency",
        "Green Nest PG",
        "Comfort Stay"
    ]

    cities = [
        ("Hyderabad", "Telangana"),
        ("Bengaluru", "Karnataka"),
        ("Chennai", "Tamil Nadu")
    ]

    properties = []

    for index, name in enumerate(property_names, start=1):
        city, state = cities[index - 1]

        properties.append({
            "property_id": f"PG{index:03d}",
            "property_name": name,
            "address": fake.street_address(),
            "city": city,
            "owner_name": fake.name(),
            "contact_number": fake.numerify("9#########"),
            "created_at": fake.date_time().isoformat()
        })

    return properties


def generate_beds(properties):
    beds = []

    for property_data in properties:
        for room in range(101, 106):
            for bed_number in ["A", "B"]:
                beds.append({
                    "bed_id": f"BED{len(beds) + 1:03d}",
                    "property_id": property_data["property_id"],
                    "room_number": str(room),
                    "bed_number": bed_number,
                    "monthly_rent": random.choice([
                        6500, 7500, 8500, 9500, 11000, 12500
                    ]),
                    "status": "VACANT"
                })

    return beds



def generate_tenants(properties, count=50):
    scenarios = (
        ["KYC_APPROVED"] * 20
        + ["DOCUMENTS_PENDING"] * 10
        + ["NAME_MISMATCH"] * 5
        + ["AGE_VALIDATION_FAILED"] * 5
        + ["KYC_REJECTED"] * 5
        + ["KYC_PENDING"] * 5
    )

    random.shuffle(scenarios)

    tenants = []

    for index, scenario in enumerate(scenarios, start=1):

        property_data = properties[(index - 1) % len(properties)]

        if scenario == "AGE_VALIDATION_FAILED":
            dob = fake.date_of_birth(
                minimum_age=16,
                maximum_age=17
            )
        else:
            dob = fake.date_of_birth(
                minimum_age=18,
                maximum_age=35
            )

        tenants.append({
            "tenant_id": f"TEN{index:03d}",
            "full_name": fake.name(),
            "date_of_birth": dob.isoformat(),
            "gender": random.choice(["Male", "Female"]),
            "phone_number": fake.numerify("9#########"),
            "email": fake.email(),
            "occupation": random.choice([
                "Student",
                "Software Engineer",
                "Working Professional",
                "Intern"
            ]),
            "institution_or_company": fake.company(),
            "property_id": property_data["property_id"],
            "onboarding_status": scenario,
            "created_at": fake.date_time().isoformat()
        })

    return tenants



def generate_guardians(tenants):
    """Generate one fictional guardian for each tenant."""

    guardians = []
    relationships = ["Father", "Mother", "Brother", "Sister", "Guardian"]

    for index, tenant in enumerate(tenants, start=1):
        guardians.append({
            "guardian_id": f"GUA{index:03d}",
            "tenant_id": tenant["tenant_id"],
            "guardian_name": fake.name(),
            "relationship": random.choice(relationships),
            "phone_number": fake.numerify("9#########"),
            "address": " ".join(fake.address().split())
        })

    return guardians



def generate_documents(tenants):
    documents = []
    document_types = ["AADHAAR", "PHOTO", "COLLEGE_ID"]

    for tenant in tenants:
        scenario = tenant["onboarding_status"]

        for document_type in document_types:

            missing = (
                scenario == "DOCUMENTS_PENDING"
                and document_type == "COLLEGE_ID"
            )

            if missing:
                submission_status = "PENDING"
                ocr_status = "NOT_STARTED"
                extracted_name = ""
                submitted_at = ""

            else:
                submission_status = "SUBMITTED"
                ocr_status = "SUCCESS"
                extracted_name = tenant["full_name"]
                submitted_at = fake.date_time().isoformat()

                if (
                    scenario == "NAME_MISMATCH"
                    and document_type == "AADHAAR"
                ):
                    extracted_name = fake.name()

            documents.append({
                "document_id": f"DOC{len(documents) + 1:03d}",
                "tenant_id": tenant["tenant_id"],
                "document_type": document_type,
                "file_path": (
                    f"synthetic/{tenant['tenant_id']}/"
                    f"{document_type.lower()}.jpg"
                ),
                "submission_status": (
                    "PENDING" if missing else "SUBMITTED"
                ),
                "extracted_name": extracted_name,
                "extracted_date_of_birth": (
                    "" if missing else tenant["date_of_birth"]
                ),
                "masked_id_number": (
                    f"XXXX-XXXX-{random.randint(1000, 9999)}"
                    if document_type == "AADHAAR" and not missing
                    else ""
                ),
                "ocr_status": ocr_status,
                "submitted_at": submitted_at
            })

    return documents




def generate_kyc_reviews(tenants):
    reviews = []

    for index, tenant in enumerate(tenants, start=1):
        scenario = tenant["onboarding_status"]

        completeness = "COMPLETE"
        name_match = "MATCH"
        age_status = "PASS"
        decision = "PENDING"
        retry_count = 0
        notes = "Awaiting warden review."

        if scenario == "DOCUMENTS_PENDING":
            completeness = "INCOMPLETE"
            retry_count = random.randint(0, 3)
            notes = "College ID document is missing."

        elif scenario == "NAME_MISMATCH":
            name_match = "MISMATCH"
            notes = "Extracted name does not match tenant details."

        elif scenario == "AGE_VALIDATION_FAILED":
            age_status = "FAIL"
            notes = "Tenant does not meet the configured minimum age."

        elif scenario == "KYC_REJECTED":
            decision = "REJECTED"
            notes = "KYC rejected by warden."

        elif scenario == "KYC_APPROVED":
            decision = "APPROVED"
            notes = "KYC approved by warden."

        reviews.append({
            "review_id": f"KYC{index:03d}",
            "tenant_id": tenant["tenant_id"],
            "completeness_status": completeness,
            "name_match_status": name_match,
            "age_validation_status": age_status,
            "validation_notes": notes,
            "retry_count": retry_count,
            "warden_decision": decision,
            "reviewed_by": (
                "Warden_001"
                if decision in ["APPROVED", "REJECTED"]
                else ""
            ),
            "reviewed_at": (
                fake.date_time().isoformat()
                if decision in ["APPROVED", "REJECTED"]
                else ""
            )
        })

    return reviews


from datetime import timedelta

def generate_agreements(tenants, beds):
    agreements = []

    for tenant in tenants:
        if tenant["onboarding_status"] != "KYC_APPROVED":
            continue

        available_beds = [
            bed for bed in beds
            if bed["property_id"] == tenant["property_id"]
            and bed["status"] == "VACANT"
        ]

        if not available_beds:
            print(
                f"No vacant bed available for {tenant['tenant_id']}"
            )
            continue

        bed = random.choice(available_beds)
        bed["status"] = "OCCUPIED"

        start_date = fake.date_between(
            start_date="-30d",
            end_date="today"
        )

        end_date = start_date + timedelta(days=365)

        agreements.append({
            "agreement_id": f"AGR{len(agreements) + 1:03d}",
            "tenant_id": tenant["tenant_id"],
            "bed_id": bed["bed_id"],
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "monthly_rent": bed["monthly_rent"],
            "agreement_file_path": (
                f"synthetic/agreements/{tenant['tenant_id']}.pdf"
            ),
            "police_verification_file_path": (
                f"synthetic/police_verification/"
                f"{tenant['tenant_id']}.pdf"
            ),
            "owner_approval_status": "APPROVED",
            "agreement_status": "ACTIVE",
            "created_at": fake.date_time().isoformat()
        })

    return agreements


def generate_payments(agreements):
    payments = []

    for agreement in agreements:
        payment_types = ["TOKEN_ADVANCE", "MONTHLY_RENT"]

        for payment_type in payment_types:

            if payment_type == "TOKEN_ADVANCE":
                amount = random.choice([2000, 3000, 4000, 5000])
            else:
                amount = agreement["monthly_rent"]

            payment_status = random.choices(
                ["SUCCESS", "PENDING", "FAILED"],
                weights=[75, 15, 10],
                k=1
            )[0]

            payments.append({
                "payment_id": f"PAY{len(payments) + 1:03d}",
                "tenant_id": agreement["tenant_id"],
                "agreement_id": agreement["agreement_id"],
                "payment_type": payment_type,
                "amount": amount,
                "payment_status": payment_status,
                "payment_gateway": "RAZORPAY",
                "gateway_reference": (
                    f"SYNTH_REF_{len(payments) + 1:03d}"
                    if payment_status == "SUCCESS"
                    else ""
                ),
                "created_at": fake.date_time().isoformat(),
                "paid_at": (
                    fake.date_time().isoformat()
                    if payment_status == "SUCCESS"
                    else ""
                )
            })

    return payments


def generate_onboarding_events(tenants, documents, kyc_reviews, agreements, payments):
    events = []

    def add_event(tenant_id, event_type, description, performed_by):
        events.append({
            "event_id": f"EVT{len(events) + 1:03d}",
            "tenant_id": tenant_id,
            "event_type": event_type,
            "event_description": description,
            "performed_by": performed_by,
            "created_at": fake.date_time().isoformat()
        })

    # Tenant registration
    for tenant in tenants:
        add_event(
            tenant["tenant_id"],
            "TENANT_REGISTERED",
            "Tenant profile created.",
            "SYSTEM"
        )

    # Document submission
    for document in documents:
        if document["submission_status"] == "SUBMITTED":
            add_event(
                document["tenant_id"],
                "DOCUMENT_SUBMITTED",
                f"{document['document_type']} submitted.",
                "TENANT"
            )

    # KYC review
    for review in kyc_reviews:
        add_event(
            review["tenant_id"],
            "KYC_REVIEW",
            review["validation_notes"],
            "WARDEN"
            if review["warden_decision"] in ["APPROVED", "REJECTED"]
            else "SYSTEM"
        )

    # Bed allocation and agreement generation
    for agreement in agreements:
        add_event(
            agreement["tenant_id"],
            "BED_ALLOCATED",
            f"Bed {agreement['bed_id']} allocated.",
            "SYSTEM"
        )

        add_event(
            agreement["tenant_id"],
            "AGREEMENT_GENERATED",
            "Rental agreement generated.",
            "SYSTEM"
        )

    # Payment events
    for payment in payments:
        add_event(
            payment["tenant_id"],
            f"PAYMENT_{payment['payment_status']}",
            f"{payment['payment_type']} payment "
            f"{payment['payment_status'].lower()}.",
            "PAYMENT_GATEWAY"
        )

    return events


def main():
    properties = generate_properties()
    beds = generate_beds(properties)
    tenants = generate_tenants(properties)
    guardians = generate_guardians(tenants)
    documents = generate_documents(tenants)
    kyc_reviews = generate_kyc_reviews(tenants)

    agreements = generate_agreements(tenants, beds)
    payments = generate_payments(agreements)

    events = generate_onboarding_events(
    tenants, documents, kyc_reviews, agreements, payments
)

    save_csv("properties.csv", properties)
    save_csv("beds.csv", beds)
    save_csv("tenants.csv", tenants)
    save_csv("guardians.csv", guardians)
    save_csv("documents.csv", documents)
    save_csv("kyc_reviews.csv", kyc_reviews)
    save_csv("agreements.csv", agreements)
    save_csv("payments.csv", payments)
    save_csv("onboarding_events.csv", events)

    print("\nSynthetic data generation completed.")


if __name__ == "__main__":
    main()