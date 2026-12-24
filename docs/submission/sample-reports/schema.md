# NEXUS investigation 4633faac-98e5-4aa7-9d9c-ca6a5f5c5449

## Signal

    {
      "signal_id": "77755daf-7655-4938-a3ac-502421d53172",
      "source": "probe",
      "timestamp": "2026-04-01T11:00:00Z",
      "resource_id": "coldchain",
      "message": "Check service",
      "observed_metrics": {},
      "correlation_ids": {},
      "source_metadata": {
        "availability_service": "warehouse"
      }
    }

## Outcome

    confirmed / medium / schema_contract
    confirmed on coldchain. Direct operational evidence supports an incident even if recovery followed.

## Diagnosis

    Column zone was removed from landing.shipments before the consumer reported that column missing.
    An explicit schema contract failure was recorded for coldchain.
    Origin: coldchain
    Affected: coldchain
    high · 3 supporting observations across 2 source types, 0 counterobservations, 1 supported candidates and 0 gaps. An originating mechanism was verified.
    Ordinal assessment only; no calibrated probability is claimed.

## Claims and citations

    alternative_explanation / unverified / A changed column contract may have broken a consumer.
    provisional hypothesis · d02b0d4f-498b-4b38-9d94-c6801838f427
    Counterevidence:
    originating_root_cause / verified / Column zone was removed from landing.shipments before the consumer reported that column missing.
    schema change -> transformation column failure · 0411b58f-7db6-4b64-a8f2-261080d68966, 7404551b-9190-46ca-bc98-1c0a796f177c, d02b0d4f-498b-4b38-9d94-c6801838f427
    Counterevidence:
    proximate_failure / verified / An explicit schema contract failure was recorded for coldchain.
    recorded operation failure · d02b0d4f-498b-4b38-9d94-c6801838f427
    Counterevidence:

## Missing evidence

    None recorded.

## Timeline

    2026-04-01 10:58:00 UTC · event · audit_schema · Column definitions changed · 7404551b-9190-46ca-bc98-1c0a796f177c
    2026-04-01 10:59:00 UTC · event · audit_schema · Column definitions changed · 0411b58f-7db6-4b64-a8f2-261080d68966
    2026-04-01 11:00:00 UTC · event · audit_logs · Explicit schema contract failure / Recorded error · d02b0d4f-498b-4b38-9d94-c6801838f427
    2026-04-01 11:00:00 UTC · signal · intake · Reported anomaly ·
    2026-12-24 07:25:42 UTC · action · audit_logs · logs succeeded · d02b0d4f-498b-4b38-9d94-c6801838f427
    2026-12-24 07:25:42 UTC · action · audit_schema · schema succeeded · 7404551b-9190-46ca-bc98-1c0a796f177c, 0411b58f-7db6-4b64-a8f2-261080d68966

## Recorded decisions and calls

    Direct operational evidence supports an incident even if recovery followed.
    audit_schema on coldchain returned 2 records.
    Controller stopped with low_value. Diagnosis is supported.
    audit_logs · succeeded · 16 ms · d02b0d4f-498b-4b38-9d94-c6801838f427
    audit_schema · succeeded · 16 ms · 7404551b-9190-46ca-bc98-1c0a796f177c,0411b58f-7db6-4b64-a8f2-261080d68966

## Usage

    offline_deterministic
    191 ms
    {"iterations":1,"tool_calls":2,"model_calls":0,"token_usage":0,"estimated_token_usage":0}
    low_value
