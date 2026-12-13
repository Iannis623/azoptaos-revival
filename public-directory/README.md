# Azoptaos Revival directory

GET /v1/instances lists active public worlds. A host that opts in sends a POST over IPv4 every 15 seconds and unregisters at shutdown. A listing expires after 65 seconds. Expired entries are hidden immediately and purged on the next write. The edge supplies the address. Only the name, address, two ports and generated identifier are public. The database stores a hash of the random lease key. The directory does not relay game traffic.

Run node scripts/check.mjs with Node 24, then bash scripts/build.sh and node scripts/validate-artifact.mjs. Bind D1 as DB with the included SQL migration.

For deployment use your own Sites worker project with a generated .openai/hosting.json and D1 binding DB. Set PUBLIC_URL in support/public_directory.py to the new origin before packaging for your own community. No credentials or database contents ship with this source.
