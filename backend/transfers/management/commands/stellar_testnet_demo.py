import json

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from transfers.models import Corridor, Remittance
from transfers.services import create_remittance, run_to_completion, build_evidence_report

try:
    from stellar_sdk import Keypair
except Exception:  # pragma: no cover
    Keypair = None


class Command(BaseCommand):
    help = "Stellar Testnet anchor showcase helper: generate/fund a demo account and/or run a real testnet-settled demo remittance."

    def add_arguments(self, parser):
        parser.add_argument("--generate-keypair", action="store_true", help="Generate a new Stellar keypair for demo/testnet use.")
        parser.add_argument("--fund", metavar="PUBLIC_KEY", help="Fund a testnet account via Friendbot (public key).")
        parser.add_argument("--run-demo", action="store_true", help="Create and validate a demo remittance (uses configured integration mode; real testnet tx when mode=testnet and source secret set).")
        parser.add_argument("--corridor", default="US-KE", help="Corridor code for --run-demo (default: US-KE).")
        parser.add_argument("--amount", default="50.00", help="Send amount for --run-demo (default: 50.00).")
        parser.add_argument("--email", default="", help="Owner email for demo remittance (optional).")

    def handle(self, *args, **options):
        did = False

        if options["generate_keypair"]:
            did = True
            self._generate_keypair()

        if options["fund"]:
            did = True
            self._fund(options["fund"])

        if options["run_demo"]:
            did = True
            self._run_demo(options)

        if not did:
            self.stdout.write(self.style.WARNING("No action specified. Use --generate-keypair, --fund <PUBLIC_KEY>, and/or --run-demo."))
            self.stdout.write("Example: python manage.py stellar_testnet_demo --generate-keypair --fund <PUBLIC_KEY>")
            self.stdout.write("Then set SWIFTSEND_INTEGRATION_MODE=testnet and STELLAR_SOURCE_SECRET, and run: python manage.py stellar_testnet_demo --run-demo")

    def _generate_keypair(self):
        if Keypair is None:
            raise CommandError("stellar-sdk is not installed. Install dependencies from requirements.txt.")
        kp = Keypair.random()
        self.stdout.write(self.style.SUCCESS("Generated Stellar testnet demo keypair (store securely, never commit secrets):"))
        self.stdout.write(f"PUBLIC_KEY={kp.public_key}")
        self.stdout.write(f"SECRET_KEY={kp.secret}")
        self.stdout.write("Next: fund with Friendbot, then set STELLAR_SOURCE_SECRET/STELLAR_SOURCE_PUBLIC_KEY and SWIFTSEND_INTEGRATION_MODE=testnet.")

    def _fund(self, public_key: str):
        url = f"https://friendbot.stellar.org?addr={public_key}"
        self.stdout.write(f"Funding testnet account via Friendbot: {public_key}")
        try:
            resp = requests.get(url, timeout=30)
            if resp.status_code >= 400:
                raise CommandError(f"Friendbot funding failed ({resp.status_code}): {resp.text[:300]}")
            data = resp.json()
            self.stdout.write(self.style.SUCCESS("Testnet account funded/created (persists on testnet unless reset by network)."))
            tx = data.get("hash") or data.get("id") or data.get("result_xdr")
            if tx:
                self.stdout.write(f"Friendbot tx: {tx}")
        except CommandError:
            raise
        except Exception as exc:
            raise CommandError(f"Friendbot request failed: {exc}") from exc

    def _run_demo(self, options):
        cfg = getattr(settings, "SWIFTSEND_INTEGRATIONS", {}) or {}
        mode = str(cfg.get("mode", "mock")).lower()
        corridor_code = (options["corridor"] or "US-KE").upper()
        amount = options["amount"] or "50.00"
        corridor = Corridor.objects.filter(code__iexact=corridor_code, is_active=True).first()
        if not corridor:
            raise CommandError(f"Active corridor '{corridor_code}' not found.")

        owner = None
        if options["email"]:
            User = get_user_model()
            owner = User.objects.filter(email__iexact=options["email"]).first()

        validated = {
            "channel": Remittance.Channel.WEB,
            "sender_name": "Stellar Demo Sender",
            "sender_contact": "demo@swiftsend.local",
            "sender_country": corridor.send_country,
            "recipient_name": "Stellar Demo Recipient",
            "recipient_contact": "+254700000000",
            "recipient_country": corridor.receive_country,
            "recipient_payout_method": "mobile_money",
            "send_amount": amount,
            "idempotency_key": "",
        }
        remittance, _created = create_remittance(owner=owner, corridor=corridor, validated=validated)
        remittance = run_to_completion(remittance)
        report = build_evidence_report(remittance)

        self.stdout.write(self.style.SUCCESS(f"Demo remittance: {remittance.reference} ({remittance.status})"))
        self.stdout.write(f"Integration mode: {mode}")
        self.stdout.write(f"Stellar tx hash: {remittance.stellar_tx_hash or '-'}")
        self.stdout.write(f"On-ramp ref: {remittance.on_ramp_reference or '-'}")
        self.stdout.write(f"Anchor ref: {remittance.anchor_reference or '-'}")
        self.stdout.write(f"Payout ref: {remittance.payout_reference or '-'}")
        if remittance.stellar_tx_hash and mode in ("testnet", "real", "live"):
            self.stdout.write(f"Explorer: https://stellar.expert/explorer/testnet/tx/{remittance.stellar_tx_hash}")
        elif not cfg.get("stellar_source_secret") and mode in ("testnet", "real", "live"):
            self.stdout.write(self.style.WARNING("STELLAR_SOURCE_SECRET not set: adapter fell back to mock hash. Set a funded testnet secret for a real on-chain tx."))

        self.stdout.write(json.dumps({
            "reference": report["reference"],
            "status": report["status"],
            "verification": report["verification"],
            "limitations": report["limitations"],
        }, indent=2))
