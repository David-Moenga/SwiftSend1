# Stellar Testnet Anchor Showcase (SwiftSend MVP)

This MVP demonstrates how SwiftSend can plug **anchor-style settlement** into its remittance flow **before integrating a real anchor**: it runs a complete, auditable flow with **simulated on-ramp/payout** and **real Stellar Testnet settlement** (verifiable transaction hash + memo on-chain).

## What this proves
- **Pluggable integration:** `on-ramp → Stellar settlement → destination anchor/payout` is implemented as staged adapters/services with evidence events (no core flow rewrite needed to swap providers).
- **Real on-chain settlement evidence (testnet):** when configured, the app submits a real Stellar **Testnet** transaction and records the `stellar_tx_hash` (viewable in a Stellar explorer) alongside remittance references.
- **Auditable evidence:** per-remittance progress, provider refs, and `evidence_report`/tracking endpoints show end-to-end traceability.
- **Anchor-ready path:** replace mock on-ramp/payout adapters and point settlement to real anchor/partner flows (e.g. SEP-24/6/31 with SEP-10/12/38 as required) while keeping the same orchestration and evidence model.

## Current demo flow (configured mode)
1. **Initiated / Quote** – corridor pricing captured (existing logic)
2. **On-ramp** – *mock adapter* confirms collection (`ONRAMP-*` ref)
3. **Stellar submit/settle** – *real Testnet tx* when `SWIFTSEND_INTEGRATION_MODE=testnet` and a funded `STELLAR_SOURCE_SECRET` is set (memo `SWIFTSEND:<reference>`), otherwise safe mock hash fallback
4. **Destination anchor / payout** – *mock adapters* (`ANCHOR-*`, `KESPAYOUT-*`)
5. **Completed** – evidence report includes `stellar_tx_hash` and refs

> Note: the showcase settlement tx is evidence-grade (defaults to a small native XLM payment/memo, self-payment by default). Real anchor integrations will use anchor-specified accounts/assets/trustlines and SEP/compliance flows.

## 1) Create & fund a persistent Stellar Testnet account
From `SwiftSend1/backend` (venv with deps installed):

```bash
# generate a demo keypair (store securely; never commit secrets)
.venv/bin/python manage.py stellar_testnet_demo --generate-keypair

# fund/create it on testnet via Friendbot (persists on testnet unless the network is reset)
.venv/bin/python manage.py stellar_testnet_demo --fund <PUBLIC_KEY>
```

You can also fund manually: `https://friendbot.stellar.org?addr=<PUBLIC_KEY>`.

## 2) Configure environment (Railway Variables or local `.env`, uncommitted)

```env
SWIFTSEND_INTEGRATION_MODE=testnet
STELLAR_NETWORK=testnet
STELLAR_HORIZON_URL=https://horizon-testnet.stellar.org
STELLAR_SOURCE_SECRET=<testnet_secret>
STELLAR_SOURCE_PUBLIC_KEY=<testnet_public>
STELLAR_DESTINATION_PUBLIC_KEY=<optional, defaults to source>
STELLAR_ASSET_CODE=XLM
STELLAR_ASSET_ISSUER=
STELLAR_ANCHOR_PROVIDER=Stellar Testnet (Demo Anchor)
ON_RAMP_PROVIDER=Mock On-Ramp (Demo)
KES_PAYOUT_PROVIDER=Mock Payout (Demo)
```

- Use `SWIFTSEND_INTEGRATION_MODE=mock` for a fully simulated run (no on-chain tx, but full flow/evidence).
- For a **real on-chain** showcase, set `testnet` + funded `STELLAR_SOURCE_SECRET` and ensure `stellar-sdk` is installed in the runtime (included in `requirements.txt`).
- Keep all secrets in env vars only (never in source/git). Redeploy/restart after changing Railway variables.

## 3) Run a showcase remittance

**CLI (creates + validates + prints evidence):**
```bash
.venv/bin/python manage.py stellar_testnet_demo --run-demo --corridor US-KE --amount 50.00
# optional owner: --email user@example.com
```
When in `testnet` mode with a valid funded secret, output includes a real tx hash and an explorer link:
`https://stellar.expert/explorer/testnet/tx/<HASH>`

**API (app flow):**
1. `POST /api/remittances/` (authenticated) to create a remittance for an active corridor.
2. `POST /api/remittances/<reference>/validate/` to run E2E to completion (or step via `/advance/`).
3. View evidence: `GET /api/remittances/<reference>/evidence/` or `GET /api/track/<reference>/` (public by reference), and the returned `evidence_report`/`verification.stellar_tx_hash`.

## 4) What to show in the demo
- Remittance reference, corridor, amounts/FX, and final `completed` status.
- **Stellar Testnet transaction hash** opened in an explorer (proves real settlement leg) with memo `SWIFTSEND:<reference>`.
- Evidence timeline/events showing on-ramp (mock), Stellar submit/settle (real testnet), destination anchor/payout (mock) refs.
- Explain that only the anchor/on-off-ramp providers are mocked; the orchestration, state machine, and settlement/evidence integration are production-shaped and ready to bind to real anchors/SEPs.

## Implementation pointers
- Adapter & mode: `backend/transfers/integrations.py` (`StellarTestnetAnchorAdapter`, `get_anchor_adapter`)
- Flow & evidence: `backend/transfers/services.py` (`advance_remittance`, `run_to_completion`, `build_evidence_report`)
- Config: `backend/swiftsend_api/settings.py` (`SWIFTSEND_INTEGRATIONS`)
- CLI helper: `backend/transfers/management/commands/stellar_testnet_demo.py`
- Env template: `backend/.env.example`
