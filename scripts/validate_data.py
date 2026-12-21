
import pandas as pd
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

files = [
    "properties.csv", "beds.csv", "tenants.csv",
    "guardians.csv", "documents.csv", "kyc_reviews.csv",
    "agreements.csv", "payments.csv", "onboarding_events.csv"
]

print("\n========== RECORD COUNTS ==========")

for filename in files:
    df = pd.read_csv(DATA_DIR / filename)
    print(f"{filename}: {len(df)} records")

properties = pd.read_csv(DATA_DIR / "properties.csv")
beds = pd.read_csv(DATA_DIR / "beds.csv")
tenants = pd.read_csv(DATA_DIR / "tenants.csv")
guardians = pd.read_csv(DATA_DIR / "guardians.csv")
documents = pd.read_csv(DATA_DIR / "documents.csv")
kyc = pd.read_csv(DATA_DIR / "kyc_reviews.csv")
agreements = pd.read_csv(DATA_DIR / "agreements.csv")
payments = pd.read_csv(DATA_DIR / "payments.csv")
events = pd.read_csv(DATA_DIR / "onboarding_events.csv")

checks = {
    "Tenant property references": tenants.property_id.isin(properties.property_id).all(),
    "Bed property references": beds.property_id.isin(properties.property_id).all(),
    "Guardian tenant references": guardians.tenant_id.isin(tenants.tenant_id).all(),
    "Document tenant references": documents.tenant_id.isin(tenants.tenant_id).all(),
    "KYC tenant references": kyc.tenant_id.isin(tenants.tenant_id).all(),
    "Agreement tenant references": agreements.tenant_id.isin(tenants.tenant_id).all(),
    "Agreement bed references": agreements.bed_id.isin(beds.bed_id).all(),
    "Payment agreement references": payments.agreement_id.isin(agreements.agreement_id).all(),
    "Event tenant references": events.tenant_id.isin(tenants.tenant_id).all(),
    "Unique tenant IDs": tenants.tenant_id.is_unique,
    "Unique bed IDs": beds.bed_id.is_unique,
    "Unique agreement IDs": agreements.agreement_id.is_unique,
    "No duplicate bed allocations": agreements.bed_id.is_unique,
    "Approved tenants have agreements": set(
        tenants.loc[tenants.onboarding_status == "KYC_APPROVED", "tenant_id"]
    ) == set(agreements.tenant_id),
    "Occupied beds match agreements": set(
        beds.loc[beds.status == "OCCUPIED", "bed_id"]
    ) == set(agreements.bed_id)
}

print("\n========== INTEGRITY CHECKS ==========")

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'FAIL'} - {name}")

print("\n========== FINAL RESULT ==========")
print("All checks passed." if all(checks.values()) else "Some checks failed.")
