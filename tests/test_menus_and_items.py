"""Mandatory tests 11 & 12: Menu building, active marking, group pruning, slot_items."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission, User
from django.contrib.contenttypes.models import ContentType
from django.template import Context, Template
from django.test import RequestFactory
from django.urls import resolve

from djslots import Action, MenuGroup, MenuItem, SlotSpec
from djslots.testing import build_snapshot, override_snapshot
from tests.testapp.models import Widget


@pytest.mark.django_db
def test_menu_active_and_pruning() -> None:
    user = User.objects.create_user(username="bob", password="pw")
    ct = ContentType.objects.get_for_model(Widget)
    perm = Permission.objects.get(content_type=ct, codename="view_widget")
    user.user_permissions.add(perm)

    snap = build_snapshot(
        slots=[SlotSpec(name="tests.nav.main", description="Main nav")],
        contributions=[
            MenuGroup(
                id="testapp.grp_billing",
                slot="tests.nav.main",
                label="Billing",
                slug="billing",
                weight=10,
            ),
            MenuGroup(
                id="testapp.grp_admin",
                slot="tests.nav.main",
                label="Admin",
                slug="admin",
                weight=20,
            ),
            MenuItem(
                id="testapp.item_bill",
                slot="tests.nav.main",
                label="Invoices",
                url_name="billing_home",
                group="billing",
                permissions=("testapp.view_widget",),
                weight=5,
            ),
            # Requires a perm Bob does NOT have -> group 'admin' becomes empty and must be pruned!
            MenuItem(
                id="testapp.item_secret",
                slot="tests.nav.main",
                label="Secret",
                url_name="tickets_home",
                group="admin",
                permissions=("testapp.delete_widget",),
            ),
            MenuItem(
                id="testapp.item_home",
                slot="tests.nav.main",
                label="Home",
                url_name="home",
                weight=1,
            ),
        ],
    )

    req = RequestFactory().get("/billing/")
    req.user = user
    req.resolver_match = resolve("/billing/")

    tpl = Template(
        '{% load djslots %}{% slot_menu "tests.nav.main" as nav %}'
        "{% for entry in nav %}[{{ entry.id }}:{{ entry.active }}|"
        "{% for ch in entry.children %}{{ ch.id }}:{{ ch.active }}{% endfor %}]{% endfor %}"
    )
    with override_snapshot(snap):
        out = tpl.render(Context({"request": req}))

    assert "[testapp.item_home:False|]" in out
    assert "[testapp.grp_billing:True|testapp.item_bill:True]" in out
    assert "testapp.grp_admin" not in out


def test_resolver_match_none_safe() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.nav.main", description="Main nav")],
        contributions=[
            MenuItem(id="testapp.home", slot="tests.nav.main", label="Home", url_name="home"),
        ],
    )
    req = RequestFactory().get("/")
    req.resolver_match = None  # Explicitly None (e.g. error page)
    tpl = Template(
        '{% load djslots %}{% slot_menu "tests.nav.main" as nav %}'
        "{% for entry in nav %}{{ entry.id }}={{ entry.active }}{% endfor %}"
    )
    with override_snapshot(snap):
        out = tpl.render(Context({"request": req}))
    assert out == "testapp.home=False"


def test_slot_items_actions() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.actions", description="Actions")],
        contributions=[
            Action(
                id="testapp.act_edit",
                slot="tests.page.actions",
                label="Edit",
                url_name="home",
                weight=10,
            ),
            Action(
                id="testapp.act_del",
                slot="tests.page.actions",
                label="Delete",
                href="/delete/",
                method="post",
                confirm="Are you sure?",
                weight=20,
            ),
        ],
    )
    req = RequestFactory().get("/")
    tpl = Template(
        '{% load djslots %}{% slot_items "tests.page.actions" as acts %}'
        "{% for a in acts %}{{ a.label }}({{ a.method }}:{{ a.url }}){% endfor %}"
    )
    with override_snapshot(snap):
        out = tpl.render(Context({"request": req}))
    assert out == "Edit(get:/)Delete(post:/delete/)"
