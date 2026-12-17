"""White Spaces - 1:1 Coaching Pathway Tracker (MVP). Run: streamlit run app.py"""
import json
from datetime import datetime

import pandas as pd
import streamlit as st

import ai
import config
import data_checks
import scoring
import views

st.set_page_config(page_title="Coaching Pathway Tracker", layout="wide")

LEVELS = [(-2, "level_minus2"), (-1, "level_minus1"), (0, "level_0"), (1, "level_plus1"), (2, "level_plus2")]


@st.cache_data
def load():
    return data_checks.load()


d = load()
coachees, goals, sessions, coaches, issues = d["coachees"], d["goals"], d["sessions"], d["coaches"], d["issues"]
as_of = d["as_of"]
scores = scoring.gas_scores(goals, sessions)
coach_names = dict(zip(coaches.coach_id, coaches.coach_name))


def coach_label(cid):
    return coach_names.get(cid, f"Unknown coach ({cid})")


def show_flags(flags):
    for f in flags:
        if f == "ESCALATION":
            st.error(f"⚠ {views.ESCALATION_ALERT}")
        else:
            st.warning(f)


def formula_box():
    with st.expander("How the GAS score is calculated"):
        st.code(scoring.GAS_FORMULA, language=None)
        st.caption("Only valid sessions are used. Rows with errors are listed on the Data issues page.")


def pathway(cid, role):
    """Goals, five levels, baseline, latest rating and trend for one coachee."""
    row = scores[scores.coachee_id == cid]
    score = row.gas_score.iloc[0] if len(row) else None
    c1, c2 = st.columns(2)
    c1.metric("GAS score (latest ratings, mean)", "-" if score is None else f"{score:+.2f}")
    c2.metric("Goals rated", f"{row.goals_rated.iloc[0]} of {row.goals_rated.iloc[0] + row.goals_not_rated.iloc[0]}"
              if len(row) else "-")
    formula_box()
    visible = views.sessions_for(role, sessions)
    latest = scoring.latest_ratings(sessions).set_index("goal_id").gas_rating.to_dict()
    for _, g in goals[goals.coachee_id == cid].iterrows():
        st.markdown(f"#### {g.goal_id} · {g.competency}")
        st.write(g.goal_statement)
        base, last = g.baseline_rating, latest.get(g.goal_id)
        table = pd.DataFrame([{
            "Level": f"{v:+d}",
            "Description": g[col] or "(not written)",
            "Baseline": "◆" if base is not None and pd.notna(base) and int(base) == v else "",
            "Latest": "●" if last == v else "",
        } for v, col in reversed(LEVELS)])
        st.dataframe(table, hide_index=True, use_container_width=True)
        if base is None or pd.isna(base):
            st.caption("Baseline missing in the data (see Data issues).")
        trend = scoring.goal_trend(visible, g.goal_id)
        if len(trend):
            st.line_chart(trend.set_index("session_date").rename(columns={"gas_rating": "GAS rating"}), height=180)
        else:
            st.caption("No valid sessions for this goal yet.")
    return visible[visible.coachee_id == cid]


def load_approvals():
    if config.APPROVALS_FILE.exists():
        return json.loads(config.APPROVALS_FILE.read_text())
    return []


def save_approval(record):
    data = load_approvals()
    data.append(record)
    config.APPROVALS_FILE.write_text(json.dumps(data, indent=2))


# ---------------- sidebar ----------------
st.sidebar.title("Coaching Pathway Tracker")
role = st.sidebar.radio("View as", views.ROLES)
st.sidebar.caption(f"As of {as_of:%d %b %Y} · synthetic data")
st.sidebar.caption(f"AI: {'ON' if ai.is_enabled() else 'OFF'} (the tool works fully with AI off)")
st.sidebar.caption("Demo role switch only; no login system.")

# ---------------- Coachee ----------------
if role == "Coachee":
    cid = st.sidebar.selectbox("Coachee", coachees.coachee_id)
    st.header(f"My pathway · {cid}")
    mine = pathway(cid, role)
    st.subheader("My commitments")
    st.dataframe(mine.sort_values("session_date", ascending=False)[
        ["session_date", "goal_id", "commitments_made", "commitments_kept"]], hide_index=True)

# ---------------- Coach ----------------
elif role == "Coach":
    options = list(coaches.coach_id) + sorted(set(coachees.coach_id) - set(coaches.coach_id))
    coach = st.sidebar.selectbox("Coach", options, format_func=coach_label)
    st.header(f"Caseload · {coach_label(coach)}")
    load_tbl = scoring.coach_caseload(coaches, coachees, as_of).set_index("coach_id")
    if coach in load_tbl.index:
        r = load_tbl.loc[coach]
        msg = f"{r.active_coachees} active coachees (limit {r.max_active_coachees})"
        (st.error if r.over_limit else st.info)(("Over caseload limit: " if r.over_limit else "") + msg)
    else:
        st.warning("This coach is not in coaches.csv, so no caseload limit can be checked.")

    tab1, tab2, tab3 = st.tabs(["Who needs attention", "Coachee detail", "Draft GAS levels"])
    mine = coachees[coachees.coach_id == coach]
    with tab1:
        rows = []
        for cid in mine.coachee_id:
            f = scoring.coachee_flags(cid, sessions, as_of)
            last = sessions[sessions.coachee_id == cid].session_date.max()
            sc = scores.set_index("coachee_id").gas_score.get(cid)
            rows.append({"Coachee": cid, "GAS score": sc, "Last session": last,
                         "Flags": len(f), "Why": "; ".join(views.ESCALATION_ALERT if x == "ESCALATION" else x for x in f)})
        tbl = pd.DataFrame(rows).sort_values("Flags", ascending=False)
        st.dataframe(tbl, hide_index=True, use_container_width=True)
        for cid in mine.coachee_id:
            if "ESCALATION" in scoring.coachee_flags(cid, sessions, as_of):
                st.error(f"⚠ {cid}: {views.ESCALATION_ALERT}")
        st.caption(f"Rules: no session in more than {config.NO_SESSION_DAYS} days · no rating change over the last "
                   f"{config.FLAT_SESSIONS} sessions of a goal · under {config.MIN_COMMITMENTS_KEPT:.0%} of commitments "
                   f"kept · escalation flag set · coach above maximum caseload.")
    with tab2:
        if len(mine):
            cid = st.selectbox("Coachee", mine.coachee_id)
            show_flags(views.flags_for(role, scoring.coachee_flags(cid, sessions, as_of)))
            rows = pathway(cid, role)
            st.subheader("Session log (coach only, includes private notes)")
            st.dataframe(rows.sort_values("session_date", ascending=False), hide_index=True)
    with tab3:
        st.write("Write or draft the five GAS levels for a goal. AI output is a **Draft** until you approve it.")
        if len(mine):
            gl = goals[goals.coachee_id.isin(mine.coachee_id)]
            gid = st.selectbox("Goal", gl.goal_id,
                               format_func=lambda x: f"{x} · {gl.set_index('goal_id').goal_statement[x][:70]}")
            g = gl.set_index("goal_id").loc[gid]
            key = f"draft_{gid}"
            if st.button("Draft with AI", disabled=not ai.is_enabled(),
                         help="Sends only the goal statement and competency. Never notes or names."):
                draft = ai.draft_gas_levels(g.goal_statement, g.competency)
                if draft:
                    st.session_state[key] = draft
                else:
                    st.error("The AI draft failed validation and was not used. Write the levels yourself.")
            if not ai.is_enabled():
                st.caption("AI is off. You can still write the levels by hand.")
            draft = st.session_state.get(key, {c: g[c] for _, c in LEVELS})
            if draft.get("status") == "Draft":
                st.info(f"Draft from AI ({draft.get('model')}). Check and edit before approving.")
            edited = {c: st.text_input(f"Level {v:+d}", draft.get(c, ""), key=f"{key}_{c}") for v, c in reversed(LEVELS)}
            approver = st.text_input("Approved by (coach name)", coach_label(coach))
            if st.button("Approve these levels"):
                save_approval({"goal_id": gid, **edited, "source": "AI draft" if draft.get("status") == "Draft" else "Coach",
                               "approved_by": approver, "approved_at": datetime.now().isoformat(timespec="seconds")})
                st.success("Approved and saved.")
            done = [a for a in load_approvals() if a["goal_id"] == gid]
            if done:
                st.caption("Approval history")
                st.dataframe(pd.DataFrame(done)[["approved_at", "approved_by", "source"]], hide_index=True)

# ---------------- Sponsor ----------------
elif role == "Sponsor":
    cid = st.sidebar.selectbox("Coachee you sponsor", coachees.coachee_id)
    st.header(f"Agreed goals and progress · {cid}")
    st.caption("Sponsors see goals and progress only. Private coaching notes are never shown.")
    pathway(cid, role)

# ---------------- Partner ----------------
else:
    st.header("Partner overview")
    on = scoring.share_on_track(scores)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Coachees", len(coachees))
    c2.metric("Mean GAS score", f"{scores.gas_score.mean():+.2f}")
    c3.metric("At 0 or above", f"{on['on_track']} of {on['n']}")
    c4.metric("Data issues", len(issues))
    formula_box()

    t1, t2, t3, t4 = st.tabs(["Caseload", "Outcomes by group", "Needs attention", "Data issues"])
    with t1:
        st.dataframe(scoring.coach_caseload(coaches, coachees, as_of), hide_index=True)
        unknown = coachees[~coachees.coach_id.isin(coaches.coach_id)]
        if len(unknown):
            st.warning(f"{len(unknown)} coachee(s) assigned to a coach not in coaches.csv: "
                       + ", ".join(unknown.coachee_id))
    with t2:
        m = coachees.merge(scores, on="coachee_id")
        for col, label in [("role_type", "Finance vs non-finance"), ("nationalisation_track", "Nationalisation track")]:
            st.subheader(label)
            st.dataframe(m.groupby(col).agg(coachees=("coachee_id", "count"), mean_gas=("gas_score", "mean"),
                                            at_or_above_0=("gas_score", lambda x: int((x >= 0).sum())))
                         .round(2), use_container_width=True)
        st.caption("Small groups: treat differences as signals to look into, not proof.")
    with t3:
        rows = []
        for cid in coachees.coachee_id:
            f = views.flags_for(role, scoring.coachee_flags(cid, sessions, as_of))
            if f:
                rows.append({"Coachee": cid, "Coach": coach_label(coachees.set_index("coachee_id").coach_id[cid]),
                             "Why": "; ".join(f)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        st.caption("Wellbeing escalations are visible to the coach only.")
    with t4:
        st.dataframe(views.issues_for(role, issues), hide_index=True, use_container_width=True)

if role == "Coach":
    with st.expander("Data issues"):
        st.dataframe(issues, hide_index=True, use_container_width=True)
