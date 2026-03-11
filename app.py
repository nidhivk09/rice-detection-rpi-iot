#!/usr/bin/env python3
"""
Rice Grain Counter - Flask Backend for Raspberry Pi
Replaces PiCamera with phone browser camera via web interface.
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import cv2
import numpy as np
import base64
import os
import re

app = Flask(__name__, static_folder='static')
CORS(app)  # Allow phone browser to POST from different origin


def count_rice_grains(image_bytes):
    """
    Count rice grains in an image using OpenCV morphological operations.
    Adapted from typical PiCamera rice detection pipeline.
    """
    # Decode image
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        return None, None, "Could not decode image"

    original = img.copy()
    h, w = img.shape[:2]

    # Resize for consistent processing (max 1200px wide)
    max_w = 1200
    if w > max_w:
        scale = max_w / w
        img = cv2.resize(img, (max_w, int(h * scale)))
        original = img.copy()

    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(gray, (7, 7), 0)

    # Adaptive threshold - works better than global threshold for uneven lighting
    thresh = cv2.adaptiveThreshold(
        blurred, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        blockSize=31,
        C=5
    )

    # Morphological operations to clean up noise and separate grains
    kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))

    opened = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_open, iterations=2)
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel_close, iterations=1)

    # Distance transform + watershed to separate touching grains
    dist = cv2.distanceTransform(closed, cv2.DIST_L2, 5)
    cv2.normalize(dist, dist, 0, 1.0, cv2.NORM_MINMAX)

    # Threshold distance map to get grain centers
    _, sure_fg = cv2.threshold(dist, 0.4 * dist.max(), 255, 0)
    sure_fg = np.uint8(sure_fg)

    # Background region
    sure_bg = cv2.dilate(closed, kernel_close, iterations=2)

    # Unknown region (boundary between grains)
    unknown = cv2.subtract(sure_bg, sure_fg)

    # Label markers for watershed
    _, markers = cv2.connectedComponents(sure_fg)
    markers = markers + 1
    markers[unknown == 255] = 0

    # Apply watershed
    watershed_img = original.copy()
    markers = cv2.watershed(watershed_img, markers)

    # Count unique grains (markers > 1, ignore background=1 and boundary=-1)
    unique_labels = np.unique(markers)
    grain_labels = unique_labels[(unique_labels > 1)]
    count = len(grain_labels)

    # Draw contours on original for visualization
    result_img = original.copy()
    for label in grain_labels:
        mask = np.zeros(markers.shape, dtype=np.uint8)
        mask[markers == label] = 255
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            # Filter by area - ignore tiny noise
            area = cv2.contourArea(contours[0])
            if area > 50:
                cv2.drawContours(result_img, contours, -1, (0, 255, 80), 2)
                # Draw grain number at centroid
                M = cv2.moments(contours[0])
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    cv2.circle(result_img, (cx, cy), 3, (0, 200, 255), -1)

    # Encode result image to base64
    _, buffer = cv2.imencode('.jpg', result_img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    result_b64 = base64.b64encode(buffer).decode('utf-8')

    return count, result_b64, None


@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


@app.route('/count', methods=['POST'])
def count():
    try:
        data = request.get_json()
        if not data or 'image' not in data:
            return jsonify({'error': 'No image provided'}), 400

        # Strip data URL header if present (data:image/jpeg;base64,...)
        image_data = data['image']
        if ',' in image_data:
            image_data = image_data.split(',')[1]

        image_bytes = base64.b64decode(image_data)

        grain_count, result_image, error = count_rice_grains(image_bytes)

        if error:
            return jsonify({'error': error}), 500

        return jsonify({
            'count': grain_count,
            'result_image': result_image
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'service': 'rice-counter'})


if __name__ == '__main__':
    os.makedirs('static', exist_ok=True)
    # Run on all interfaces so phone on same WiFi can reach it
    # Use port 5000; access via http://<raspberry-pi-ip>:5000
    print("🌾 Rice Counter Server starting...")
    print("📱 Open http://<your-pi-ip>:5000 on your phone")
    app.run(host='0.0.0.0', port=5000, debug=False)
