# Managing Meters

Meters are registered per project and identified by a `meter_id` you choose.
You can edit a meter's name, timezone, and unit at any time.

Deleting a meter stops ingestion and removes its future readings, but readings
already stored follow the project's retention rules. Bulk import is available
through a CSV upload in the console or the `POST /meters/bulk` endpoint.
