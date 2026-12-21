from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import subprocess
import threading
import os
import json
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VISUAL = os.path.join(ROOT, 'visual')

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
    
@app.route('/animation')
def get_animation():
    return send_from_directory(VISUAL, 'visplot.mp4')

if __name__ == '__main__':
    app.run(port=5001)
