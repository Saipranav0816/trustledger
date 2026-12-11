# XPO intelligence add-ons
Branch: xpo-final only. Enabled by default; append smartfund,fraudgraph to any explicit FEATURES override.
## Smart allocation
/admin/smartfund: deterministic greedy planner. Waiting 45, unmet proportion 35, completion 20; maximum achievable score 80 because the latter two proportions are complementary. No verified urgency field exists. Open flags and self-created needs are held. Review in existing General Fund; no writes from planner. Budget and case caps constrain recommendations.
## Fraud graph
/admin/fraudgraph: admin-only, read-only. Exact normalized phone, vendor/invoice, invoice file SHA-256 and photo SHA-256 matches create leads; existing open flags are shown. Shared vendors/coordinators are not fraud indicators. Bounded sample (100 cases, 500 records per evidence collection), no new fraud flags. Existing perceptual hash checks remain separate.
## Verification
Three unit tests added, not yet executed. Runtime and browser verification pending. No new dependencies. Deploy to a separate Render service and MongoDB database; existing deployment remains untouched.
