from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import subprocess
import threading
import os
import json
import sys
import urllib.request
import urllib.parse
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VISUAL = os.path.join(ROOT, 'visual')

# load settings from .env in the repo root (not committed), e.g. LASTFM_API_KEY=...
env_path = os.path.join(ROOT, '.env')
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"\''))

LASTFM_API_KEY = os.environ.get('LASTFM_API_KEY')
if not LASTFM_API_KEY:
    print("Warning: LASTFM_API_KEY is not set. Add it to .env (see .env.example).")

# only the Last.fm methods the page uses
LASTFM_METHODS = {'user.getinfo', 'user.getweeklyartistchart'}

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": ["http://127.0.0.1:5500", "http://localhost:5500"]}})

render_status = {"done": False, "error": None}
# run visualization script
def run_visplot():
    render_status["done"] = False
    render_status["error"] = None
    try:
        subprocess.run([sys.executable, os.path.join(VISUAL, 'visplot.py')],
                       check=True, cwd=ROOT)
        render_status["done"] = True
    except subprocess.CalledProcessError as e:
        print("Error running visualization script:", e)
        render_status["error"] = str(e)

# create an endpoint for flask server
@app.route('/save_data', methods=['POST'])
def save_data():
    data = request.get_json() # get_json gets the JSON data sent from the JS client in the request body on the call to this endpoint
    print("Received from JS:", data)

    # save json data to file
    with open(os.path.join(VISUAL, 'output.json'), 'w') as f:
        json.dump(data, f, indent=2)

    # reset before answering, so a poll can't see the previous render's result
    render_status["done"] = False
    render_status["error"] = None
    thread = threading.Thread(target=run_visplot)
    thread.start()

    return jsonify({"status": "rendering"}), 200

@app.route('/render_status')
def get_render_status():
    if render_status["error"]:
        return jsonify({"status": "error", "message": render_status["error"]})
    elif render_status["done"]:
        print("Rendering completed successfully.")
        return jsonify({"status": "success"})
    else:
        return jsonify({"status": "rendering"})
    
@app.route('/lastfm')
def lastfm():
    # forwards a Last.fm API call, adding the API key here so it never reaches the browser
    params = {k: request.args[k] for k in ('method', 'user', 'from', 'to') if k in request.args}
    if params.get('method') not in LASTFM_METHODS:
        return jsonify({"error": 3, "message": "Method not allowed"}), 400
    if not LASTFM_API_KEY:
        return jsonify({"error": 10, "message": "LASTFM_API_KEY is not set on the server"}), 500
    params['api_key'] = LASTFM_API_KEY
    params['format'] = 'json'
    url = "https://ws.audioscrobbler.com/2.0/?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "BarFM"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.read(), res.status, {"Content-Type": "application/json"}
    except urllib.error.HTTPError as e:
        # pass Last.fm's own error (e.g. 404 user not found) through unchanged
        return e.read(), e.code, {"Content-Type": "application/json"}
    except urllib.error.URLError as e:
        return jsonify({"error": 16, "message": "Could not reach Last.fm: " + str(e.reason)}), 502

@app.route('/animation')
def get_animation():
    return send_from_directory(VISUAL, 'visplot.mp4')

if __name__ == '__main__':
    app.run(port=5001)
