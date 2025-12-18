import streamlit as st
import pandas as pd
import requests
from fantasyutils import (
    get_league_id_from_name,
    compare_rosters,
    get_starting_roster,
    set_lineup,
    players_per_game,
    best_available_with_my_roster,
    normalize_name,
    getqbktcvalues,
    getrbktcvalues,
    getwrktcvalues,
    gettektcvalues,
    attach_ktc_rankings,
    get_projection_csv
)

betproj = get_projection_csv()

player_cache = requests.get("https://api.sleeper.app/v1/players/nfl").json()

st.title("Fantasy Football Lineup Optimizer")


with st.container():
    st.subheader("NFL Week Selection")
    week_input = st.text_input("Enter NFL week number", "")

# General inputs
league_type = st.selectbox("Select your league platform:", ["Sleeper", "ESPN (coming soon)"])
username = st.text_input("Enter your username:")
league_names = st.text_area("Enter your league names (one per line):")


if st.button("Run Lineup Optimization"):
    if not username or not league_names:
        st.warning("Please enter both your username and at least one league name.")
    else:
        # Only run the code if platform is Sleeper
        if league_type.strip().lower() == "sleeper":
            league_list = [name.strip() for name in league_names.split("\n") if name.strip()]
            st.write("Fetching leagues... ")

            league_ids = []
            for name in league_list:
                try:
                    league_id = get_league_id_from_name(username, name)
                    league_ids.append((name, league_id))
                    st.success(f"Found League: {name}")
                except Exception as e:
                    st.error(f" Could not find '{name}': {e}")

            # Parse week input safely
            week = None
            if week_input.strip():
                try:
                    week = int(week_input)
                    st.info(f"Using specified NFL week: {week}")
                except ValueError:
                    st.warning("Invalid week number — using auto-detected current week instead.")

            if league_ids:
                st.write("Processing your teams...")

                for league_name, league_id in league_ids:
                    st.header(f"🏆 {league_name}")

                    try:
                        # Get actual and optimal lineups
                        actual = get_starting_roster(league_id, username,week,player_cache)
                        ideal = set_lineup(league_id, username,player_cache)

                        # Compare rosters
                        st.subheader("Lineup Comparison")
                        only_in_actual, only_in_ideal = compare_rosters(actual, ideal)
                        st.write("**Bench these players:**", only_in_actual)
                        st.write("**Start these players:**", only_in_ideal)

                        # Full starting lineup
                        st.subheader("Optimal Starting Lineup")
                        if isinstance(ideal, list):
                            st.table({"Starting Players": ideal})
                        else:
                            st.write(ideal)

                        st.subheader("Best Available Players")

                        try:
                            tempbest = best_available_with_my_roster(league_id, username, week,player_cache)
                            best = attach_ktc_rankings(tempbest, getqbktcvalues(), getrbktcvalues(), getwrktcvalues(), gettektcvalues(), normalize_name,betproj)
                            if isinstance(best, list) and len(best) == 4:
                                position_labels = ["Quarterbacks (QB)", "Running Backs (RB)", "Wide Receivers (WR)", "Tight Ends (TE)"]
                                for pos_label, players in zip(position_labels, best):
                                    st.markdown(f"**{pos_label}**")
                                    
                                    if players:
                                        # Convert to DataFrame
                                        df = pd.DataFrame(players)

                                        df = df.rename(columns={
                                            "player_name": "Player",
                                            "percentile": "Percentile",
                                            "mine": "My Player",
                                            "ktc_rank": "KTC Rank"
                                        })

                                        df_original = df.copy()

                                        df_display = df.drop(columns=["My Player"])

                                        def highlight_mine_display(row):
                                            is_mine = df_original.loc[row.name, "My Player"]
                                            return ["background-color: darkgreen" if is_mine else "" for _ in row]

                                        styled_df = df_display.style.apply(highlight_mine_display, axis=1)

                                        st.dataframe(styled_df)
                                    else:
                                        st.write(players)
                                        
                            elif hasattr(best, "head"):
                                st.dataframe(best)
                            else:
                                st.write(best)
                                
                        except Exception as e:
                            st.warning(f"Could not fetch best available players: {e}")

                    except Exception as e:
                        st.error(f"Error processing {league_name}: {e}")

                # Summary section
                st.write("---")
                try:
                    st.subheader("Players per Game Summary")
                    st.dataframe(players_per_game([lid for _, lid in league_ids], username, week=week, player_cache=player_cache))
                except Exception as e:
                    st.warning(f"Could not load players per game: {e}")

        else:
            st.info("⚙️ ESPN support coming soon! Please select 'Sleeper' for now.")
