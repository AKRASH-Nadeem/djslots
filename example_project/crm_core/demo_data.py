"""Idempotent demo data seeder for the ISP CRM example project."""

from __future__ import annotations

from datetime import date

from django.contrib.auth.models import Permission, User
from django.contrib.contenttypes.models import ContentType
from guardian.shortcuts import assign_perm
from waffle.models import Flag

from billing.models import Invoice
from crm_core.models import Customer, EquipmentNote
from tickets.models import SupportTicket


def ensure_demo_data() -> None:
    """Seed customers, invoices, tickets, flags, and demo persona users if missing."""
    if (
        Customer.objects.exists()
        and User.objects.filter(username="demo_billing").exists()
        and Flag.objects.filter(name="kpi_cards_v3").exists()
    ):
        return

    c1, _ = Customer.objects.get_or_create(
        id=1, defaults={"name": "Acme Fiber Co.", "plan": "10G Business", "status": "Active"}
    )
    c2, _ = Customer.objects.get_or_create(
        id=2, defaults={"name": "Northside Clinic", "plan": "1G Dedicated", "status": "Active"}
    )
    c3, _ = Customer.objects.get_or_create(
        id=3, defaults={"name": "Harbor Cafe", "plan": "500M Pro", "status": "Past Due"}
    )

    EquipmentNote.objects.get_or_create(
        customer=c1, defaults={"note": "MikroTik CCR2116 Core Router (Rack A4)"}
    )

    if not Invoice.objects.exists():
        Invoice.objects.bulk_create(
            [
                Invoice(
                    customer=c1,
                    number="INV-1001",
                    amount_cents=240000,
                    is_paid=True,
                    due_date=date(2026, 12, 1),
                ),
                Invoice(
                    customer=c2,
                    number="INV-1002",
                    amount_cents=185000,
                    is_paid=True,
                    due_date=date(2026, 12, 1),
                ),
                Invoice(
                    customer=c3,
                    number="INV-1003",
                    amount_cents=14900,
                    is_paid=False,
                    due_date=date(2026, 11, 25),
                ),
            ]
        )

    if not SupportTicket.objects.exists():
        SupportTicket.objects.bulk_create(
            [
                SupportTicket(
                    customer=c2,
                    subject="BGP session flap on secondary uplink",
                    priority="High",
                    is_open=True,
                    sla_breached=False,
                ),
                SupportTicket(
                    customer=c3,
                    subject="Packet loss on Harbor Cafe CPE",
                    priority="Critical",
                    is_open=True,
                    sla_breached=True,
                ),
                SupportTicket(
                    customer=c3,
                    subject="Billing portal login reset",
                    priority="Low",
                    is_open=True,
                    sla_breached=False,
                ),
                SupportTicket(
                    customer=c2,
                    subject="Static IPv6 allocation request",
                    priority="Normal",
                    is_open=True,
                    sla_breached=False,
                ),
            ]
        )

    inv_ct = ContentType.objects.get_for_model(Invoice)
    tkt_ct = ContentType.objects.get_for_model(SupportTicket)
    billing_perms = list(
        Permission.objects.filter(content_type=inv_ct, codename__in=["view_invoice", "add_invoice"])
    )
    ticket_perms = list(
        Permission.objects.filter(
            content_type=tkt_ct, codename__in=["view_supportticket", "add_supportticket"]
        )
    )

    su, created = User.objects.get_or_create(
        username="demo_superuser", defaults={"is_superuser": True, "is_staff": True}
    )
    if created:
        su.set_unusable_password()
        su.save()

    b_user, created = User.objects.get_or_create(username="demo_billing")
    if created:
        b_user.set_unusable_password()
        b_user.save()
    b_user.user_permissions.set(billing_perms)

    s_user, created = User.objects.get_or_create(username="demo_support")
    if created:
        s_user.set_unusable_password()
        s_user.save()
    s_user.user_permissions.set(ticket_perms)

    v_user, created = User.objects.get_or_create(username="demo_viewer")
    if created:
        v_user.set_unusable_password()
        v_user.save()
    v_user.user_permissions.clear()

    # Seed django-waffle flags
    Flag.objects.get_or_create(name="kpi_cards_v3", defaults={"everyone": False})
    Flag.objects.get_or_create(name="billing_mrr_trend", defaults={"everyone": True})
    Flag.objects.get_or_create(name="waffle_percent_demo", defaults={"percent": 50})

    # Seed django-guardian object-level permission for demo_support on Acme Fiber Co. (c1) only
    assign_perm("crm_core.change_customer", s_user, c1)
