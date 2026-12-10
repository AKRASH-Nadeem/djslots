"""Integration tests for crm_core and installed djslots plugins."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from django.test import TestCase


class IspCrmIntegrationTests(TestCase):
    def test_dashboard_renders_host_and_plugins(self) -> None:
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Subscribers", body)
        self.assertIn("Monthly recurring", body)
        self.assertIn("Open tickets", body)
        self.assertIn("Open Support Tickets", body)
        self.assertIn("Network Uptime", body)
        self.assertNotIn("djslots-error", body)

    def test_provider_can_return_no_ticket_cards(self) -> None:
        resp = self.client.get("/?ticket_metrics=0")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Monthly recurring", body)
        self.assertNotIn("Open tickets", body)
        self.assertNotIn("SLA breaches", body)

    def test_failure_isolation_demo_is_opt_in(self) -> None:
        resp = self.client.get("/?demo_failure=1")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("djslots-error", body)
        self.assertIn("Open Support Tickets", body)

    def test_customer_detail_renders_plugin_panels(self) -> None:
        resp = self.client.get("/customers/1/")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Preview invoices", body)
        self.assertIn('method="post"', body)
        self.assertIn("csrfmiddlewaretoken", body)
        self.assertIn("Billing Balance", body)
        self.assertIn("No open tickets for Acme Fiber Co.", body)

    def test_post_action_endpoint_requires_post(self) -> None:
        self.assertEqual(self.client.get("/billing/reconcile/").status_code, 405)
        response = self.client.post("/billing/reconcile/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"requires POST", response.content)

    def test_hx_fragment_route_returns_only_the_fragment(self) -> None:
        response = self.client.get("/dashboard-summary/?slots=1", HTTP_HX_REQUEST="true")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="dashboard-summary"', response.content)
        self.assertNotIn(b"<!DOCTYPE html>", response.content)
        self.assertNotIn(b"overlay.js", response.content)
        self.assertIn(b"djslots:start", response.content)

    def test_row_actions_are_resolved_in_each_customer_context(self) -> None:
        response = self.client.get("/customers/")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertEqual(body.count(">Invoices</a>"), 3)
        self.assertEqual(body.count(">Past-due review</a>"), 1)
        self.assertEqual(body.count('title="Open Ticket"'), 3)

    def test_removing_optional_apps_takes_effect_after_process_restart(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [
                sys.executable,
                "manage.py",
                "list_slots",
                "--json",
                "--settings=isp_crm.settings_without_optional_apps",
            ],
            cwd=project_root,
            capture_output=True,
            check=True,
            text=True,
        )
        catalog = json.loads(result.stdout)
        contribution_ids = {
            contribution["id"] for slot in catalog for contribution in slot["contributions"]
        }
        self.assertIn("crm_core.subscriber_cards", contribution_ids)
        self.assertIn("billing.subscriber_cards", contribution_ids)
        self.assertNotIn("tickets.subscriber_cards", contribution_ids)
        self.assertNotIn("monitoring.uptime_widget", contribution_ids)
