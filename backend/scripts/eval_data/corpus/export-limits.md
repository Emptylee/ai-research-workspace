# Export Limits

Scheduled and on-demand exports produce CSV or Parquet files. A single export
is capped at 5 million rows; larger ranges are split into multiple files
delivered to the same destination.

Exports run at a lower priority than interactive API calls and may take several
minutes to prepare. Generated files are stored for 14 days and then deleted.
Export generation is not subject to API rate limits, but you can run at most
three large exports concurrently per project.
