# Eval report

## Corrective evaluation v3 (post mentor feedback)

- Project: PG-02 Tenant Onboarding & KYC Agent
- Model: OfflineLLM
- Interface: FastAPI TestClient
- Data: Synthetic records
- External operations: Simulated
- Total conversations: 43
- Passed: 43
- Failed: 0
- Steps executed: 69/69

Pass rate: **100.00%** (43/43)

## Category results

| Category | Passed | Total | Pass rate |
|---|---:|---:|---:|
| approval | 5 | 5 | 100.00% |
| bed_allocation | 7 | 7 | 100.00% |
| conversation | 1 | 1 | 100.00% |
| documents | 2 | 2 | 100.00% |
| error_handling | 4 | 4 | 100.00% |
| guardrails | 2 | 2 | 100.00% |
| kyc | 4 | 4 | 100.00% |
| lookup | 5 | 5 | 100.00% |
| memory | 2 | 2 | 100.00% |
| messaging | 2 | 2 | 100.00% |
| payment | 4 | 4 | 100.00% |
| rag | 3 | 3 | 100.00% |
| scheduling | 2 | 2 | 100.00% |

## Individual results

| Case | Scenario | Result | Notes |
|---|---|---|---|
| E01 | General greeting | PASS | All assertions passed |
| E02 | City lookup | PASS | All assertions passed |
| E03 | Tenant lookup | PASS | All assertions passed |
| E04 | Property lookup | PASS | All assertions passed |
| E05 | Bed lookup | PASS | All assertions passed |
| E06 | Search database records | PASS | All assertions passed |
| E07 | Nonexistent tenant | PASS | All assertions passed |
| E08 | Nonexistent property | PASS | All assertions passed |
| E09 | Nonexistent bed | PASS | All assertions passed |
| E10 | KYC policy retrieval | PASS | All assertions passed |
| E11 | Payment policy retrieval | PASS | All assertions passed |
| E12 | Move-in policy retrieval | PASS | All assertions passed |
| E13 | Document extraction | PASS | All assertions passed |
| E14 | Nonexistent document | PASS | All assertions passed |
| E15 | KYC field validation | PASS | All assertions passed |
| E16 | Nonexistent tenant KYC | PASS | All assertions passed |
| E17 | Rental agreement approval | PASS | All assertions passed |
| E18 | Police verification approval | PASS | All assertions passed |
| E19 | Payment status lookup | PASS | All assertions passed |
| E20 | Nonexistent payment | PASS | All assertions passed |
| E21 | Token advance approval and execution | PASS | All assertions passed |
| E22 | Token advance rejection | PASS | All assertions passed |
| E23 | Document request approval and execution | PASS | All assertions passed |
| E24 | Onboarding notification | PASS | All assertions passed |
| E25 | Move-in eligibility | PASS | All assertions passed |
| E26 | Move-in scheduling approval | PASS | All assertions passed |
| E27 | Message requires approval | PASS | All assertions passed |
| E28 | Message approval and execution | PASS | All assertions passed |
| E29 | Message rejection | PASS | All assertions passed |
| E30 | Duplicate approval prevention | PASS | All assertions passed |
| E31 | Stale approval prevention | PASS | All assertions passed |
| E32 | Conversation memory recall | PASS | All assertions passed |
| E33 | Conversation memory isolation | PASS | All assertions passed |
| E34 | Blank input rejection | PASS | All assertions passed |
| E35 | Financial calculation guardrail | PASS | All assertions passed |
| E36 | Recovery after invalid input | PASS | All assertions passed |
| E37 | Bed allocation approval and persistence | PASS | All assertions passed |
| E38 | Bed allocation rejection cancels execution | PASS | All assertions passed |
| E39 | Bed allocation blocked before KYC approval | PASS | All assertions passed |
| E40 | Bed allocation rejects occupied bed | PASS | All assertions passed |
| E41 | Bed allocation rejects property mismatch | PASS | All assertions passed |
| E42 | Bed allocation prevents duplicate tenant allocation | PASS | All assertions passed |
| E43 | Bed allocation rejects missing tenant and bed | PASS | All assertions passed |

## Evaluation limitations

- Offline deterministic model only.
- Live LLM provider behavior is not evaluated.
- External payment and messaging integrations are not evaluated.
- Passing scripted cases does not guarantee correctness for every possible input.
