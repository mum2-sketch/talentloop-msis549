import streamlit as st
import pandas as pd
from pathlib import Path


# ---- Paths ----
BASE_PATH = Path(__file__).resolve().parent

st.set_page_config(
    page_title="TalentLoop – Agentic Career Intelligence",
    layout="wide"
)

# ---- Load data ----
EMPLOYEE_DATA = pd.read_csv(BASE_PATH / 'talentloop_mock_hr_dataset_100_VFinal.csv')
ROLE_CATALOG = pd.read_csv(BASE_PATH / 'roles.csv')

# ---- Sidebar ----
st.sidebar.title("🔍 Employee Lookup")
employee_id = st.sidebar.text_input("Enter Employee ID", "1001")

# ---- Helper functions (Agents) ----
def _safe_split(raw_value):
    """Split semicolon-separated fields into a clean list."""
    if pd.isna(raw_value):
        return []
    return [part.strip() for part in str(raw_value).split(";") if part.strip()]


def _boolean_flag(raw_value):
    if isinstance(raw_value, bool):
        return raw_value
    return str(raw_value).strip().upper() == "TRUE"


def _attrition_risk(emp_row):
    """Lightweight rule-based risk model based on signals in the dataset."""
    score = 0
    drivers = []

    if _boolean_flag(emp_row.get("external_offer_present")):
        score += 3
        drivers.append("External offer in play")

    views = float(emp_row.get("internal_roles_viewed_last_30d", 0))
    apps = float(emp_row.get("internal_applications_last_30d", 0))
    if views >= 5 or apps >= 1:
        score += 1.5
        drivers.append("High internal mobility browsing")

    cliff_days = emp_row.get("days_to_equity_cliff")
    try:
        cliff_days = float(cliff_days)
        if cliff_days and cliff_days <= 60:
            score += 1.5
            drivers.append("Near equity cliff")
    except (TypeError, ValueError):
        pass

    if str(emp_row.get("performance_rating_bucket", "")) == "Below":
        score += 1.25
        drivers.append("Performance below target")

    if str(emp_row.get("comp_band_position", "")).lower() == "low":
        score += 0.75
        drivers.append("Low comp band position")

    if score >= 4.5:
        risk_level = "High"
    elif score >= 2.5:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return {
        "risk_level": risk_level,
        "risk_score": round(score, 2),
        "drivers": drivers or ["No acute risk drivers detected"],
    }


def agent_a_case_file(emp_row):
    risk = _attrition_risk(emp_row)
    interests = _safe_split(emp_row.get("interests", ""))
    return {
        "Employee ID": emp_row["employeeId"],
        "Name": emp_row["name"],
        "Role Family": emp_row["role_family"],
        "Level": emp_row["level"],
        "Location": emp_row["location"],
        "Tenure (months)": emp_row["tenure_months"],
        "Manager Scope": emp_row.get("manager_scope", ""),
        "Performance": emp_row.get("performance_rating_bucket", ""),
        "Comp Band Position": emp_row.get("comp_band_position", ""),
        "Equity Cliff (days)": emp_row.get("days_to_equity_cliff", ""),
        "Training Recently": emp_row.get("training_recent", ""),
        "Career Goals": emp_row.get("career_goals", ""),
        "Signals": {
            "Internal Views (30d)": emp_row.get("internal_roles_viewed_last_30d", 0),
            "Internal Apps (30d)": emp_row.get("internal_applications_last_30d", 0),
            "External Offer": _boolean_flag(emp_row.get("external_offer_present", False)),
            "Career Portal Activity": emp_row.get("career_portal_activity_summary", ""),
        },
        "Skills": interests,
        "Notes": emp_row.get("notes", ""),
        "Risk": risk,
    }


def agent_b_role_match(case_file):
    owned = set(case_file.get("Skills", []))
    matches = []
    for _, role in ROLE_CATALOG.iterrows():
        required = set(_safe_split(role.get("required_skills", "")))
        overlap = len(required & owned)
        score = overlap / max(len(required), 1)
        matches.append({
            "Role": role["role_name"],
            "Job Family": role["job_family"],
            "Fit Score": round(score, 2),
            "Missing Skills": sorted(required - owned),
            "AI Adjacency": role.get("ai_adjacency", ""),
        })
    return sorted(matches, key=lambda x: x["Fit Score"], reverse=True)[:3]


def agent_c_retention(case_file, role_matches):
    risk = case_file["Risk"]
    risk_level = risk["risk_level"]
    base_prob = 0.15 + (0.1 if risk_level == "Medium" else 0.22 if risk_level == "High" else 0)
    action_delta = 0.08 if risk_level == "High" else 0.05
    scenarios = {
        "Baseline attrition prob": f"{round(base_prob * 100, 1)}%",
        "After action": f"{round(max(base_prob - action_delta, 0.03) * 100, 1)}%",
    }
    interventions = [
        "Targeted upskilling on missing skills for top match",
        "Internal mobility conversation with manager",
        "Retention offer timed with equity cliff" if risk_level != "Low" else "Career milestone recognition",
    ]
    return {
        "Risk Level": risk_level,
        "Drivers": risk["drivers"],
        "Next Best Action": interventions[0],
        "Interventions": interventions,
        "Scenarios": scenarios,
    }


def agent_d_coaching(emp_row, role_matches):
    top_match = role_matches[0]
    comp_base = emp_row.get("comp_base_usd", "")
    skill_plan = top_match["Missing Skills"] or ["Deepen existing strengths"]
    return {
        "Recommended Path": top_match["Role"],
        "Career Steps": [
            f"Short-term: pick up {skill_plan[0]} via project or course" if skill_plan else "Broaden scope in current role",
            "Mid-term: shadow current team doing the target role",
            "Prep: assemble success stories aligned to role requirements",
        ],
        "Skill Plan": skill_plan,
        "Offer Compare": {
            "Internal base": comp_base,
            "Equity cliff (days)": emp_row.get("days_to_equity_cliff", ""),
        },
        "Interview Prep": [
            "Review recent impact with metrics",
            "Map stories to required skills",
            "Prepare stakeholder management examples",
        ],
    }

# ---- Main ----
st.title("TalentLoop – Agentic Career Intelligence")
st.caption("Multi-agent system for internal mobility, retention, and employee coaching")

emp = EMPLOYEE_DATA[EMPLOYEE_DATA["employeeId"].astype(str) == employee_id]

if emp.empty:
    st.error("Employee not found")
else:
    emp_row = emp.iloc[0]
    case_file = agent_a_case_file(emp_row)
    role_matches = agent_b_role_match(case_file)
    retention = agent_c_retention(case_file, role_matches)
    coaching = agent_d_coaching(emp_row, role_matches)

    tabs = st.tabs([
        "🧩 Agent A – Case File",
        "🎯 Agent B – Role Matching",
        "⚠️ Agent C – Retention Intelligence",
        "🚀 Agent D – Coaching"
    ])

    with tabs[0]:
        st.subheader("Agent A — Data Synthesis & Case File")
        st.json(case_file)

    with tabs[1]:
        st.subheader("Agent B — Skill-to-Role Matching")
        st.caption("Top internal matches ranked by skill overlap")
        st.table(pd.DataFrame(role_matches))

    with tabs[2]:
        st.subheader("Agent C — Retention Reasoning")
        st.metric("Risk Level", retention["Risk Level"])
        st.write("**Drivers:**", ", ".join(retention["Drivers"]))
        st.write("**Next Best Action:**", retention["Next Best Action"])
        st.write("**Interventions:**")
        for item in retention["Interventions"]:
            st.write("-", item)
        st.write("**Simulated Scenarios:**", retention["Scenarios"])

    with tabs[3]:
        st.subheader("Agent D — Coaching & Offer Evaluation")
        st.success(f"Recommended Path: {coaching['Recommended Path']}")
        st.write("**Skill Plan:**", coaching["Skill Plan"])
        st.write("**Career Steps:**")
        for step in coaching["Career Steps"]:
            st.write("-", step)
        st.write("**Offer Compare:**", coaching["Offer Compare"])
        st.write("**Interview Prep:**")
        for step in coaching["Interview Prep"]:
            st.write("-", step)