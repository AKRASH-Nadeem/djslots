"""Integration tests for crm_core ORM queries, permissions, features, and edge cases."""

from __future__ import annotations

from django.test import RequestFactory, TestCase, override_settings

from crm_core.models import EquipmentNote
from djslots import conf
from djslots.render import clear_debug_events
from djslots.templatetags.djslots import rebind_slot_tag
from djslots.testing import render_slot
from djslots.views import inspector_view


@override_settings(
    DEBUG=True,
    DJSLOTS={
        "STRICT": False,
        "DEBUG_OVERLAY": True,
        "FEATURE_CHECKER": "crm_core.middleware.is_feature_enabled",
    },
)
class IspCrmIntegrationTests(TestCase):
    def setUp(self) -> None:
        conf.reload_conf()
        rebind_slot_tag()
        clear_debug_events()

    def tearDown(self) -> None:
        conf.reload_conf()
        rebind_slot_tag()

    def test_dashboard_renders_host_and_plugins_with_orm_queries(self) -> None:
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Total Subscribers (v2)", body)
        self.assertIn("$4,250", body)
        self.assertIn("SLA Breach: Harbor Cafe", body)
        self.assertIn("Core Latency", body)
        self.assertIn("Packet Loss", body)
        self.assertIn("djslots-error", body)

        # Inspector reports live SQL query counts and partial-batch validator error
        insp = inspector_view(RequestFactory().get("/__djslots__/"))
        self.assertEqual(insp.status_code, 200)
        insp_body = insp.content.decode()
        self.assertIn("billing.view_invoice", insp_body)
        self.assertIn("error: ValueError: KPI card requires", insp_body)

    def test_persona_permissions_and_feature_flag_gating(self) -> None:
        resp = self.client.get("/?persona=support&sla_feature=0")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertNotIn("Billing &amp; Invoices", body)
        self.assertIn("Open Tickets", body)
        self.assertNotIn("SLA Breaches", body)
        # Empty crm.dashboard.alerts falls back to placeholder_in_prod=True
        self.assertIn("All Systems Nominal", body)

        insp_body = inspector_view(RequestFactory().get("/__djslots__/")).content.decode()
        self.assertIn("hidden (PERMISSION_DENIED:billing.view_invoice)", insp_body)
        self.assertIn("hidden (FEATURE_DISABLED:sla_monitoring)", insp_body)

    def test_customer_detail_predicate_and_model_mismatch(self) -> None:
        resp_active = self.client.get("/customers/1/?slots=1")
        self.assertEqual(resp_active.status_code, 200)
        self.assertIn("+ Badge Slot", resp_active.content.decode())
        self.assertIn("Billing Balance", resp_active.content.decode())
        self.assertIn("$0.00", resp_active.content.decode())

        resp_past_due = self.client.get("/customers/3/?slots=0")
        self.assertEqual(resp_past_due.status_code, 200)
        past_body = resp_past_due.content.decode()
        self.assertIn("Past Due ($149.00)", past_body)
        self.assertIn("$149.00", past_body)

        note = EquipmentNote.objects.first()
        self.assertIsNotNone(note)
        out = render_slot("crm.customer.detail.sidebar", object=note)
        self.assertNotIn("Billing Balance", out)

    def test_customer_list_prefetched_zero_query_row_actions_and_htmx(self) -> None:
        resp = self.client.get("/customers/?slots=0")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Harbor Cafe", body)
        self.assertIn("$ Pay", body)

        hx = self.client.get("/htmx/activity-feed/?slots=1", HTTP_HX_REQUEST="true")
        self.assertEqual(hx.status_code, 200)
        hx_body = hx.content.decode()
        self.assertIn("<!--djslots:start", hx_body)
        self.assertNotIn("overlay.js", hx_body)
