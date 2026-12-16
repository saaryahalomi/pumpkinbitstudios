# PumpkinBit Studios • Google Play purchase alerts

Extract at the repository root, including .github. All files in this public repository are visible. Only trusted maintainers should edit workflows or scripts. No Python dependencies. Run python3 -m unittest discover -s .github/sales locally. A simulated TimeoutError is expected.

## Google setup

1. In one Google Cloud project enable Cloud Pub/Sub, Google Play Android Developer API, IAM Credentials and Security Token Service. Create a topic play-sales and a dedicated pull subscription sales-mail with a 600 second acknowledgement deadline. Keep the default seven-day retention or extend it. Grant google-play-developer-notifications@system.gserviceaccount.com Pub/Sub Publisher on this topic only.
2. For each game in Play Console open Monetize with Play → Monetization setup. Enable real-time developer notifications, enter projects/PROJECT_ID/topics/play-sales, select all notifications including one-time products, save and send a test notification. Use a separate subscription for any other consumer. This workflow consumes and discards unrelated notifications on its own subscription.
3. Create a Google Cloud service account without a key. Grant Pub/Sub Subscriber on sales-mail. Invite the service account email in Play Console with access to the selected games and View financial data permission for purchase verification. Avoid order management or refund rights. Allow time for propagation.
4. Configure GitHub OIDC using https://github.com/google-github-actions/auth#workload-identity-federation-through-a-service-account . Use a dedicated workload identity pool and GitHub provider with issuer https://token.actions.githubusercontent.com and default audience. Map google.subject=assertion.sub and attribute.repository_id=assertion.repository_id. Replace placeholders in the provider condition below, including branch if needed. Use the numeric repository ID from the GitHub repository API.

        assertion.repository_id == 'REPO_ID' && assertion.ref == 'refs/heads/main' && assertion.workflow_ref == 'saaryahalomi/pumpkinbitstudios/.github/workflows/sales.yml@refs/heads/main'

   Grant roles/iam.workloadIdentityUser on the service account to this principal only

        principalSet://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/attribute.repository_id/REPO_ID

## GitHub → Settings → Secrets and variables → Actions

Repository variables

- GCP_PROVIDER = projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/providers/PROVIDER_ID
- GCP_ACCOUNT = service account email
- PLAY_SUB = projects/PROJECT_ID/subscriptions/sales-mail
- PLAY_GAMES = {"com.moonlightriders.game":"Moonlight Riders","pumpkinnight.saar.com":"Pumpkin Night"} (verify both IDs before use)
- SALES_ENABLED = true (set last, after merging to the default branch)

Repository secrets

- SALES_TO = the email used to register your Resend account
- RESEND_API_KEY = sending-only key created at https://resend.com/api-keys

The default onboarding sender can only mail the Resend account owner. For a different recipient verify a sending domain in Resend and change the sender in notify.py. Resend processes the order ID, country, product and time. No buyer email or purchase token is sent to Resend.

## Verify

Run Actions → PumpkinBit sales → Run workflow with smoke checked. Confirm receipt. This tests IAM and mail only. Run unchecked to drain the Play Console test event, which should log Ignored other event. Make a license tester purchase and look for Ignored test to confirm Play API access. The first real completed one-time purchase should produce an email. No real purchases are needed for setup.

Every 15 minutes when enabled, up to ten messages per run. Monitor Actions failures, billing minutes, subscription backlog and Resend delivery logs. Public repositories can lose scheduled runs after 60 days of inactivity. Resend suppresses identical retries for 24 hours. Later duplicates are possible. An accepted email can still bounce. This does not acknowledge customer purchases in Play Billing. Keep that logic in the game. No paid app downloads, refunds, subscriptions, revenue reports or weekly summaries. A completed purchase can include a promotional redemption. No price is inferred.
