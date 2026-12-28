# Throttling Policy

To protect the platform, the Grid API throttles traffic per project when it
spikes, regardless of plan. Clients should back off and batch writes.

Scheduled exports and webhook deliveries are exempt. Sustained high-volume
workloads should contact sales to discuss Enterprise limits and dedicated
capacity.
