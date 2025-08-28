
import streamlit as st
import pandas as pd
from rapidfuzz import process, fuzz

# --- Streamlit config ---
st.set_page_config(page_title="☀️ Solar Radiation Assistant", layout="wide")
st.title("☀️ Solar Radiation Assistant")

# --- Load live data from Google Sheet ---
CSV_URL = "https://docs.google.com/spreadsheets/d/1c9KXkSn11nwJ5NgR7j42peUYvtweCfuPz-dSrPD-U9E/export?format=csv"
df = pd.read_csv(CSV_URL)

# --- Optional live data preview ---
if st.checkbox("📊 Show Live Data Preview"):
    st.subheader("📊 Live Data Preview")
    st.dataframe(df.head(50).reset_index(drop=True))

# --- Query input ---
query = st.text_input("Ask a question (e.g., 'GHI of Asgaon', 'Radiation profile of Sakoli', 'Top 5 GHI in Bhandara')")

if query:
    query_lower = query.lower()
    result = None

    # --- Determine columns to display ---
    col_list = []
    if "radiation profile of" in query_lower:
        col_list = ["Metonorm 8.2 GHI", "SolarGIS GHI", "Albedo"]
    elif "ghi" in query_lower:
        col_list = ["Metonorm 8.2 GHI", "SolarGIS GHI"]
    elif "albedo" in query_lower:
        col_list = ["Albedo"]

    # --- Detect state/district filter from query ---
    state_filter = None
    if "State" in df.columns:
        for state in df['State'].dropna().unique():
            if state.lower() in query_lower:
                state_filter = state
                break

    district_filter = None
    if "Dist." in df.columns:
        for dist in df['Dist.'].dropna().unique():
            if dist.lower() in query_lower:
                district_filter = dist
                break

    # --- Filter df by state/district ---
    filtered_df = df.copy()
    if state_filter:
        filtered_df = filtered_df[filtered_df['State'] == state_filter]
    if district_filter:
        filtered_df = filtered_df[filtered_df['Dist.'] == district_filter]

    # --- Detect location if present ---
    location_col = "Name of Substation" if "Name of Substation" in df.columns else None

    # --- Improved fuzzy location matching ---
    def match_location(place):
        place_lower = place.lower()
        candidates = [x for x in filtered_df[location_col].dropna().astype(str) if x.lower().startswith(place_lower[0])]
        if not candidates:
            candidates = filtered_df[location_col].dropna().astype(str).tolist()
        best_match = process.extractOne(place, candidates, scorer=fuzz.WRatio)
        if best_match and best_match[1] >= 75:
            return best_match[0]
        return None

    # --- Helper: build display columns (always include Name, State, District) ---
    def get_display_columns():
        cols = []
        if location_col:
            cols.append(location_col)
        if "State" in df.columns:
            cols.append("State")
        if "Dist." in df.columns:
            cols.append("Dist.")
        cols += col_list
        return cols

    # --- Single location queries ---
    if location_col and ("of" in query_lower or "radiation profile" in query_lower):
        place = query_lower.split("of")[-1].strip()
        match_name = match_location(place)
        if match_name:
            subset = filtered_df[filtered_df[location_col].str.lower() == match_name.lower()]
            if not subset.empty:
                result = subset[get_display_columns()]
                st.info(f"Did you mean: **{match_name}**? (Match score ≥ 75)")

    # --- Compare two or more locations ---
    if result is None and "compare" in query_lower and location_col:
        places = query_lower.split("compare")[-1].replace("and", ",").split(",")
        places = [p.strip() for p in places if p.strip()]
        matches = []
        for p in places:
            match_name = match_location(p)
            if match_name:
                subset = filtered_df[filtered_df[location_col].str.lower() == match_name.lower()]
                if not subset.empty:
                    matches.append(subset[get_display_columns()])
        if matches:
            result = pd.concat(matches)

    # --- Top / Lowest N queries ---
    if result is None and col_list:
        n = 5
        for word in query_lower.split():
            if word.isdigit():
                n = int(word)
        if "top" in query_lower or "highest" in query_lower or "max" in query_lower:
            result = filtered_df.sort_values(by=col_list[0], ascending=False).head(n)[get_display_columns()]
        elif "lowest" in query_lower or "min" in query_lower:
            result = filtered_df.sort_values(by=col_list[0], ascending=True).head(n)[get_display_columns()]

    # --- Max / Min queries ---
    if result is None and col_list:
        if "max" in query_lower:
            idx = filtered_df[col_list[0]].idxmax()
            result = filtered_df.loc[[idx], get_display_columns()]
        elif "min" in query_lower:
            idx = filtered_df[col_list[0]].idxmin()
            result = filtered_df.loc[[idx], get_display_columns()]

    # --- Average queries by State or District ---
    if result is None and "average" in query_lower:
        group_col = None
        if "state" in query_lower and "State" in df.columns:
            group_col = "State"
        elif "dist" in query_lower and "Dist." in df.columns:
            group_col = "Dist."
        if group_col:
            result = filtered_df.groupby(group_col)[col_list].mean().reset_index()
            if location_col in df.columns:
                result.insert(0, location_col, "")
        else:
            avg_data = {f"Average {c}": [filtered_df[c].mean()] for c in col_list}
            if "State" in df.columns:
                avg_data["State"] = [""]
            if "Dist." in df.columns:
                avg_data["Dist."] = [""]
            if location_col:
                avg_data[location_col] = [""]
            result = pd.DataFrame(avg_data)

    # --- Show result ---
    if result is not None and not result.empty:
        st.subheader("🔎 Query Result")
        st.dataframe(result.reset_index(drop=True))
    else:
        st.warning("⚠️ Sorry, this query is not recognized or data not found.")


