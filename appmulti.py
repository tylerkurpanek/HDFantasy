import streamlit as st
import pandas as pd
from fantasyutils import (
    get_league_id_from_name,
    compare_rosters,
    get_starting_roster,
    set_lineup,
    best_available,
    players_per_game
)

st.title("Fantasy Football Lineup Optimizer")

# Input: NFL week
week_input = st.text_input("Enter NFL week number", "")

# Dynamic multi-platform input
platform_blocks = []

with st.form("platform_form"):
    add_platform = st.checkbox("Add a platform", value=True)
    i = 0
    while add_platform:
        st.markdown(f"### Platform #{i+1}")
        platform = st.selectbox(f"Select league platform #{i+1}:", ["Sleeper", "ESPN (coming soon)"], key=f"platform_{i}")
        username = st.text_input(f"Enter your username for {platform}:", key=f"username_{i}")
        league_names = st.text_area(f"Enter your league names for {platform} (one per line):", key=f"leagues_{i}")
        platform_blocks.append({"platform": platform, "username": username, "leagues": league_names})
        add_platform = st.checkbox("Add another platform", key=f"add_platform_{i}")
        i += 1

    submitted = st.form_submit_button("Run Lineup Optimization")

if submitted:
    # Parse week input safely
    week = None
    if week_input.strip():
        try:
            week = int(week_input)
            st.info(f"Using specified NFL week: {week}")
        except ValueError:
            st.warning("Invalid week number — using auto-detected current week instead.")

    for block in platform_blocks:
        platform = block["platform"].strip().lower()
        username = block["username"]
        league_names = block["leagues"]

        if not username or not league_names:
            st.warning(f"Skipping platform {platform} due to missing username or leagues.")
            continue

        league_list = [name.strip() for name in league_names.split("\n") if name.strip()]
        st.write(f"Processing platform: {platform.title()} with leagues: {', '.join(league_list)}")

        if platform == "sleeper":
            league_ids = []
            for name in league_list:
                try:
                    league_id = get_league_id_from_name(username, name)
                    league_ids.append((name, league_id))
                    st.success(f"Found League: {name}")
                except Exception as e:
                    st.error(f"Could not find '{name}': {e}")

            for league_name, league_id in league_ids:
                st.header(f"🏆 {league_name}")
                try:
                    actual = get_starting_roster(league_id, username, week)
                    ideal = set_lineup(league_id, username)

                    only_in_actual, only_in_ideal = compare_rosters(actual, ideal)
                    st.subheader("Lineup Comparison")
                    st.write("**Bench these players:**", only_in_actual)
                    st.write("**Start these players:**", only_in_ideal)

                    st.subheader("Optimal Starting Lineup")
                    if isinstance(ideal, list):
                        st.table({"Starting Players": ideal})
                    else:
                        st.write(ideal)

                    st.subheader("Best Available Players")
                    try:
                        best = best_available(league_id, username)
                        st.write(best)
                    except Exception as e:
                        st.warning(f"Could not fetch best available players: {e}")
                except Exception as e:
                    st.error(f"Error processing {league_name}: {e}")

            st.subheader("Players per Game Summary")
            try:
                st.dataframe(players_per_game([lid for _, lid in league_ids], username, week=week))
            except Exception as e:
                st.warning(f"Could not load players per game: {e}")

        else:
            st.info(f"⚙️ {platform.title()} support coming soon! Please select 'Sleeper' for now.")
