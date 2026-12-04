"""Integration tests for crm_core and installed djslots plugins."""

from __future__ import annotations

from django.test import TestCase


class IspCrmIntegrationTests(TestCase):
    def test_dashboard_renders_host_and_plugins(self) -> None:
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Active Customers", body)
        self.assertIn("Open Support Tickets", body)
        self.assertIn("Network Uptime", body)
        self.assertIn("djslots-error", body)

    def test_customer_detail_renders_plugin_panels(self) -> None:
        resp = self.client.get("/customers/1/")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Create Invoice", body)
        self.assertIn("Billing Balance", body)
        self.assertIn("No open tickets for Acme Fiber Co..", body)
