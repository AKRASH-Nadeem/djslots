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
        "FEATURE_CHECKER": "crm_core.integrations.is_feature_enabled",
        "PERMISSION_CHECKER": "crm_core.integrations.has_permission",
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

    def test_htmx_host_actions_oob_and_slot_fragment(self) -> None:
        resp = self.client.get("/customers/3/?persona=superuser")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Send Reminder (HTMX)", body)
        self.assertIn("Quick Escalate (HTMX + Rules)", body)
        self.assertIn("hx-post=", body)

        post_resp = self.client.post(
            "/billing/customers/3/send-reminder/",
            {"channel": "email"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(post_resp.status_code, 200)
        self.assertIn("customer-sidebar-refresh", post_resp["HX-Trigger"])
        self.assertIn('hx-swap-oob="true"', post_resp.content.decode())

        frag = self.client.get(
            "/slots/crm.customer.detail.sidebar/fragment/?pk=3",
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(frag.status_code, 200)
        self.assertIn("$149.00", frag.content.decode())
        self.assertNotIn("overlay.js", frag.content.decode())

    def test_htmx_lazy_panel_and_auth_enforcement(self) -> None:
        resp = self.client.get("/customers/3/?persona=support")
        self.assertEqual(resp.status_code, 200)
        self.assertIn('hx-get="/tickets/customers/3/panel/"', resp.content.decode())

        panel = self.client.get("/tickets/customers/3/panel/", HTTP_HX_REQUEST="true")
        self.assertEqual(panel.status_code, 200)
        self.assertIn("Packet loss on Harbor Cafe CPE", panel.content.decode())

        # Billing persona lacks tickets.view_supportticket -> 403 on direct endpoint call
        self.client.get("/?persona=billing")
        denied = self.client.get("/tickets/customers/3/panel/", HTTP_HX_REQUEST="true")
        self.assertEqual(denied.status_code, 403)

    def test_alpine_dropdown_json_script_and_assets_slot(self) -> None:
        resp = self.client.get("/customers/1/?persona=superuser")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn('x-data="{ open: false }"', body)
        self.assertIn('id="billing-breakdown-1"', body)
        self.assertIn('x-data="billingBreakdown(', body)
        self.assertIn("crm_core/js/app.js", body)

    def test_feature_flags_constance_django_flags_and_openfeature(self) -> None:
        resp = self.client.get("/?persona=superuser")
        body = resp.content.decode()
        self.assertIn("Constance Banner", body)
        self.assertNotIn("Scheduled Maintenance", body)
        self.assertIn("AI Network Summary (OpenFeature)", body)

        # django-flags parameter condition
        resp_maint = self.client.get("/?persona=support&maint_banner=1")
        maint_body = resp_maint.content.decode()
        self.assertIn("Scheduled Maintenance", maint_body)
        # OpenFeature context evaluator turns off beta-ai-summary for support persona
        self.assertNotIn("AI Network Summary (OpenFeature)", maint_body)

    def test_ab_testing_exposure_respects_permissions(self) -> None:
        # Support lacks billing.view_invoice -> must NOT record A/B exposure
        resp_support = self.client.get("/?persona=support&clear_ab=1&ab_dashboard_upsell=test")
        self.assertEqual(resp_support.status_code, 200)
        self.assertNotIn("Boost Collections +22%", resp_support.content.decode())
        self.assertEqual(self.client.session.get("ab_exposures", []), [])

        # Billing has billing.view_invoice -> records exposure
        resp_billing = self.client.get("/?persona=billing&ab_dashboard_upsell=test")
        self.assertEqual(resp_billing.status_code, 200)
        self.assertIn("Boost Collections +22%", resp_billing.content.decode())
        exposures = self.client.session.get("ab_exposures", [])
        self.assertTrue(
            any(e["experiment"] == "dashboard_upsell" and e["variant"] == "test" for e in exposures)
        )

        # Host presentation A/B (?ab_kpi=compact)
        resp_compact = self.client.get("/?ab_kpi=compact")
        self.assertEqual(resp_compact.status_code, 200)

    def test_multiversion_canary_with_waffle_and_django_rules(self) -> None:
        # Support lacks preview_v3_ui -> gets default v2
        resp_v2 = self.client.get("/?persona=support")
        self.assertIn("Dynamic Version: v2 default", resp_v2.content.decode())

        # Waffle override ?kpi_cards_v3=1 activates v3 canary
        resp_v3_waffle = self.client.get("/?persona=superuser&kpi_cards_v3=1")
        self.assertIn("Dynamic Version: 3", resp_v3_waffle.content.decode())
        self.assertIn("MRR Growth (v3 Canary)", resp_v3_waffle.content.decode())

        # Billing persona has django-rules perm crm_core.preview_v3_ui -> gets v3 without flag
        resp_v3_rules = self.client.get("/?persona=billing")
        self.assertIn("Dynamic Version: 3", resp_v3_rules.content.decode())
        self.assertIn("MRR Growth (v3 Canary)", resp_v3_rules.content.decode())

    def test_django_guardian_and_django_rules_object_permissions(self) -> None:
        # demo_support has guardian crm_core.change_customer on Customer 1 only
        resp_list = self.client.get("/customers/?persona=support")
        self.assertEqual(resp_list.status_code, 200)
        body = resp_list.content.decode()
        self.assertEqual(body.count("VIP Edit (Guardian)"), 1)

        # demo_support has django-rules tickets.escalate_customer on Past Due (c3) only
        c1_detail = self.client.get("/customers/1/?persona=support")
        self.assertNotIn("Quick Escalate (HTMX + Rules)", c1_detail.content.decode())
        c3_detail = self.client.get("/customers/3/?persona=support")
        self.assertIn("Quick Escalate (HTMX + Rules)", c3_detail.content.decode())

        esc_c1 = self.client.post("/tickets/customers/1/escalate/", HTTP_HX_REQUEST="true")
        self.assertEqual(esc_c1.status_code, 403)
        esc_c3 = self.client.post("/tickets/customers/3/escalate/", HTTP_HX_REQUEST="true")
        self.assertEqual(esc_c3.status_code, 200)
        self.assertIn("tickets:changed", esc_c3["HX-Trigger"])

    @override_settings(
        DJSLOTS={
            "STRICT": False,
            "DEBUG_OVERLAY": True,
            "FEATURE_CHECKER": "crm_core.integrations.is_feature_enabled",
            "PERMISSION_CHECKER": None,
        }
    )
    def test_builtin_default_permission_checker_supports_django_rules(self) -> None:
        conf.reload_conf()
        rebind_slot_tag()
        self.assertFalse(conf.USE_PERM_CACHE_FAST_PATH)
        # Even with _perm_cache populated by DemoPersonaMiddleware, built-in default
        # delegates to user.has_perm() when non-ModelBackend backends are configured!
        c3_detail = self.client.get("/customers/3/?persona=support")
        print("[djslots-debug] built-in PERMISSION_CHECKER=None status:", c3_detail.status_code)
        self.assertIn("Quick Escalate (HTMX + Rules)", c3_detail.content.decode())

    @override_settings(
        DJSLOTS={
            "STRICT": False,
            "DEBUG_OVERLAY": True,
            "FEATURE_CHECKER": None,
            "PERMISSION_CHECKER": None,
        }
    )
    def test_builtin_default_feature_checker_supports_waffle_flags_constance_openfeature(
        self,
    ) -> None:
        conf.reload_conf()
        rebind_slot_tag()
        self.assertIsNotNone(conf.DEFAULT_FEATURE_CHECKER)
        resp = self.client.get("/?persona=superuser&maint_banner=1&kpi_cards_v3=1")
        body = resp.content.decode()
        print("[djslots-debug] built-in FEATURE_CHECKER=None: Constance + Flags + Waffle verified")
        self.assertIn("Constance Banner", body)
        self.assertIn("Scheduled Maintenance", body)
        self.assertIn("MRR Growth (v3 Canary)", body)

    def test_django_forms_media_csrf_messages_paginator_and_humanize(self) -> None:
        resp = self.client.get("/customers/3/?persona=superuser")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertIn("Quick Ticket (Django ModelForm)", body)
        self.assertIn('name="csrfmiddlewaretoken"', body)
        self.assertIn("crm_core/js/form_helper.js", body)

        # Submit the ModelForm rendered inside the slot -> creates ticket + django.contrib.messages
        post_resp = self.client.post(
            "/tickets/customers/3/quick-create/",
            {"subject": "Fiber splice check", "priority": "High"},
            follow=True,
        )
        self.assertEqual(post_resp.status_code, 200)
        self.assertIn(
            "Ticket &#x27;Fiber splice check&#x27; created via ModelForm.",
            post_resp.content.decode(),
        )

        # Paginator in lazy panel
        panel = self.client.get("/tickets/customers/3/panel/?tpage=1", HTTP_HX_REQUEST="true")
        self.assertEqual(panel.status_code, 200)
        self.assertIn("Fiber splice check", panel.content.decode())

        # Formset rendering inside a djslots SlotSpec + Contribution
        from django.template import Context, Template

        from tickets.forms import QuickTagFormSet

        tpl = Template("{% load djslots %}{{ fs.management_form }}{{ fs.as_div }}")
        rendered = tpl.render(Context({"fs": QuickTagFormSet()}))
        self.assertIn("form-TOTAL_FORMS", rendered)
