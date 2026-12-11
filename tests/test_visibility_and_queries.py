"""Mandatory tests 8 & 13: Zero-query guarantees, permission memoization, and model filtering."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission, User
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory

from djslots import Contribution, SlotSpec
from djslots.testing import assert_no_lazy_queries, build_snapshot, override_snapshot, render_slot
from tests.testapp.models import Gadget, Widget


@pytest.mark.django_db
def test_empty_slot_zero_queries() -> None:
    snap = build_snapshot(
        slots=[
            SlotSpec(name="tests.empty.slot", description="Empty", template="tests/contrib.html")
        ]
    )
    with override_snapshot(snap), assert_no_lazy_queries(max_queries=0):
        out = render_slot("tests.empty.slot")
    assert out == ""


@pytest.mark.django_db
def test_populated_slot_zero_framework_queries() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=[
            Contribution(
                id="testapp.c1",
                slot="tests.page.main",
                template="tests/contrib.html",
            ),
            Contribution(
                id="testapp.c2",
                slot="tests.page.main",
                template="tests/contrib.html",
            ),
        ],
    )
    with override_snapshot(snap), assert_no_lazy_queries(max_queries=0):
        out = render_slot("tests.page.main")
    assert out.count("contrib") == 2


def test_models_filter_hidden_not_error() -> None:
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.detail.sidebar",
                description="Detail sidebar",
                template="tests/contrib.html",
            )
        ],
        contributions=[
            Contribution(
                id="testapp.widget_only",
                slot="tests.detail.sidebar",
                template="tests/contrib.html",
                models=("testapp.widget",),
            )
        ],
    )
    with override_snapshot(snap):
        assert render_slot("tests.detail.sidebar") == ""
        assert render_slot("tests.detail.sidebar", object=Gadget(title="G")) == ""
        assert "contrib" in render_slot("tests.detail.sidebar", object=Widget(name="W"))


@pytest.mark.django_db
def test_permission_memoized_per_request() -> None:
    user = User.objects.create_user(username="alice", password="pw")
    ct = ContentType.objects.get_for_model(Widget)
    perm = Permission.objects.get(content_type=ct, codename="view_widget")
    user.user_permissions.add(perm)

    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main", template="tests/contrib.html")],
        contributions=[
            Contribution(
                id="testapp.p1",
                slot="tests.page.main",
                template="tests/contrib.html",
                permissions=("testapp.view_widget",),
            ),
            Contribution(
                id="testapp.p2",
                slot="tests.page.main",
                template="tests/contrib.html",
                permissions=("testapp.view_widget",),
            ),
        ],
    )
    req = RequestFactory().get("/")
    req.user = user

    with override_snapshot(snap):
        out = render_slot("tests.page.main", request=req)
    assert out.count("contrib") == 2
    assert req._djslots.perm_memo == {"testapp.view_widget": True}  # type: ignore[attr-defined]
