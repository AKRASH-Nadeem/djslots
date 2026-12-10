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

from djslots import (
    Action,
    MenuItem,
    SlotSpec,
    TemplateContribution,
)
from djslots.checks import check_djslots, check_djslots_urls
from djslots.discovery import discover_and_freeze
from djslots.testing import build_snapshot, override_snapshot


def test_system_checks_errors_and_warnings() -> None:
    snap = build_snapshot(
        slots=[
            SlotSpec(
                name="tests.only.actions",
                description="Actions only",
                kinds=frozenset({Action}),
                max_contributions=1,
            ),
            SlotSpec(name="tests.only.actions", description="Different spec!"),  # E008
        ],
        contributions=[
            # E001: undeclared slot
            TemplateContribution(
                id="testapp.undeclared",
                slot="tests.does.not_exist",
                template="tests/contrib.html",
            ),
            TemplateContribution(
                id="testapp.typo",
                slot="tests.only.actons",
                template="tests/contrib.html",
            ),
            # E003: missing template, E005: wrong kind, E006: bad perm,
            # E007: bad id prefix, E011: requires > API_VERSION
            TemplateContribution(
                id="unknownapp.bad",
                slot="tests.only.actions",
                template="tests/missing_template.html",
                permissions=("invalid_perm_format",),
                requires=999,
            ),
            # E004: bad url_name
            Action(
                id="testapp.bad_url",
                slot="tests.only.actions",
                label="Bad URL",
                url_name="nonexistent_url_name",
            ),
            # W050: url_args unchecked, also pushes count to 2 > max_contributions=1 (W040)
            MenuItem(
                id="testapp.args_url",
                slot="tests.only.actions",
                label="Detail",
                url_name="item_detail",
                url_args=(1,),
            ),
        ],
    )

    with override_snapshot(snap):
        core_msgs = check_djslots()
        url_msgs = check_djslots_urls()

    ids = {m.id for m in core_msgs + url_msgs}
    assert "djslots.E001" in ids
    assert "djslots.E003" in ids
    assert "djslots.E004" in ids
    assert "djslots.E005" in ids
    assert "djslots.E006" in ids
    assert "djslots.E007" in ids
    assert "djslots.E008" in ids
    assert "djslots.E011" in ids
    assert "djslots.W050" in ids

    hints = {(m.id, m.obj.id): m.hint for m in core_msgs if m.obj and hasattr(m.obj, "id")}
    assert hints["djslots.E001", "testapp.undeclared"] is None
    assert (
        hints["djslots.E001", "testapp.typo"]
        == "Did you mean the declared slot 'tests.only.actions'?"
    )
    assert (
        hints["djslots.E005", "unknownapp.bad"]
        == "Use one of the allowed contribution kinds: Action."
    )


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
            SlotSpec(name="tests.page.main", description="Main page slot"),
            SlotSpec(name="tests.unused.slot", description="Unused slot"),
        ],
        contributions=[
            TemplateContribution(
                id="testapp.c1",
                slot="tests.page.main",
                template="tests/contrib.html",
            )
        ],
    )
    with override_snapshot(snap):
        out_json = StringIO()
        call_command("list_slots", "--json", stdout=out_json)
        data = json.loads(out_json.getvalue())
        assert [d["name"] for d in data] == ["tests.page.main", "tests.unused.slot"]

        out_unused = StringIO()
        call_command("list_slots", "--unused", "--json", stdout=out_unused)
        unused = json.loads(out_unused.getvalue())
        assert [d["name"] for d in unused] == ["tests.unused.slot"]

        out_md = StringIO()
        call_command("export_slot_catalog", "--format", "md", "--stable-only", stdout=out_md)
        assert "| `tests.page.main` |" in out_md.getvalue()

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
        assert "djslots Inspector" in resp.content.decode()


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
        # Subsequent query inside the same atomic block fails with TransactionManagementError
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
