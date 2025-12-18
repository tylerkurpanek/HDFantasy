import requests
import pandas as pd
from datetime import datetime
import json
import re
import nfl_data_py as nfl
import numpy as np


_user_cache = {}

def get_user_id(username):
    """
    Returns the Sleeper user_id for a given username.
    Caches results to avoid repeated API calls.
    """
    if username in _user_cache:
        return _user_cache[username]

    url = f"https://api.sleeper.app/v1/user/{username}"
    response = requests.get(url).json()

    if "user_id" not in response:
        raise ValueError(f"Could not find user '{username}' on Sleeper.")

    user_id = response["user_id"]
    
    # Save to cache
    _user_cache[username] = user_id
    return user_id

def get_roster(league_id, username, player_cache):
    SLEEPER_USER_ID = get_user_id(username)

    # Get all league rosters
    rosters_url = f"https://api.sleeper.app/v1/league/{league_id}/rosters"
    rosters = requests.get(rosters_url).json()

    # Get your roster
    my_roster = []
    for team in rosters:
        if team['owner_id'] == SLEEPER_USER_ID:
            my_roster = team['players']
            break

    # Convert to DataFrame
    roster_df = pd.DataFrame([{
        "sleeper_id": pid,
        "player_name": player_cache[pid]['full_name'],
        "position": player_cache[pid]['position']
    } for pid in my_roster])

    return roster_df  

def get_starting_roster(league_id, username, week,player_cache):
    # Get user ID
    SLEEPER_USER_ID = get_user_id(username)

    # Get all league rosters
    rosters_url = f"https://api.sleeper.app/v1/league/{league_id}/rosters"
    rosters = requests.get(rosters_url).json()

    # Map owner_id -> roster_id
    owner_to_roster = {team['owner_id']: team['roster_id'] for team in rosters}

    # Get this user's roster_id
    my_roster_id = owner_to_roster.get(SLEEPER_USER_ID)
    if my_roster_id is None:
        raise ValueError(f"User {username} not found in league {league_id}")

    # Get matchups for the specified week
    matchups_url = f"https://api.sleeper.app/v1/league/{league_id}/matchups/{week}"
    matchups = requests.get(matchups_url).json()

    # Find this user's entry for that week
    my_team = next((m for m in matchups if m['roster_id'] == my_roster_id), None)
    if my_team is None:
        raise ValueError(f"No matchup data found for week {week} for user {username}")

    my_starters = my_team.get('starters', [])

    # Get player metadata
    # Convert to DataFrame
    starter_df = pd.DataFrame([
        {
            "sleeper_id": pid,
            "player_name": player_cache[pid]['full_name'] if pid in player_cache else 'Unknown',
            "position": player_cache[pid].get('position', 'Unknown') if pid in player_cache else 'Unknown'
        }
        for pid in my_starters if pid
    ])

    return starter_df

def get_full_roster(league_id, username, week,player_cache):
    # Get user ID
    SLEEPER_USER_ID = get_user_id(username)

    # Get all league rosters
    rosters_url = f"https://api.sleeper.app/v1/league/{league_id}/rosters"
    rosters = requests.get(rosters_url).json()

    # Map owner_id -> roster_id
    owner_to_roster = {team['owner_id']: team['roster_id'] for team in rosters}

    # Get this user's roster_id
    my_roster_id = owner_to_roster.get(SLEEPER_USER_ID)
    if my_roster_id is None:
        raise ValueError(f"User {username} not found in league {league_id}")

    # Get matchups for the specified week
    matchups_url = f"https://api.sleeper.app/v1/league/{league_id}/matchups/{week}"
    matchups = requests.get(matchups_url).json()

    # Find this user's entry for that week
    my_team = next((m for m in matchups if m['roster_id'] == my_roster_id), None)
    if my_team is None:
        raise ValueError(f"No matchup data found for week {week} for user {username}")

    my_starters = my_team.get('starters', [])

    # Find the full roster for this user
    my_team_roster = next((team for team in rosters if team['roster_id'] == my_roster_id), None)
    if my_team_roster is None:
        raise ValueError(f"No roster data found for user {username}")

    my_players = my_team_roster.get('players', [])

    # Get player metadata

    # Convert to DataFrame
    roster_df = pd.DataFrame([
        {
            "sleeper_id": pid,
            "player_name": player_cache[pid]['full_name'] if pid in player_cache else 'Unknown',
            "position": player_cache[pid].get('position', 'Unknown') if pid in player_cache else 'Unknown',
            "starter": pid in my_starters
        }
        for pid in my_players if pid
    ])

    return roster_df


def league_lineup_counts(league_id):
    league_settings_url = f"https://api.sleeper.app/v1/league/{league_id}"
    league_settings = requests.get(league_settings_url).json()
    roster_positions = league_settings['roster_positions']
    position_counts = pd.Series(roster_positions).value_counts().reset_index()
    position_counts.columns = ['position', 'starters']
    return position_counts


def get_scoring_settings(league_id):
    league_settings_url = f"https://api.sleeper.app/v1/league/{league_id}"
    league_settings = requests.get(league_settings_url).json()
    scoring_settings = league_settings['scoring_settings']['rec']
    return scoring_settings

def normalize_league_name(name):
    """Lowercase and remove all non-alphanumeric characters (like spaces, punctuation)."""
    return re.sub(r'[^a-z0-9]', '', name.lower())

def get_league_id_from_name(username, league_name):
    """Find a Sleeper league ID by username and league name (not case or space sensitive)."""
    user_id = get_user_id(username)

    # Step 2: Get all leagues for this user for the current season
    season = datetime.now().year
    leagues_url = f"https://api.sleeper.app/v1/user/{user_id}/leagues/nfl/{season}"
    leagues = requests.get(leagues_url).json()

    # Step 3: Normalize both league names
    target = normalize_league_name(league_name)
    
    for league in leagues:
        if normalize_league_name(league["name"]) == target:
            return league["league_id"]
    
    # Step 4: If no exact normalized match, try partial match
    for league in leagues:
        if target in normalize_league_name(league["name"]):
            return league["league_id"]
    
    raise ValueError(f"No league named similar to '{league_name}' found for user '{username}'.")

def get_fantasypros_rankings(league_type, position):
    """Scrape FantasyPros rankings safely, keeping only available columns."""


    if position == "qb":
        url =  f"https://www.fantasypros.com/nfl/rankings/{position}.php"
        html = requests.get(url).text

    else:
        url = f"https://www.fantasypros.com/nfl/rankings/{league_type}{position}.php"
        html = requests.get(url).text


    match = re.search(r"var ecrData = (\{.*?\});", html, re.DOTALL)

    if match:
        ecr_content = match.group(1)  # <-- you need parentheses and the group number
        ecr_data = json.loads(ecr_content)


    player_names = [p["player_name"] for p in ecr_data["players"]]
    return(player_names)

def get_all_rostered_players(league_id,player_cache):
    """
    Fetch all rostered players in a Sleeper league.
    Input: league_id (string)
    Output: DataFrame with columns ['sleeper_id', 'player_name', 'position', 'owner_id']
    """
    # Get all league rosters
    rosters_url = f"https://api.sleeper.app/v1/league/{league_id}/rosters"
    rosters = requests.get(rosters_url).json()


    # Flatten all rostered player IDs with their owner_id
    data = []
    for team in rosters:
        owner_id = team.get('owner_id')
        for pid in team.get('players', []):
            if pid in player_cache:
                player_info = player_cache[pid]
                data.append({
                    "sleeper_id": pid,
                    "player_name": player_info.get('full_name', 'Unknown'),
                    "position": player_info.get('position', 'Unknown'),
                    "owner_id": owner_id
                })

    # Convert to DataFrame and drop duplicates
    all_rostered_df = pd.DataFrame(data).drop_duplicates(subset='sleeper_id')

    return all_rostered_df


def convert_scoring(league_id):
    if get_scoring_settings(league_id) == 0.5:
        league_type = "half-point-ppr-"
    elif get_scoring_settings(league_id) == 1.0:
        league_type = "ppr-"
    else:
        league_type = ""
    return league_type

def getqbktcvalues():
    url = "https://keeptradecut.com/dynasty-rankings/qb-rankings"
    html = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}).text

    pattern = r"var playersArray = (\[.*?\]);"
    match = re.search(pattern, html, re.DOTALL)

    if match:
        players_json = match.group(1)
        players = json.loads(players_json)
        qb_superflex_values = {}

        for player in players:
            if player['position'] == 'QB':   # Only QBs
                qb_superflex_values[player['playerName']] = player['superflexValues']['value']

        return qb_superflex_values

def getrbktcvalues():
    url = "https://keeptradecut.com/dynasty-rankings/rb-rankings"
    html = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}).text

    pattern = r"var playersArray = (\[.*?\]);"
    match = re.search(pattern, html, re.DOTALL)

    if match:
        players_json = match.group(1)
        players = json.loads(players_json)
        rb_superflex_values = {}

        for player in players:
            if player['position'] == 'RB':   # Only QBs
                rb_superflex_values[player['playerName']] = player['superflexValues']['value']

        return rb_superflex_values
    
def getwrktcvalues():
    url = "https://keeptradecut.com/dynasty-rankings/wr-rankings"
    html = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}).text

    pattern = r"var playersArray = (\[.*?\]);"
    match = re.search(pattern, html, re.DOTALL)

    if match:
        players_json = match.group(1)
        players = json.loads(players_json)
        wr_superflex_values = {}

        for player in players:
            if player['position'] == 'WR':   # Only QBs
                wr_superflex_values[player['playerName']] = player['superflexValues']['value']

        return wr_superflex_values
    
def gettektcvalues():
    url = "https://keeptradecut.com/dynasty-rankings/te-rankings"
    html = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}).text

    pattern = r"var playersArray = (\[.*?\]);"
    match = re.search(pattern, html, re.DOTALL)

    if match:
        players_json = match.group(1)
        players = json.loads(players_json)
        te_superflex_values = {}

        for player in players:
            if player['position'] == 'TE':   # Only QBs
                te_superflex_values[player['playerName']] = player['superflexValues']['value']

        return te_superflex_values

def normalize_name(name):
    """Normalize player names for consistent matching."""
    if pd.isna(name):
        return ""
    
    name = name.upper()
    
    # Remove common suffixes like Jr, Sr, II, III, IV
    name = re.sub(r'\b(JR|SR|II|III|IV)\b', '', name)
    
    # Remove punctuation and dots in initials (e.g., A.J. -> AJ)
    name = re.sub(r'\.', '', name)
    name = re.sub(r'[^A-Z\s]', '', name)
    
    # Normalize spacing
    name = re.sub(r'\s+', ' ', name).strip()

    if name == "BAM KNIGHT":
        name = "ZONOVAN KNIGHT" 
    else:
        name 

    if name == "HOLLYWOOD BROWN":
        name = "MARQUISE BROWN" 
    else:
        name 
    return name

def set_lineup(league_id, username,player_cache):
    roster = get_roster(league_id, username,player_cache)
    scoring_settings = get_scoring_settings(league_id)
    lineup_counts = league_lineup_counts(league_id)
    if scoring_settings == 0.5:
        league_type = "half-point-ppr-"
    elif scoring_settings == 1.0:
        league_type = "ppr-"
    else:
        league_type = ""


    qb_amt = 0
    rb_amt = 0
    wr_amt = 0
    te_amt = 0
    flex_amt = 0
    super_flex_amt = 0

    startingroster = []


    

    if "QB" in lineup_counts['position'].values:
        qb_amt = lineup_counts[lineup_counts['position'] == 'QB']['starters'].values[0]

    if "RB" in lineup_counts['position'].values:
        rb_amt = lineup_counts[lineup_counts['position'] == 'RB']['starters'].values[0]

    if "WR" in lineup_counts['position'].values:
        wr_amt = lineup_counts[lineup_counts['position'] == 'WR']['starters'].values[0]

    if "TE" in lineup_counts['position'].values:
        te_amt = lineup_counts[lineup_counts['position'] == 'TE']['starters'].values[0]

    if "FLEX" in lineup_counts['position'].values:
        flex_amt = lineup_counts[lineup_counts['position'] == 'FLEX']['starters'].values[0]

    if "SUPER_FLEX" in lineup_counts['position'].values:
        super_flex_amt = lineup_counts[lineup_counts['position'] == 'SUPER_FLEX']['starters'].values[0]

    qb_df = roster[roster['position'] == 'QB'].copy()
    rb_df = roster[roster['position'] == 'RB'].copy()
    wr_df = roster[roster['position'] == 'WR'].copy()
    te_df = roster[roster['position'] == 'TE'].copy()
    flex_df = roster[roster['position'].isin(['RB', 'WR', 'TE'])].copy()
    super_flex_df = roster[roster['position'].isin(['QB', 'RB', 'WR', 'TE'])].copy()


    def order_roster_by_list(roster_df, ranking_list):
        # Make a copy to avoid SettingWithCopyWarning
        roster_df = roster_df.copy()
    
        # Normalize roster names
        roster_df['normalized_name'] = roster_df['player_name'].apply(normalize_name)
    
        # Normalize ranking list
        normalized_rankings = [normalize_name(p) for p in ranking_list]
    
        # Map normalized names to rank index
        order_map = {p: i + 1 for i, p in enumerate(normalized_rankings)}  # +1 if you want ranks to start at 1
    
        # Assign rank; unranked players get 9999
        roster_df['rank'] = roster_df['normalized_name'].map(order_map).fillna(9999)
    
        # Sort by rank and reset index
        return roster_df.sort_values('rank').reset_index(drop=True)

        


        
    

    qb_ordered = order_roster_by_list(qb_df, get_fantasypros_rankings(league_type, "qb"))
    rb_ordered = order_roster_by_list(rb_df, get_fantasypros_rankings(league_type, "rb"))
    wr_ordered = order_roster_by_list(wr_df, get_fantasypros_rankings(league_type, "wr"))
    te_ordered = order_roster_by_list(te_df, get_fantasypros_rankings(league_type, "te"))
    flex_ordered = order_roster_by_list(flex_df, get_fantasypros_rankings(league_type, "flex"))
    superflex_ordered = order_roster_by_list(super_flex_df, get_fantasypros_rankings(league_type, "superflex"))
    

    


    for qb in range(qb_amt):

        tempplayer = qb_ordered.iloc[0]['player_name']
        superflex_ordered = superflex_ordered[superflex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        startingroster.append(tempplayer)
        qb_ordered = qb_ordered.iloc[1:]

    for rb in range(rb_amt):
        tempplayer = rb_ordered.iloc[0]['player_name']
        superflex_ordered = superflex_ordered[superflex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        flex_ordered = flex_ordered[flex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        startingroster.append(tempplayer)
        rb_ordered = rb_ordered.iloc[1:]

    for wr in range(wr_amt):
        tempplayer = wr_ordered.iloc[0]['player_name']
        superflex_ordered = superflex_ordered[superflex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        flex_ordered = flex_ordered[flex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        startingroster.append(tempplayer)
        wr_ordered = wr_ordered.iloc[1:]


    for te in range(te_amt):
        tempplayer = te_ordered.iloc[0]['player_name']
        superflex_ordered = superflex_ordered[superflex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        flex_ordered = flex_ordered[flex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        startingroster.append(tempplayer)
        te_ordered = te_ordered.iloc[1:]


    for flex in range(flex_amt):
        tempplayer = flex_ordered.iloc[0]['player_name']
        superflex_ordered = superflex_ordered[superflex_ordered['player_name'] != tempplayer].reset_index(drop=True)
        startingroster.append(tempplayer)
        flex_ordered = flex_ordered.iloc[1:]

    for superflex in range(super_flex_amt):
        tempplayer = superflex_ordered.iloc[0]['player_name']
        startingroster.append(tempplayer)
        superflex_ordered = superflex_ordered.iloc[1:]


    return startingroster

def compare_rosters(starters, ideal):
    """
    Compare a DataFrame roster (with a 'player_name' column) to a list of names.
    Returns two lists:
      1. Names only in the DataFrame (not in the list)
      2. Names only in the list (not in the DataFrame)
    """
    df_names = set(starters['player_name'])
    list_names = set(ideal)

    only_in_df = list(df_names - list_names)
    only_in_list = list(list_names - df_names)

    return only_in_df, only_in_list

def order_all(league_id):
    return [get_fantasypros_rankings(convert_scoring(league_id), "qb"), get_fantasypros_rankings(convert_scoring(league_id), "rb"), get_fantasypros_rankings(convert_scoring(league_id), "wr"), get_fantasypros_rankings(convert_scoring(league_id), "te")]
def remove_matches(list1, list2):
    """
    For each item in list1, remove one matching item from list2 (if present).
    Returns the modified list2.
    """
    list2_copy = list2.copy()  # avoid mutating the original
    for item in list1:
        if item in list2_copy:
            list2_copy.remove(item)
    return list2_copy
def get_ktc_rankings():
    rankings = "blah"
    return rankings



def best_available_with_my_roster(league_id, username, week,player_cache):




    ktc_rankings = get_ktc_rankings()
    normalized = []
    all_players = get_all_rostered_players(league_id,player_cache)
    ordered = order_all(league_id)



    for position in ordered:
        temp = []
        for player in position:
            player = normalize_name(player)
            temp.append(player)
        normalized.append(temp)
    
    # QB
    rosteredqbs = all_players[all_players['position'] == 'QB']['player_name']
    rankingqb = normalized[0]
    rosteredqb_normalized = []
    for player in rosteredqbs:
        rosteredqb_normalized.append(normalize_name(player))
    available_qbs = remove_matches(rosteredqb_normalized, rankingqb)
    
    # RB
    rosteredrbs = all_players[all_players['position'] == 'RB']['player_name']
    rankingrb = normalized[1]
    rosteredrb_normalized = []
    for player in rosteredrbs:
        rosteredrb_normalized.append(normalize_name(player))
    rosteredrb_normalized = [name if name != "BAM KNIGHT" else "ZONOVAN KNIGHT" for name in rosteredrb_normalized]
    available_rbs = remove_matches(rosteredrb_normalized, rankingrb)
    
    # WR
    rosteredwrs = all_players[all_players['position'] == 'WR']['player_name']
    rankingwr = normalized[2]
    rosteredwr_normalized = []
    for player in rosteredwrs:
        rosteredwr_normalized.append(normalize_name(player))
    rosteredwr_normalized = [name if name != "HOLLYWOOD BROWN" else "MARQUISE BROWN" for name in rosteredwr_normalized]
    available_wrs = remove_matches(rosteredwr_normalized, rankingwr)
    
    # TE
    rosteredtes = all_players[all_players['position'] == 'TE']['player_name']
    rankingte = normalized[3]
    rosteredte_normalized = []
    for player in rosteredtes:
        rosteredte_normalized.append(normalize_name(player))
    available_tes = remove_matches(rosteredte_normalized, rankingte)
    
    # Percent functions
    def get_qb_percent(player_name):
        try:
            qb_len = len(rosteredqb_normalized)
            return round(1 - (rankingqb.index(player_name) + 1) / qb_len,2)
        except ValueError:
            return 0

    def get_rb_percent(player_name):
        try:
            rb_len = len(rosteredrb_normalized)
            return round(1 - (rankingrb.index(player_name) + 1) / rb_len,2)
        except ValueError:
            return 0

    def get_wr_percent(player_name):
        try:
            wr_len = len(rosteredwr_normalized)
            return round(1 - (rankingwr.index(player_name) + 1) / wr_len,2)
        except ValueError:
            return 0

    def get_te_percent(player_name):
        try:
            te_len = len(rosteredte_normalized)
            return round(1 - (rankingte.index(player_name) + 1) / te_len,2)
        except ValueError:
            return 0
    
    # Best available QB
    qb_len = len(rosteredqb_normalized)
    top10qb = available_qbs[0:9]
    playerandpercentqb = []
    for player in top10qb:
        playerandpercentqb.append([player, round((1 - (rankingqb.index(player) + 1) / qb_len), 2)])
    
    # Best available RB
    rb_len = len(rosteredrb_normalized)
    top10rb = available_rbs[0:9]
    playerandpercentrb = []
    for player in top10rb:
        playerandpercentrb.append([player, round((1 - (rankingrb.index(player) + 1) / rb_len), 2)])
    
    # Best available WR
    wr_len = len(rosteredwr_normalized)
    top10wr = available_wrs[0:9]
    playerandpercentwr = []
    for player in top10wr:
        playerandpercentwr.append([player, round((1 - (rankingwr.index(player) + 1) / wr_len), 2)])
    
    # Best available TE
    te_len = len(rosteredte_normalized)
    top10te = available_tes[0:9]
    playerandpercentte = []
    for player in top10te:
        playerandpercentte.append([player, round((1 - (rankingte.index(player) + 1) / te_len), 2)])
    
    # Now create section for MY rostered players with percent
    
    my_roster = get_full_roster(league_id, username, week,player_cache)
    my_roster["player_name"] = my_roster["player_name"].apply(normalize_name)

    my_roster["percentile"] = np.zeros
    
    my_roster["percentile"] = my_roster.apply(
    lambda r:
        get_qb_percent(r["player_name"]) if r["position"] == "QB" else
        get_rb_percent(r["player_name"]) if r["position"] == "RB" else
        get_wr_percent(r["player_name"]) if r["position"] == "WR" else
        get_te_percent(r["player_name"]) if r["position"] == "TE" else
        None,
    axis=1
    )   
    

    my_qb_list = []
    my_rb_list = []
    my_wr_list = []
    my_te_list = []

    my_qbs = my_roster[my_roster["position"] == "QB"]
    for idx, row in my_qbs.iterrows():
        my_qb_list.append([row["player_name"], row["percentile"]])

    my_rbs = my_roster[my_roster["position"] == "RB"]
    for idx, row in my_rbs.iterrows():
        my_rb_list.append([row["player_name"], row["percentile"]])

    my_wrs = my_roster[my_roster["position"] == "WR"]
    for idx, row in my_wrs.iterrows():
        my_wr_list.append([row["player_name"], row["percentile"]])

    my_tes = my_roster[my_roster["position"] == "TE"]
    for idx, row in my_tes.iterrows():
        my_te_list.append([row["player_name"], row["percentile"]])
    


    def combine_and_sort(unrostered_list, my_list):
        combined = []

        for name, pct in unrostered_list:
            combined.append({
                "player_name": name,
                "percentile": pct,
                "mine": False
            })

        for name, pct in my_list:
            combined.append({
                "player_name": name,
                "percentile": pct,
                "mine": True
            })

        combined = sorted(combined, key=lambda x: x["percentile"], reverse=True)
        return combined
    

    final_qb = combine_and_sort(playerandpercentqb, my_qb_list)
    final_rb = combine_and_sort(playerandpercentrb, my_rb_list)
    final_wr = combine_and_sort(playerandpercentwr, my_wr_list)
    final_te = combine_and_sort(playerandpercentte, my_te_list)



    

    return [final_qb,final_rb,final_wr,final_te]


def attach_ktc_rankings(ba_output, ktc_qb, ktc_rb, ktc_wr, ktc_te, normalize_name, projection_df):

    
    ktc_qb = {normalize_name(name): value for name, value in ktc_qb.items()}
    ktc_rb = {normalize_name(name): value for name, value in ktc_rb.items()}
    ktc_wr = {normalize_name(name): value for name, value in ktc_wr.items()}
    ktc_te = {normalize_name(name): value for name, value in ktc_te.items()}

    ktc_dicts = [ktc_qb, ktc_rb, ktc_wr, ktc_te]

    output = []

    for position_index, position_list in enumerate(ba_output):
        ktc_map = ktc_dicts[position_index]
        new_position_list = []

        for player in position_list:
            name = normalize_name(player["player_name"])
            ranking = ktc_map.get(name)
            new_player = {
                "player_name": player["player_name"],
                "percentile": player["percentile"],
                "mine": player["mine"],
                "ktc dynasty ranking": ranking
            }
            new_position_list.append(new_player)

        output.append(new_position_list)

    qbs = output[0]
    rbs = output[0]
    wrs = output[0]
    tes = output[0]
    """
    for qb in qbs:
        match = projection_df[projection_df['player'] == normalize_name(qb['player_name'])]
        if not match.empty:
            qb['projected points'] = match.iloc[0]['projected_points']
        else:
            qb['projected points'] = None
    """

    return output


def get_nfl_games_for_week(week):
    """
    Retrieves NFL game schedules for the 2025 season and specified week.
    """
    season = 2025
    try:
        # Load game schedules for the specified season
        schedules = nfl.import_schedules([season])
        
        # Filter schedules for the specific week
        weekly_games = schedules[schedules['week'] == week]
        
        # Select relevant columns for display
        display_columns = [
            'game_id', 'gameday', 'gametime', 'away_team', 'away_score',
            'home_team', 'home_score', 'result', 'total', 'spread_line'
        ]
        
        return weekly_games[display_columns]
    except Exception as e:
        print(f"Error retrieving NFL data: {e}")
        return pd.DataFrame()
    
def get_projection_csv():
    projection_csv = "nfl_player_projections.csv"
    out_csv = pd.read_csv(projection_csv)
    out_csv['player'] = out_csv['player'].apply(normalize_name)
    return out_csv

def players_per_game(leagues, username, week,player_cache):
    """
    Returns players per game for a specific NFL week in the 2025 season.
    The week must be provided explicitly.
    """
    if week is None:
        raise ValueError("You must specify a week number.")

    all_players = nfl.import_players()
    all_players["display_name"] = all_players["display_name"].apply(normalize_name)  # normalize display_name
    nfl_games = get_nfl_games_for_week(week)
    away_home = nfl_games[['away_team', 'home_team']].copy()
    away_home["players"] = None

    for league_id in leagues:
        roster = get_roster(league_id, username,player_cache)
        roster["player_name"] = roster["player_name"].apply(normalize_name)  # ✅ ADD THIS LINE
        temp_start = get_starting_roster(league_id, username, week, player_cache)
        temp_start["player_name"] = temp_start["player_name"].apply(normalize_name)

        merged = roster.merge(
            all_players[['display_name', 'latest_team']],
            how='left',
            left_on='player_name',
            right_on='display_name'
        ).drop(columns=['display_name'])
        for player in temp_start["player_name"].to_list():
            team_series = merged.loc[merged['player_name'] == player, 'latest_team']
            if not team_series.empty:
                team = team_series.iloc[0]

                if team in away_home['away_team'].to_list():
                    idx = away_home[away_home['away_team'] == team].index[0]
                elif team in away_home['home_team'].to_list():
                    idx = away_home[away_home['home_team'] == team].index[0]
                else:
                    continue  # skip if team not playing this week

                if away_home.at[idx, 'players'] is None:
                    away_home.at[idx, 'players'] = [player]
                else:
                    away_home.at[idx, 'players'].append(player)

    return away_home
