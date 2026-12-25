# A small Langfuse on your own computer

`docker compose -f local-langfuse/compose.yml up -d`, then wait about a minute and open http://localhost:3100
(guide@example.com, password `local-only-password`). The keys in `.env.example` already fit.

This is the stack we tested with, not one to run a business on. It has fixed passwords, listens on this computer only,
keeps nothing when you remove it, and uses S3Mock in place of real file storage. For anything else, follow
https://langfuse.com/self-hosting or use Langfuse's own hosted service. The switch that sends usage statistics
to Langfuse is off here (`TELEMETRY_ENABLED: "false"`).

Stop and remove it: `docker compose -f local-langfuse/compose.yml down -v`
