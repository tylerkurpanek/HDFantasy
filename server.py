from flask import Flask, render_template, request, jsonify
from fantasyutils import (
    get_league_id_from_name,
    compare_rosters,
    get_starting_roster,
    set_lineup,
    best_available,
    players_per_game
)

app = Flask(__name__)

@app.route("/")
def index():
    return render_template("index.html")  # This will be your web UI

@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json()
    username = data.get("username")
    league_names = data.get("leagues", [])

    results = []

    for league_name in league_names:
        try:
            league_id = get_league_id_from_name(username, league_name)
            actual = get_starting_roster(league_id, username)
            ideal = set_lineup(league_id, username)
            comparison = compare_rosters(actual, ideal)
            best = best_available(league_id, username)

            results.append({
                "league_name": league_name,
                "league_id": league_id,
                "actual": actual,
                "ideal": ideal,
                "comparison": comparison,
                "best_available": best,
            })
        except Exception as e:
            results.append({
                "league_name": league_name,
                "error": str(e)
            })

    return jsonify(results)

if __name__ == "__main__":
    app.run(debug=True)