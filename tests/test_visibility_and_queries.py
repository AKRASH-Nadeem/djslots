"""Mandatory tests 8 & 13: Zero-query guarantees, permission memoization, and model filtering."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from django.contrib.auth.models import Permission, User
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory

from djslots import SlotSpec, TemplateContribution
from djslots.testing import assert_no_lazy_queries, build_snapshot, override_snapshot, render_slot
from tests.testapp.models import Gadget, Widget


@pytest.mark.django_db
def test_empty_slot_zero_queries() -> None:
    snap = build_snapshot(slots=[SlotSpec(name="tests.empty.slot", description="Empty")])
    with override_snapshot(snap), assert_no_lazy_queries(max_queries=0):
        out = render_slot("tests.empty.slot")
    assert out == ""


@pytest.mark.django_db
def test_populated_slot_zero_framework_queries() -> None:
    snap = build_snapshot(
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=[
            TemplateContribution(
                id="testapp.c1",
                slot="tests.page.main",
                template="tests/contrib.html",
            ),
            TemplateContribution(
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
        slots=[SlotSpec(name="tests.detail.sidebar", description="Detail sidebar")],
        contributions=[
            TemplateContribution(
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
        slots=[SlotSpec(name="tests.page.main", description="Main")],
        contributions=[
            TemplateContribution(
                id="testapp.p1",
                slot="tests.page.main",
                template="tests/contrib.html",
                permissions=("testapp.view_widget",),
            ),
            TemplateContribution(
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


def test_custom_permission_checker_is_context_specific_per_request() -> None:
    from django.test import override_settings

    from djslots import conf

    def checker(_user, _perm, ctx):  # type: ignore[no-untyped-def]
        return ctx.get("object").pk == 1

    snap = build_snapshot(
        slots=[SlotSpec(name="tests.object.sidebar", description="Object sidebar")],
        contributions=[
            TemplateContribution(
                id="testapp.object_panel",
                slot="tests.object.sidebar",
                template="tests/contrib.html",
                permissions=("testapp.view_widget",),
            )
        ],
    )
    req = RequestFactory().get("/")
    req.user = object()
    with override_settings(DEBUG=False, DJSLOTS={"PERMISSION_CHECKER": checker}):
        conf.reload_conf()
        try:
            with override_snapshot(snap):
                assert "contrib" in render_slot(
                    "tests.object.sidebar", request=req, object=SimpleNamespace(pk=1)
                )
                assert (
                    render_slot("tests.object.sidebar", request=req, object=SimpleNamespace(pk=2))
                    == ""
                )
        finally:
            conf.reload_conf()


def test_custom_feature_checker_is_context_specific_per_request() -> None:
    from django.test import override_settings

    from djslots import conf

    def checker(_feature, ctx):  # type: ignore[no-untyped-def]
        return ctx.get("object").pk == 1

    snap = build_snapshot(
        slots=[SlotSpec(name="tests.feature.sidebar", description="Feature sidebar")],
        contributions=[
            TemplateContribution(
                id="testapp.feature_panel",
                slot="tests.feature.sidebar",
                template="tests/contrib.html",
                feature="object_feature",
            )
        ],
    )
    req = RequestFactory().get("/")
    with override_settings(DEBUG=False, DJSLOTS={"FEATURE_CHECKER": checker}):
        conf.reload_conf()
        try:
            with override_snapshot(snap):
                assert "contrib" in render_slot(
                    "tests.feature.sidebar", request=req, object=SimpleNamespace(pk=1)
                )
                assert (
                    render_slot("tests.feature.sidebar", request=req, object=SimpleNamespace(pk=2))
                    == ""
                )
        finally:
            conf.reload_conf()
