import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

ZOMATO_RED = "#F32C3C"

RATING_COLOR_MAP = {
    "Dark Green": "#006400",
    "Green": "#2E8B57",
    "Yellow": "#FFD700",
    "Orange": "#FFA500",
    "Red": "#DC143C",
    "White": "#D3D3D3",
}

st.set_page_config(
    page_title="Zomato Restaurant Data Analysis",
    page_icon="🍽️",
    layout="wide",
)


@st.cache_data
def load_data() -> pd.DataFrame:
    utf8_path = "data/zomato_utf8.csv"
    raw_path = "data/zomato.csv"

    try:
        df = pd.read_csv(utf8_path, encoding="utf-8")
    except FileNotFoundError:
        df = pd.read_csv(raw_path, encoding="cp775")

    df["Cuisines_clean"] = df["Cuisines"].fillna("Unknown")
    df["Price range"] = pd.to_numeric(df["Price range"], errors="coerce")
    df["Aggregate rating"] = pd.to_numeric(df["Aggregate rating"], errors="coerce").fillna(0.0)
    df["Votes"] = pd.to_numeric(df["Votes"], errors="coerce").fillna(0).astype(int)
    df["Average Cost for two"] = pd.to_numeric(df["Average Cost for two"], errors="coerce").fillna(0)
    return df


def explode_cuisines(df: pd.DataFrame) -> pd.Series:
    s = (
        df["Cuisines"]
        .dropna()
        .str.split(",")
        .explode()
        .str.strip()
    )
    return s[s != ""]


df = load_data()

# --- Sidebar Filters ---
st.sidebar.title("Filters")

cities = sorted(df["City"].dropna().unique().tolist())
selected_cities = st.sidebar.multiselect("City", options=cities, default=[])

price_ranges = sorted(df["Price range"].dropna().unique().tolist())
selected_prices = st.sidebar.multiselect(
    "Price range",
    options=price_ranges,
    default=price_ranges,
)

rating_texts = sorted(df["Rating text"].dropna().unique().tolist())
selected_rating_texts = st.sidebar.multiselect(
    "Rating text",
    options=rating_texts,
    default=rating_texts,
)

exclude_unrated = st.sidebar.checkbox("Exclude unrated (Aggregate rating = 0)", value=False)

min_votes = st.sidebar.slider(
    "Minimum votes",
    min_value=0,
    max_value=int(df["Votes"].max()) if len(df) else 1000,
    value=0,
    step=50,
)

cuisine_search = st.sidebar.text_input("Cuisine contains", placeholder="e.g. North Indian, Cafe")

filtered = df.copy()
if selected_cities:
    filtered = filtered[filtered["City"].isin(selected_cities)]
if selected_prices:
    filtered = filtered[filtered["Price range"].isin(selected_prices)]
if selected_rating_texts:
    filtered = filtered[filtered["Rating text"].isin(selected_rating_texts)]
if exclude_unrated:
    filtered = filtered[filtered["Aggregate rating"] > 0]
if min_votes > 0:
    filtered = filtered[filtered["Votes"] >= min_votes]
if cuisine_search.strip():
    filtered = filtered[
        filtered["Cuisines_clean"].str.contains(cuisine_search.strip(), case=False, na=False)
    ]

# --- Header ---
st.title("Zomato Restaurant Data Analysis")
st.caption(
    "Distribution, cuisines, pricing vs. ratings, engagement (votes), and value-for-money picks."
)

# --- KPI Row ---
rated = filtered[filtered["Aggregate rating"] > 0]
avg_rating = rated["Aggregate rating"].mean() if len(rated) else 0.0
total_votes = int(filtered["Votes"].sum())
median_cost = filtered["Average Cost for two"].median() if len(filtered) else 0.0
top_currency = (
    filtered["Currency"].mode().iloc[0]
    if "Currency" in filtered.columns and not filtered["Currency"].mode().empty
    else ""
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Restaurants", f"{len(filtered):,}")
k2.metric("Avg Rating (rated)", f"{avg_rating:.2f}")
k3.metric("Total Votes", f"{total_votes:,}")
k4.metric("Median Cost for Two", f"{median_cost:,.0f} {top_currency}".strip())

if filtered.empty:
    st.warning("No restaurants match the current filters.")
    st.stop()

# --- Tabs ---
tab_dist, tab_cuisine, tab_price, tab_votes, tab_vfm, tab_map = st.tabs(
    [
        "Distribution",
        "Cuisines",
        "Price & Rating",
        "Votes & Engagement",
        "Value for Money",
        "Map & Data",
    ]
)

with tab_dist:
    city_counts = (
        filtered.groupby("City", as_index=False)
        .size()
        .rename(columns={"size": "total_restaurants"})
        .sort_values("total_restaurants", ascending=False)
        .head(10)
    )
    fig_city = px.bar(
        city_counts.sort_values("total_restaurants", ascending=True),
        x="total_restaurants",
        y="City",
        orientation="h",
        title="Top 10 Cities by Number of Restaurants",
        labels={"total_restaurants": "Number of Restaurants", "City": "City"},
        color_discrete_sequence=[ZOMATO_RED],
    )
    st.plotly_chart(fig_city, use_container_width=True)

    color_counts = (
        filtered.groupby(["Rating color", "Rating text"], as_index=False)
        .size()
        .rename(columns={"size": "total_restaurants"})
        .sort_values("total_restaurants", ascending=False)
    )
    fig_color = px.bar(
        color_counts,
        x="Rating color",
        y="total_restaurants",
        color="Rating color",
        color_discrete_map=RATING_COLOR_MAP,
        hover_data=["Rating text"],
        title="Restaurant Distribution by Rating Colour",
        labels={"total_restaurants": "Number of Restaurants", "Rating color": "Rating Colour"},
    )
    fig_color.update_layout(showlegend=False)
    st.plotly_chart(fig_color, use_container_width=True)

with tab_cuisine:
    cuisines = explode_cuisines(filtered)
    top_n = st.slider("Top N cuisines", min_value=5, max_value=25, value=10, key="top_cuisines")
    cuisine_df = (
        cuisines.value_counts()
        .head(top_n)
        .reset_index()
    )
    cuisine_df.columns = ["cuisine", "total_restaurants"]

    fig_cuis = px.bar(
        cuisine_df.sort_values("total_restaurants", ascending=True),
        x="total_restaurants",
        y="cuisine",
        orientation="h",
        title=f"Top {top_n} Most Popular Cuisines",
        labels={"total_restaurants": "Number of Restaurants", "cuisine": "Cuisine"},
        color_discrete_sequence=[ZOMATO_RED],
    )
    st.plotly_chart(fig_cuis, use_container_width=True)

with tab_price:
    col_a, col_b = st.columns(2)

    with col_a:
        pr = (
            rated.groupby("Price range", as_index=False)
            .agg(
                total_restaurants=("Restaurant ID", "count"),
                average_rating=("Aggregate rating", "mean"),
            )
            .sort_values("Price range")
        )
        pr["average_rating"] = pr["average_rating"].round(2)
        fig_pr = px.bar(
            pr,
            x="Price range",
            y="average_rating",
            text="average_rating",
            hover_data=["total_restaurants"],
            title="Average Rating by Price Range (Rated)",
            color_discrete_sequence=[ZOMATO_RED],
        )
        fig_pr.update_traces(textposition="outside")
        st.plotly_chart(fig_pr, use_container_width=True)

    with col_b:
        hr = (
            filtered.assign(
                is_high=filtered["Rating color"].isin(["Green", "Dark Green"]).astype(int)
            )
            .groupby("Price range", as_index=False)
            .agg(
                total_restaurants=("Restaurant ID", "count"),
                highly_rated_restaurants=("is_high", "sum"),
            )
            .sort_values("Price range")
        )
        hr["high_rating_percentage"] = (
            100.0 * hr["highly_rated_restaurants"] / hr["total_restaurants"]
        ).round(2)
        fig_hr = px.bar(
            hr,
            x="Price range",
            y="high_rating_percentage",
            text="high_rating_percentage",
            hover_data=["total_restaurants", "highly_rated_restaurants"],
            title="Green / Dark Green Share (%) by Price Range",
            color_discrete_sequence=["#2E8B57"],
        )
        fig_hr.update_traces(textposition="outside")
        st.plotly_chart(fig_hr, use_container_width=True)

with tab_votes:
    vote_bins = [-1, 100, 500, 1000, np.inf]
    vote_labels = ["1-100 Votes", "101-500 Votes", "501-1000 Votes", "Above 1000 Votes"]

    vb_df = rated[rated["Votes"] > 0].copy()
    vb_df["vote_category"] = pd.cut(vb_df["Votes"], bins=vote_bins, labels=vote_labels)

    vb_summary = (
        vb_df.groupby("vote_category", observed=False, as_index=False)
        .agg(
            total_restaurants=("Restaurant ID", "count"),
            average_rating=("Aggregate rating", "mean"),
        )
    )
    vb_summary["average_rating"] = vb_summary["average_rating"].round(2)

    fig_vb = px.bar(
        vb_summary,
        x="vote_category",
        y="average_rating",
        text="average_rating",
        hover_data=["total_restaurants"],
        title="Average Rating by Vote Bucket",
        color_discrete_sequence=[ZOMATO_RED],
    )
    fig_vb.update_traces(textposition="outside")
    st.plotly_chart(fig_vb, use_container_width=True)

    top_voted = filtered.sort_values("Votes", ascending=False).head(10)
    fig_tv = px.bar(
        top_voted.sort_values("Votes", ascending=True),
        x="Votes",
        y="Restaurant Name",
        orientation="h",
        hover_data=["City", "Aggregate rating"],
        title="Top 10 Restaurants by Customer Votes",
        color_discrete_sequence=[ZOMATO_RED],
    )
    st.plotly_chart(fig_tv, use_container_width=True)

with tab_vfm:
    st.subheader("Good Ratings at Affordable Price Ranges")
    c1, c2 = st.columns(2)
    max_price_range = c1.selectbox("Max Price range", options=price_ranges, index=0)
    min_rating = c2.slider("Min Aggregate rating", min_value=3.0, max_value=5.0, value=4.3, step=0.1)

    vfm = (
        filtered[
            (filtered["Price range"] <= max_price_range)
            & (filtered["Aggregate rating"] >= min_rating)
        ]
        .sort_values(["Aggregate rating", "Votes"], ascending=[False, False])
        [[
            "Restaurant Name",
            "City",
            "Locality",
            "Cuisines_clean",
            "Price range",
            "Average Cost for two",
            "Aggregate rating",
            "Votes",
        ]]
        .rename(columns={"Cuisines_clean": "Cuisines"})
    )
    st.dataframe(vfm.head(50), use_container_width=True, hide_index=True)

with tab_map:
    map_df = filtered.dropna(subset=["Latitude", "Longitude"]).copy()
    if not map_df.empty:
        st.map(map_df[["Latitude", "Longitude"]].rename(columns={"Latitude": "lat", "Longitude": "lon"}))

    st.dataframe(filtered, use_container_width=True, hide_index=True)
    st.download_button(
        "Download filtered CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="zomato_filtered.csv",
        mime="text/csv",
    )