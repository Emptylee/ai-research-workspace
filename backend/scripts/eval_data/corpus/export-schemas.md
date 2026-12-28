# Export Schemas

Exports are delivered as CSV with a header row, or as Parquet with an explicit
schema. CSV columns are `timestamp,meter_id,value,unit`. Parquet preserves
numeric types and timestamps for efficient loading.

Schemas are stable within a major version. If you need several metrics side by
side, join on `meter_id` and `timestamp` after exporting.
