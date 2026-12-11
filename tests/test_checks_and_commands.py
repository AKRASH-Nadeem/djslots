"""System checks, management commands, inspector view, and PostgreSQL atomic test."""

from __future__ import annotations

import json
import os
from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction
from django.test import Client, override_settings

from djslots import Contribution, RenderMode, SlotSpec, Stability
from djslots.checks import check_djslots
from djslots.discovery import discover_and_freeze
from djslots.testing import build_snapshot, override_snapshot


def test_system_checks_errors_and_warnings() -> None:
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.host.only",
                description="Host template only",
                template="tests/contrib.html",
                allow_custom_template=False,
                version=2,
                max_contributions=1,
            ),
            SlotSpec(
                name="tests.host.only",
                description="Different spec!",
                template="tests/contrib.html",
                version=2,
            ),  # E008
            SlotSpec(
                name="tests.exp.slot",
                description="Experimental slot",
                template="tests/contrib.html",
                stability=Stability.EXPERIMENTAL,
            ),
            SlotSpec(
                name="tests.list.slot",
                description="List slot",
                template="tests/contrib.html",
                render_mode=RenderMode.LIST,
            ),
            SlotSpec(
                name="tests.missing.slot_tpl",
                description="Missing slot template",
                template="tests/missing_slot_tpl.html",
            ),
        ],
        contributions=[
            # E001: undeclared slot
            Contribution(
                id="testapp.undeclared",
                slot="tests.does.not_exist",
                template="tests/contrib.html",
            ),
            Contribution(
                id="testapp.typo",
                slot="tests.host.onli",
                template="tests/contrib.html",
            ),
            # E003: missing template, E006: bad perm,
            # E007: bad id prefix, E011: version mismatch (pinned to 1, slot is 2)
            Contribution(
                id="unknownapp.bad",
                slot="tests.host.only",
                template="tests/missing_template.html",
                permissions=("invalid_perm_format",),
                version=1,
            ),
            # E005: custom template disallowed on v2, W040: pushes v2 to 2 > max_contributions=1
            Contribution(
                id="testapp.bad_custom_v2",
                slot="tests.host.only",
                template="tests/contrib.html",
                version=2,
            ),
            # W040: pushes tests.host.only v2 to 2 > max_contributions=1
            Contribution(
                id="testapp.valid_host",
                slot="tests.host.only",
                version=">=1, <=2",
            ),
            # W030: experimental slot without allow_experimental=True
            Contribution(
                id="testapp.exp_unack",
                slot="tests.exp.slot",
                template="tests/contrib.html",
            ),
            # E005: LIST slot requires context_fn
            Contribution(
                id="testapp.list_no_fn",
                slot="tests.list.slot",
            ),
        ],
    )

    with override_snapshot(snap):
        core_msgs = check_djslots()

    ids = {m.id for m in core_msgs}
    assert "djslots.E001" in ids
    assert "djslots.E003" in ids
    assert "djslots.E005" in ids
    assert "djslots.E006" in ids
    assert "djslots.E007" in ids
    assert "djslots.E008" in ids
    assert "djslots.E011" in ids
    assert "djslots.W030" in ids
    assert "djslots.W040" in ids

    hints = {(m.id, m.obj.id): m.hint for m in core_msgs if m.obj and hasattr(m.obj, "id")}
    assert hints["djslots.E001", "testapp.undeclared"] is None
    assert (
        hints["djslots.E001", "testapp.typo"] == "Did you mean the declared slot 'tests.host.only'?"
    )
    assert "host template 'tests/contrib.html'" in (
        hints["djslots.E005", "testapp.bad_custom_v2"] or ""
    )
    assert "Provide a 'context_fn'" in (hints["djslots.E005", "testapp.list_no_fn"] or "")
    assert "v2" in (hints["djslots.E011", "unknownapp.bad"] or "")
    assert "allow_experimental=True" in (hints["djslots.W030", "testapp.exp_unack"] or "")


def test_request_context_processor_check_points_to_settings() -> None:
    with override_settings(
        TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates"}]
    ):
        messages = check_djslots()
    message = next(m for m in messages if m.id == "djslots.E010")
    assert message.hint is not None
    assert "settings.py" in message.hint
    assert "OPTIONS['context_processors']" in message.hint


def test_discovery_error_retains_original_exception() -> None:
    failure = ImportError("failed to import contribution")
    with (
        patch("djslots.discovery.registry.begin_discovery"),
        patch("djslots.discovery.autodiscover_modules", side_effect=[None, failure]),
        pytest.raises(ImportError) as raised,
    ):
        discover_and_freeze()

    assert raised.value is failure
    assert "discovering 'ui' modules" in raised.value.__notes__[0]
    assert "manage.py check_slots" in raised.value.__notes__[0]


def test_management_commands() -> None:
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.page.main",
                description="Main page slot",
                template="tests/contrib.html",
                version=2,
            ),
            SlotSpec(
                name="tests.unused.slot",
                description="Unused slot",
                template="tests/contrib.html",
            ),
        ],
        contributions=[
            Contribution(
                id="testapp.c1",
                slot="tests.page.main",
                template="tests/contrib.html",
                version=2,
            )
        ],
    )
    with override_snapshot(snap):
        out_json = StringIO()
        call_command("list_slots", "--json", stdout=out_json)
        data = json.loads(out_json.getvalue())
        assert [d["name"] for d in data] == ["tests.page.main", "tests.unused.slot"]
        assert data[0]["version"] == 2
        assert data[0]["render_mode"] == "item"
        assert data[0]["contributions"][0]["version"] == 2

        out_unused = StringIO()
        call_command("list_slots", "--unused", "--json", stdout=out_unused)
        unused = json.loads(out_unused.getvalue())
        assert [d["name"] for d in unused] == ["tests.unused.slot"]

        out_md = StringIO()
        call_command("export_slot_catalog", "--format", "md", "--stable-only", stdout=out_md)
        assert "| `tests.page.main` | v2 | item |" in out_md.getvalue()

        out_check = StringIO()
        call_command("check_slots", stdout=out_check)


def test_inspector_view_debug_gate() -> None:
    client = Client()
    with override_settings(DEBUG=False):
        resp = client.get("/__djslots__/")
        assert resp.status_code == 404

    with override_settings(DEBUG=True):
        resp = client.get("/__djslots__/")
        assert resp.status_code == 200
        body = resp.content.decode()
        assert "djslots Inspector" in body
        assert "v1 &middot; item" in body


@pytest.mark.skipif(
    os.environ.get("DJSLOTS_TEST_POSTGRES") != "1",
    reason=(
        "PostgreSQL transaction-poisoning informational test runs only "
        "when DJSLOTS_TEST_POSTGRES=1."
    ),
)
@pytest.mark.xfail(
    reason="Known Django/psycopg limit: failed query inside atomic poisons transaction."
)
@pytest.mark.django_db
def test_postgres_failed_query_in_atomic() -> None:
    with transaction.atomic():
        with pytest.raises(DatabaseError), connection.cursor() as cur:
            cur.execute("SELECT * FROM nonexistent_table_djslots")
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
