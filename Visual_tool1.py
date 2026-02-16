#!/usr/bin/env python
# coding: utf-8

# In[ ]:


import streamlit as st
import pandas as pd
import numpy as np
import requests
from bs4 import BeautifulSoup
import urllib.parse

# --- Constants & Configuration ---
IDCG_CONSTANT = 2.94845912
RATING_MAP = {4: 1.0, 3: -0.75, 2: -0.875, 1: -0.875}

st.set_page_config(page_title="Search Query Visualizer", layout="wide")

# --- Helper Functions ---

def calculate_ndcg(group):
    """Calculates NDCG@5 for a specific query group."""
    # Ensure we only take top 5 based on position
    top_5 = group.sort_values('position').head(5)

    dcg = 0
    for idx, row in top_5.iterrows():
        score = RATING_MAP.get(row['rating_score'], 0)
        # Formula: Score / log2(pos + 2)
        discounted_score = score / np.log2(row['position'] + 2)
        dcg += discounted_score

    return dcg / IDCG_CONSTANT

def get_google_shopping_results(query):
    """Fetches top 5 results from Google Shopping via BeautifulSoup."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    url = f"https://www.google.com/search?q={urllib.parse.quote(query)}&tbm=shop"

    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")

        results = []
        # Google Shopping CSS classes change often; these are common selectors
        items = soup.select('.sh-dgr__grid-result')[:5] 

        for item in items:
            title = item.select_one('h3').text if item.select_one('h3') else "No Title"
            img = item.select_one('img')['src'] if item.select_one('img') else ""
            results.append({"title": title, "image": img})
        return results
    except Exception as e:
        return []

def parse_sunlight_link(query_str):
    """Converts metadata (param1=x, param2=y) into a URL query string."""
    try:
        # Example logic: extract content inside brackets and convert to params
        if "(" in query_str and ")" in query_str:
            params_part = query_str[query_str.find("(")+1:query_str.find(")")]
            return f"https://internal-search-service.com/search?{params_part.replace(', ', '&')}"
        return "https://internal-search-service.com/search?q=" + urllib.parse.quote(query_str)
    except:
        return "#"

# --- Main App ---

st.title("🔍 Search Query Visualizer")

uploaded_file = st.file_uploader("Upload Search Performance Excel", type=["xlsx"])

if uploaded_file:
    df = pd.read_excel(uploaded_file)

    # Pre-calculation
    with st.spinner("Calculating NDCG scores..."):
        query_scores = df.groupby('Query').apply(calculate_ndcg).reset_index()
        query_scores.columns = ['Query', 'ndcg']

        # Merge back to main DF
        df = df.merge(query_scores, on='Query')

    # --- Sidebar Filtering ---
    st.sidebar.header("Filters")
    score_range = st.sidebar.selectbox(
        "NDCG Score Bucket",
        ['All', '-1.0 to -0.5', '-0.5 to 0.0', '0.0 to 0.5', '0.5 to 1.0']
    )

    # Filter Query List based on bucket
    filtered_queries = query_scores.copy()
    if score_range != 'All':
        low, high = map(float, score_range.split(' to '))
        filtered_queries = filtered_queries[(filtered_queries['ndcg'] >= low) & (filtered_queries['ndcg'] < high)]

    # Selectbox options with labels
    query_options = {f"{row['Query']} (NDCG: {row['ndcg']:.2f})": row['Query'] for _, row in filtered_queries.iterrows()}
    selected_label = st.selectbox("Select a Query to Analyze", options=list(query_options.keys()))
    selected_query = query_options[selected_label]

    current_ndcg = query_scores[query_scores['Query'] == selected_query]['ndcg'].values[0]

    # --- Header Information ---
    st.markdown(f"<h1 style='text-align: center;'>{selected_query}</h1>", unsafe_allow_html=True)
    st.markdown(f"<h3 style='text-align: center; color: gray;'>NDCG@5 Score: {current_ndcg:.4f}</h3>", unsafe_allow_html=True)

    col_link1, col_link2 = st.columns(2)
    with col_link1:
        sun_link = parse_sunlight_link(selected_query)
        st.link_button("🔗 View Sunlight Metadata", sun_link, use_container_width=True)
    with col_link2:
        google_url = f"https://www.google.com/search?q={urllib.parse.quote(selected_query)}&tbm=shop"
        st.link_button("🛍️ Open Google Shopping Results", google_url, use_container_width=True)

    st.divider()

    # --- Internal Results Grid ---
    st.subheader("Internal Search Results (Top 5)")
    internal_results = df[df['Query'] == selected_query].sort_values('position').head(5)

    cols = st.columns(5)
    for i, (_, row) in enumerate(internal_results.iterrows()):
        with cols[i]:
            st.image(row['image_url'], use_container_width=True)
            st.markdown(f"**[{row['product_title']}]({row['item_url']})**")
            st.caption(f"Source: {row['Source']}")
            st.write(f"Rating: {row['rating_score']}")

    st.divider()

    # --- Google Crawler Results ---
    st.subheader("Google Shopping Comparison")
    if st.button("Fetch Google Comparison"):
        google_data = get_google_shopping_results(selected_query)
        if google_data:
            g_cols = st.columns(5)
            for i, item in enumerate(google_data):
                with g_cols[i]:
                    if item['image']:
                        st.image(item['image'], use_container_width=True)
                    st.write(item['title'])
        else:
            st.warning("Could not fetch results from Google. They may be blocking the request.")

else:
    st.info("Please upload an Excel file to begin.")

