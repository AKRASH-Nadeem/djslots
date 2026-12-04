"""Menu and data-kind resolution for {% slot_items %} and {% slot_menu %}."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from django.urls import NoReverseMatch, reverse
from django.utils.functional import Promise

from djslots import conf, registry
from djslots.contributions import Action, Contribution, MenuGroup, MenuItem, SlotContext
from djslots.signals import contribution_failed
from djslots.visibility import explain_visibility, is_visible

logger = logging.getLogger("djslots")


@dataclass(frozen=True, slots=True)
class DebugItemMeta:
    """Debug-only metadata attached to ResolvedItem.debug when DEBUG=True."""

    app: str
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ResolvedItem:
    """Immutable per-request data item exposed to host templates."""

    id: str
    label: str | Promise
    url: str
    icon: str = ""
    weight: int = 100
    active: bool = False
    children: tuple[ResolvedItem, ...] = ()
    method: str = "get"
    confirm: str | Promise | None = None
    group: str | None = None
    debug: DebugItemMeta | None = None


def _resolve_url(contribution: MenuItem | Action, ctx: SlotContext, slot_name: str) -> str | None:
    if isinstance(contribution, Action) and contribution.href:
        return contribution.href
    if not contribution.url_name:
        return ""
    try:
        return reverse(contribution.url_name, args=contribution.url_args)
    except NoReverseMatch as exc:
        if conf.STRICT:
            raise
        logger.exception(
            "Failed to reverse URL %r for contribution %s in slot %s",
            contribution.url_name,
            contribution.id,
            slot_name,
        )
        contribution_failed.send(
            sender=type(contribution),
            contribution=contribution,
            slot=slot_name,
            exc=exc,
            request=ctx.request,
        )
        return None


def _is_active(contribution: MenuItem | Action, resolved_url: str, ctx: SlotContext) -> bool:
    resolver_match = getattr(ctx.request, "resolver_match", None)
    request_path = getattr(ctx.request, "path", "") or ""
    if not contribution.url_name:
        return bool(resolved_url and request_path == resolved_url)
    if contribution.url_args:
        if request_path == resolved_url:
            return True
    elif resolver_match is not None and (
        resolver_match.view_name == contribution.url_name
        or resolver_match.url_name == contribution.url_name
    ):
        return True

    if isinstance(contribution, MenuItem):
        if resolver_match is not None and (
            resolver_match.view_name in contribution.active_url_names
            or resolver_match.url_name in contribution.active_url_names
        ):
            return True
        if contribution.active_prefixes and any(
            request_path.startswith(prefix) for prefix in contribution.active_prefixes
        ):
            return True

    return False


def _make_debug_meta(contribution: Contribution) -> DebugItemMeta | None:
    if not conf.DEBUG:
        return None
    return DebugItemMeta(app=contribution.id.split(".", 1)[0])


def build_slot_items(slot_name: str, ctx: SlotContext) -> list[ResolvedItem]:
    """Return visible MenuItem and Action contributions as ResolvedItem objects."""
    contributions = registry._snapshot.by_slot.get(slot_name)
    if not contributions:
        return []

    items: list[ResolvedItem] = []
    for c in contributions:
        if not isinstance(c, (MenuItem, Action)):
            continue
        if not is_visible(c, ctx):
            continue
        url = _resolve_url(c, ctx, slot_name)
        if url is None:
            continue
        active = _is_active(c, url, ctx)
        items.append(
            ResolvedItem(
                id=c.id,
                label=c.label,
                url=url,
                icon=c.icon,
                weight=c.weight,
                active=active,
                method=c.method if isinstance(c, Action) else "get",
                confirm=c.confirm if isinstance(c, Action) else None,
                group=c.group if isinstance(c, MenuItem) else None,
                debug=_make_debug_meta(c),
            )
        )
    return items


def build_slot_menu(slot_name: str, ctx: SlotContext) -> list[ResolvedItem]:
    """Build a menu tree: groups merged, empty groups pruned, active marked."""
    contributions = registry._snapshot.by_slot.get(slot_name)
    if not contributions:
        return []

    visible_groups: dict[str, MenuGroup] = {}
    group_children: dict[str, list[ResolvedItem]] = {}
    top_level_entries: list[tuple[int, str, MenuGroup | ResolvedItem]] = []

    for c in contributions:
        if isinstance(c, MenuGroup):
            if not is_visible(c, ctx):
                continue
            visible_groups[c.slug] = c
            group_children.setdefault(c.slug, [])
            top_level_entries.append((c.weight, c.id, c))
        elif isinstance(c, MenuItem):
            if not is_visible(c, ctx):
                continue
            url = _resolve_url(c, ctx, slot_name)
            if url is None:
                continue
            active = _is_active(c, url, ctx)
            resolved = ResolvedItem(
                id=c.id,
                label=c.label,
                url=url,
                icon=c.icon,
                weight=c.weight,
                active=active,
                group=c.group,
                debug=_make_debug_meta(c),
            )
            if c.group is not None:
                group_children.setdefault(c.group, []).append(resolved)
            else:
                top_level_entries.append((c.weight, c.id, resolved))

    tree: list[ResolvedItem] = []
    for _weight, _cid, entry in top_level_entries:
        if isinstance(entry, MenuGroup):
            children = tuple(group_children.get(entry.slug, ()))
            if not children:
                continue  # Prune empty groups
            tree.append(
                ResolvedItem(
                    id=entry.id,
                    label=entry.label,
                    url="",
                    icon=entry.icon,
                    weight=entry.weight,
                    active=any(child.active for child in children),
                    children=children,
                    group=entry.slug,
                    debug=_make_debug_meta(entry),
                )
            )
        else:
            tree.append(entry)
    return tree


def debug_explain_data_slot(
    slot_name: str, ctx: SlotContext
) -> list[tuple[Contribution, bool, tuple[str, ...]]]:
    """Return visibility explanation for all contributions in a slot (DEBUG helper)."""
    contributions = registry._snapshot.by_slot.get(slot_name, ())
    return [(c, *explain_visibility(c, ctx)) for c in contributions]
