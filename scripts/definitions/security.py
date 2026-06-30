"""Roles, chart/dashboard visibility, RLS and demo users for Horizon.

This runs inside the Superset application context (so it can use the security
manager and ORM directly, which is far more reliable across versions than the
REST endpoints for users/roles/RLS). It is invoked as a module after the REST
provisioning step:

    python -m definitions.security

It builds **three** demo users, each with a distinct role that differs on two
axes:

  1. **Dashboard access** (which dashboards the role can open) - enforced via
     the DASHBOARD_RBAC feature flag (per-dashboard role grants).
  2. **Chart visibility** (which charts/datasets the role can see and query) -
     enforced via per-dataset ``datasource access`` permissions. Only the
     Executive role gets blanket ``all_datasource_access``; the others are
     granted access to *exactly* the datasets behind the dashboards they can
     open, so their Charts list and queries are scoped to those charts.

  Plus row-level security: the Branch Manager only ever sees one branch's rows.

It is idempotent: re-running updates the existing roles, users, RLS rules,
dashboard grants and per-dataset permissions in place.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import settings  # noqa: E402


# Three roles, each with a different dashboard set and chart/dataset scope.
#   dashboards   - dashboard titles the role may open (DASHBOARD_RBAC).
#   all_datasets - True grants all_datasource_access (every chart visible);
#                  False scopes chart visibility to the role's dashboards.
#   branch       - if set, row-level security restricts the role to that branch.
ROLE_DEFS = {
    "Horizon_Executive": {
        "dashboards": ["Executive Dashboard", "Sales Analytics", "Inventory",
                       "Finance", "Debtors", "Data Quality & Sync Monitor"],
        "all_datasets": True,
        "branch": None,
    },
    "Horizon_BranchManager": {
        "dashboards": ["Sales Analytics", "Inventory", "Debtors"],
        "all_datasets": False,
        "branch": "Blantyre",
    },
    "Horizon_SalesAnalyst": {
        "dashboards": ["Sales Analytics"],
        "all_datasets": False,
        "branch": None,
    },
}

# Demo users (username -> first, last, email, role).
USER_DEFS = [
    ("exec_viewer", "Evelyn", "Executive", "exec@horizon.demo", "Horizon_Executive"),
    ("branch_manager", "Brian", "Banda", "manager@horizon.demo", "Horizon_BranchManager"),
    ("sales_analyst", "Sara", "Analyst", "analyst@horizon.demo", "Horizon_SalesAnalyst"),
]

# Artefacts from the previous five-user scheme, removed so a re-provision lands
# on a clean three-user state.
LEGACY_USERNAMES = [
    "demo_md", "demo_finance", "demo_blantyre_mgr",
    "demo_lilongwe_mgr", "demo_sales_blt1",
]
LEGACY_ROLES = [
    "Horizon_MD", "Horizon_Finance", "Horizon_BranchMgr_Blantyre",
    "Horizon_BranchMgr_Lilongwe", "Horizon_SalesRep_BLT1",
]


def run() -> None:
    from superset.app import create_app

    app = create_app()
    with app.app_context():
        from superset import db, security_manager
        from superset.connectors.sqla.models import SqlaTable
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice

        # Associate charts with their dashboards. Setting position_json via the
        # REST API does not always populate the dashboard<->slice relationship,
        # which leaves charts showing "no chart definition associated" and means
        # we cannot derive the datasets behind each dashboard.
        _associate_slices(db, Dashboard, Slice)

        # RLS model location moved across Superset versions; try known paths.
        RowLevelSecurityFilter = None
        for module_path in (
            "superset.row_level_security.models",
            "superset.connectors.sqla.models",
        ):
            try:
                mod = __import__(module_path, fromlist=["RowLevelSecurityFilter"])
                RowLevelSecurityFilter = getattr(mod, "RowLevelSecurityFilter")
                break
            except (ImportError, AttributeError):
                continue

        # Remove the previous five-user scheme so "replace" lands clean.
        _cleanup_legacy(db, security_manager, Dashboard, RowLevelSecurityFilter)

        # Base permissions every Horizon role needs to view dashboards/charts,
        # WITHOUT all_datasource_access (chart visibility is scoped per role).
        base_pvms = _gamma_like_pvms(security_manager)
        all_ds_pvm = security_manager.find_permission_view_menu(
            "all_datasource_access", "all_datasource_access"
        )

        # Which SqlaTables back each dashboard (via its associated slices).
        dash_tables = _dashboard_tables(db, Dashboard, SqlaTable)

        roles = {}
        for role_name, spec in ROLE_DEFS.items():
            role = security_manager.find_role(role_name)
            if not role:
                role = security_manager.add_role(role_name)
                print(f"[sec] created role {role_name}")

            perms = set(base_pvms)
            if spec["all_datasets"]:
                if all_ds_pvm:
                    perms.add(all_ds_pvm)
                print(f"[sec] {role_name}: all charts visible (all_datasource_access)")
            else:
                tables = set()
                for title in spec["dashboards"]:
                    tables |= dash_tables.get(title, set())
                granted = _grant_dataset_access(security_manager, perms, tables)
                print(f"[sec] {role_name}: chart visibility scoped to "
                      f"{granted} dataset(s) from {len(spec['dashboards'])} dashboard(s)")

            role.permissions = list(perms)
            roles[role_name] = role
        db.session.commit()

        # --- Dashboard access grants (DASHBOARD_RBAC) ------------------------
        dash_by_title = {d.dashboard_title: d for d in db.session.query(Dashboard).all()}
        horizon_roles = set(roles.values())
        # Reset Horizon role grants on every dashboard first (idempotent).
        for dash in dash_by_title.values():
            dash.roles = [r for r in dash.roles if r not in horizon_roles]
        for role_name, spec in ROLE_DEFS.items():
            for title in spec["dashboards"]:
                dash = dash_by_title.get(title)
                if dash and roles[role_name] not in dash.roles:
                    dash.roles = dash.roles + [roles[role_name]]
        db.session.commit()
        print("[sec] dashboard access grants applied")

        # --- Row-level security ---------------------------------------------
        if RowLevelSecurityFilter is not None:
            _apply_rls(db, security_manager, SqlaTable, RowLevelSecurityFilter, roles)
        else:
            print("[sec] WARNING: RowLevelSecurityFilter model not found; skipping RLS")

        # --- Users -----------------------------------------------------------
        for username, first, last, email, role_name in USER_DEFS:
            role = roles[role_name]
            user = security_manager.find_user(username=username)
            if user:
                user.roles = [role]
                user.first_name = first
                user.last_name = last
                user.email = email
                db.session.commit()
                try:
                    security_manager.reset_password(user.id, settings.DEMO_USER_PASSWORD)
                except Exception as exc:  # pragma: no cover
                    print(f"[sec] WARNING: could not reset password for {username}: {exc}")
                print(f"[sec] updated user {username} (role {role_name})")
            else:
                security_manager.add_user(
                    username=username,
                    first_name=first,
                    last_name=last,
                    email=email,
                    role=role,
                    password=settings.DEMO_USER_PASSWORD,
                )
                print(f"[sec] created user {username} (role {role_name})")
        db.session.commit()
        print("[sec] done")


def _cleanup_legacy(db, sm, Dashboard, RLSModel) -> None:
    """Delete legacy demo users, their roles and RLS filters (idempotent)."""
    for username in LEGACY_USERNAMES:
        user = sm.find_user(username=username)
        if user:
            db.session.delete(user)
            print(f"[sec] removed legacy user {username}")
    db.session.commit()

    legacy_roles = {sm.find_role(name) for name in LEGACY_ROLES}
    legacy_roles.discard(None)
    if not legacy_roles:
        return

    # Detach legacy roles from dashboards.
    for dash in db.session.query(Dashboard).all():
        kept = [r for r in dash.roles if r not in legacy_roles]
        if len(kept) != len(dash.roles):
            dash.roles = kept
    db.session.commit()

    # Delete RLS filters owned solely by legacy roles, else just detach them.
    if RLSModel is not None:
        for rls in db.session.query(RLSModel).all():
            if any(r in legacy_roles for r in rls.roles):
                remaining = [r for r in rls.roles if r not in legacy_roles]
                if remaining:
                    rls.roles = remaining
                else:
                    db.session.delete(rls)
        db.session.commit()

    for role in legacy_roles:
        name = role.name
        db.session.delete(role)
        print(f"[sec] removed legacy role {name}")
    db.session.commit()


def _associate_slices(db, Dashboard, Slice) -> None:
    """Set dashboard.slices from the chart ids referenced in position_json."""
    import json

    for dash in db.session.query(Dashboard).all():
        try:
            positions = json.loads(dash.position_json or "{}")
        except (ValueError, TypeError):
            continue
        chart_ids = [
            v.get("meta", {}).get("chartId")
            for v in positions.values()
            if isinstance(v, dict) and v.get("type") == "CHART"
            and v.get("meta", {}).get("chartId")
        ]
        if not chart_ids:
            continue
        slices = db.session.query(Slice).filter(Slice.id.in_(chart_ids)).all()
        dash.slices = slices
        print(f"[sec] associated {len(slices)} charts with '{dash.dashboard_title}'")
    db.session.commit()


def _dashboard_tables(db, Dashboard, SqlaTable):
    """Map dashboard title -> set of SqlaTables backing its charts."""
    tables_by_id = {t.id: t for t in db.session.query(SqlaTable).all()}
    out = {}
    for dash in db.session.query(Dashboard).all():
        tables = set()
        for sl in dash.slices:
            if getattr(sl, "datasource_type", "table") != "table":
                continue
            t = tables_by_id.get(sl.datasource_id)
            if t is not None:
                tables.add(t)
        out[dash.dashboard_title] = tables
    return out


def _table_perm(table):
    """The ``datasource access`` permission-view name for a SqlaTable."""
    perm = getattr(table, "perm", None)
    if perm:
        return perm
    getter = getattr(table, "get_perm", None)
    return getter() if callable(getter) else None


def _grant_dataset_access(sm, perms: set, tables) -> int:
    """Add ``datasource access`` PVMs for each table to ``perms``. Returns count."""
    granted = 0
    for table in tables:
        perm_name = _table_perm(table)
        if not perm_name:
            continue
        pvm = sm.find_permission_view_menu("datasource_access", perm_name)
        if pvm:
            perms.add(pvm)
            granted += 1
    return granted


def _gamma_like_pvms(sm):
    """Collect the permission-views a viewer role needs (Gamma minus SQL Lab).

    Deliberately EXCLUDES ``all_datasource_access`` so that chart visibility can
    be scoped per role via explicit per-dataset grants.
    """
    wanted = set()
    gamma = sm.find_role("Gamma")
    if gamma:
        wanted.update(gamma.permissions)
    # Permissions needed to view dashboards and query the datasets a role is
    # explicitly granted. No all_datasource_access here (scoped per role).
    needed = [
        ("can_read", "Dashboard"),
        ("can_read", "Chart"),
        ("can_read", "Dataset"),
        ("can_read", "Database"),
        ("menu_access", "Dashboards"),
        ("menu_access", "Charts"),
        ("can_dashboard", "Superset"),
        ("can_explore_json", "Superset"),
        ("can_explore", "Superset"),
        ("can_samples", "Datasource"),
        ("can_read", "SavedQuery"),
    ]
    for perm, view in needed:
        pvm = sm.find_permission_view_menu(perm, view)
        if pvm:
            wanted.add(pvm)
    # Strip all_datasource_access if Gamma happened to carry it.
    all_ds = sm.find_permission_view_menu("all_datasource_access", "all_datasource_access")
    wanted.discard(all_ds)
    return wanted


def _apply_rls(db, sm, SqlaTable, RLSModel, roles):
    """Create branch RLS filters and attach them to branch-scoped roles.

    The filter is applied to every dataset that has a ``branch`` column, so the
    Branch Manager only ever sees their own branch's rows.
    """
    branch_tables = [t for t in db.session.query(SqlaTable).all()
                     if any(col.column_name == "branch" for col in t.columns)]

    def upsert_filter(name, clause, role):
        existing = db.session.query(RLSModel).filter(RLSModel.name == name).first()
        if not existing:
            existing = RLSModel(name=name)
            db.session.add(existing)
        existing.clause = clause
        existing.filter_type = "Regular"
        existing.group_key = "branch"
        existing.tables = list(branch_tables)
        existing.roles = [role]
        return existing

    # Remove stale Horizon RLS filters from a previous (5-role) provisioning.
    horizon_role_set = set(roles.values())
    active_names = {
        f"RLS {name} branch" for name, spec in ROLE_DEFS.items() if spec["branch"]
    }
    for rls in db.session.query(RLSModel).all():
        owns_horizon = any(r in horizon_role_set for r in rls.roles)
        if owns_horizon and rls.name not in active_names:
            db.session.delete(rls)

    for role_name, spec in ROLE_DEFS.items():
        if not spec["branch"]:
            continue
        clause = f"branch = '{spec['branch']}'"
        upsert_filter(f"RLS {role_name} branch", clause, roles[role_name])
        print(f"[sec] RLS for {role_name}: {clause} on {len(branch_tables)} datasets")
    db.session.commit()


if __name__ == "__main__":
    run()
