# 🌾 Rice Grain Counter — Phone Camera Edition

Replaces the PiCamera module with your phone's browser camera.
The Raspberry Pi runs a Flask server; your phone connects to it over WiFi.

## File Structure

```
rice-counter/
├── app.py              ← Flask backend (runs on Pi)
├── requirements.txt
└── static/
    └── index.html      ← Web UI (served to phone browser)
```

## Setup on Raspberry Pi

### 1. Install dependencies

```bash
pip3 install -r requirements.txt
```

> On Raspberry Pi OS, you may need:
> ```bash
> pip3 install -r requirements.txt --break-system-packages
> ```

### 2. Run the server

```bash
python3 app.py
```

You'll see:
```
🌾 Rice Counter Server starting...
📱 Open http://<your-pi-ip>:5000 on your phone
```

### 3. Find your Pi's IP address

```bash
hostname -I
```

Example output: `192.168.1.42`

### 4. Open on your phone

Make sure your phone is on the **same WiFi network** as the Pi, then open:

```
http://192.168.1.42:5000
```

## Usage

1. Tap **Start Camera** — allow camera permission when prompted
2. Place rice grains on a **contrasting flat surface** (dark tray works best)
3. Hold phone steady, 15–30 cm above the grains
4. Tap **📸 Capture**
5. Tap **⚙ Count Grains** — image is sent to the Pi for processing
6. View count + annotated result image with each grain highlighted

You can also upload a photo from your gallery instead of using the live camera.

## Tips for Best Results

| Do ✅ | Avoid ❌ |
|---|---|
| Good even lighting | Harsh shadows or glare |
| Dark contrasting tray/surface | White bowl with white rice |
| Grains spread flat (single layer) | Piled or overlapping grains |
| 15–30 cm above grains | Too far (small grains) or too close |
| Plain background | Patterned or textured background |

## How It Works

1. Phone browser captures photo using `getUserMedia` (rear camera)
2. Photo is sent as base64 JSON to `/count` on the Flask server
3. Pi processes the image with OpenCV:
   - Adaptive thresholding for uneven lighting
   - Morphological open/close to clean noise
   - Distance transform + watershed to separate touching grains
   - Contour filtering by area
4. Annotated image + count returned as JSON
5. Phone displays animated count + highlighted grains

## Run on Boot (optional)

```bash
# Create a systemd service
sudo nano /etc/systemd/system/rice-counter.service
```

```ini
[Unit]
Description=Rice Grain Counter
After=network.target

[Service]
ExecStart=/usr/bin/python3 /home/pi/rice-counter/app.py
WorkingDirectory=/home/pi/rice-counter
Restart=always
User=pi

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable rice-counter
sudo systemctl start rice-counter
```
