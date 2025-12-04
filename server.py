import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
import json
import requests
import re

load_dotenv()

app = Flask(__name__)
CORS(app)

app.config['PI_URL'] = os.getenv('PI_URL')
if not app.config['PI_URL']:
    raise ValueError("PI_URL environment variable is not set")
app.config['IMAGE_DIR_PATH'] = os.getenv('IMAGE_DIR_PATH', './images')
if not app.config['IMAGE_DIR_PATH']:
    raise ValueError("IMAGE_DIR_PATH environment variable is not set")

if not os.path.exists(app.config['IMAGE_DIR_PATH']):
    print(f"Creating image directory at {app.config['IMAGE_DIR_PATH']}")
    os.makedirs(app.config['IMAGE_DIR_PATH'])

app.config['OUTPUT_IMAGE_PATH'] = os.getenv('OUTPUT_IMAGE_PATH')
if not app.config['OUTPUT_IMAGE_PATH']:
    raise ValueError("OUTPUT_IMAGE_PATH environment variable is not set")

@app.route("/api/ping")
def ping():
    return jsonify({"status": "ok", "message": "pong", "pi_url": app.config['PI_URL']})

@app.route("/add_image", methods=["POST"])
def add_image():
    file = request.files.get('file')
    meta = request.form.get('meta')
    if not file or not meta:
        return jsonify({"status": "error", "message": "Missing file or meta data"}), 400
    try:
        meta_data = json.loads(meta)
        row = meta_data.get("row")
        col = meta_data.get("col")
        if row is None or col is None:
            return jsonify({"status": "error", "message": "Meta data must include row and col"}), 400
        filename = f"{row}_{col}.jpg"
        filepath = os.path.join(app.config['IMAGE_DIR_PATH'], filename)
        file.save(filepath)
        return jsonify({"status": "ok", "message": f"Image saved as {filename}"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/get_image", methods=["GET"])
def get_image():
    row = request.args.get('row')
    col = request.args.get('col')
    if row is None or col is None:
        return jsonify({"status": "error", "message": "Missing row or col parameters"}), 400
    try:
        r = int(row)
        c = int(col)
    except ValueError:
        return jsonify({"status": "error", "message": "row and col must be integers"}), 400
    filename = f"{r}_{c}.jpg"
    filepath = os.path.join(app.config['IMAGE_DIR_PATH'], filename)
    if not os.path.exists(filepath):
        return jsonify({"status": "error", "message": "Image not found"}), 404
    from flask import send_file
    return send_file(filepath, mimetype='image/jpeg', as_attachment=False)

@app.route("/get_output")
def get_output():
    output_path = app.config['OUTPUT_IMAGE_PATH']
    if not os.path.exists(output_path):
        return jsonify({"status": "error", "message": "Output image not found"}), 404
    from flask import send_file
    return send_file(output_path, mimetype='image/jpeg', as_attachment=False)

@app.route("/stitching_status")
def stitching_status():
    img_dir = app.config['IMAGE_DIR_PATH']
    pattern = re.compile(r'^(?P<row>\d+)_(?P<col>\d+)\.jpg$', re.IGNORECASE)
    files = 0
    rows = set()
    cols = set()
    for filename in os.listdir(img_dir):
        match = pattern.match(filename)
        if match:
            files += 1
            rows.add(int(match.group('row')))
            cols.add(int(match.group('col')))
    return jsonify({"count": files}), 200

@app.route("/reset")
def reset():
    pan_start = request.args.get('pan_start')
    pan_end = request.args.get('pan_end')
    pan_step = request.args.get('pan_step')
    tilt_start = request.args.get('tilt_start')
    tilt_end = request.args.get('tilt_end')
    tilt_step = request.args.get('tilt_step')
    if not all([pan_start, pan_end, pan_step, tilt_start, tilt_end, tilt_step]):
        return jsonify({"status": "error", "message": "Missing one or more parameters"}), 400

    try:
        img_dir = app.config['IMAGE_DIR_PATH']
        if not img_dir or os.path.abspath(img_dir) in ('/', os.path.abspath(os.sep)):
            raise ValueError("Refusing to delete files from an empty or root directory")
        pattern = re.compile(r'^\d+_\d+\.jpg$', re.IGNORECASE)
        for filename in os.listdir(img_dir):
            if not pattern.match(filename):
                continue
            file_path = os.path.join(img_dir, filename)
            if os.path.isfile(file_path):
                os.remove(file_path)
    except Exception as e:
        return jsonify({"status": "error", "message": f"Failed to clear image directory: {str(e)}"}), 500

    try:
        pi_url = app.config['PI_URL']
        pi_endpoint = f"http://{pi_url}/snap_pics"
        params = {
            "pan_start": pan_start,
            "pan_end": pan_end,
            "pan_step": pan_step,
            "tilt_start": tilt_start,
            "tilt_end": tilt_end,
            "tilt_step": tilt_step
        }
        response = requests.get(pi_endpoint, params=params)
        if response.status_code == 200:
            return jsonify({"status": "ok", "message": "Reset command sent to Pi"}), 200
        else:
            return jsonify({"status": "error", "message": f"Failed to contact Pi: {response.text}"}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=1234, debug=True)
