# RTAB-Map 3D SLAM on Raspberry Pi 5

Real-time 3D mapping using RTAB-Map with dual CSI stereo cameras on a Raspberry Pi 5.

RTAB-Map runs inside a Docker container (Ubuntu 24.04 / ROS 2 Jazzy) while cameras
are driven natively on the host via `picamera2`. Calibration data is produced by the
sibling [`stereo_vision_tutorial`](https://github.com/YOUR_USERNAME/stereo_vision_tutorial)
repo and consumed here — no code dependency, only data files.

---

## How the Two Repos Work Together

```
stereo_vision_tutorial/              ← Calibration & tuning (standalone)
├── 03_calibrate_stereo.py    ──→  calibration_data/stereo_params.npz
├── 05_tune_depth.py          ──→  depth_params.json
└── ...                              (scripts 00–06, stereo_utils.py)

        User copies stereo_params.npz into this repo:
        cp .../calibration_data/stereo_params.npz calibration/

rtab-map-ros2-guide/                 ← SLAM & mapping (this repo)
├── calibration/
│   └── stereo_params.npz        ← Paste calibration here (one-time)
├── docker-compose.yml
├── scripts/
│   ├── stereo_capture.py        Reads from calibration/
│   ├── frame_sender.py          HOST: captures + streams stereo frames
│   └── ros2_bridge.py           DOCKER: publishes to ROS 2 topics
└── README.md
```

**No code dependency between repos.** You copy one file (`stereo_params.npz`) and you're done.

---

## Prerequisites

| Component | Details |
|-----------|---------|
| **Hardware** | Raspberry Pi 5 + 2× OV5647 CSI cameras |
| **Host OS** | Raspberry Pi OS (Bookworm) |
| **Docker** | Installed on the Pi (`sudo apt install docker.io docker-compose`) |
| **Calibration** | Completed steps 00–03 in [`stereo_vision_tutorial`](../stereo_vision_tutorial/) |
| **Windows PC** | For Foxglove Studio (real-time) or RTAB-Map Database Viewer (offline) |

---

## First-Time Setup

### 1. Copy calibration data

```bash
# Copy from stereo_vision_tutorial (run scripts 00-03 there first if needed)
cp ~/Documents/stereo_vision_tutorial/calibration_data/stereo_params.npz \
   ~/Documents/rtab-map-ros2-guide/calibration/
```

### 2. Start Docker container

```bash
cd ~/Documents/rtab-map-ros2-guide
docker compose up -d
```

### 3. Install Foxglove Bridge (one-time, for real-time visualization)

```bash
sudo docker exec rtabmap_jazzy bash -c \
  "apt update && apt install -y ros-jazzy-foxglove-bridge"
```

### 4. Copy scripts into Docker's shared volume

```bash
sudo cp -r scripts/ ~/rtabmap_docker/map_data/slam_scripts/
```

---

## Running SLAM

You need **4 terminals**. Run each command **one line at a time**.

### Terminal 1 — Frame Sender (HOST)

```bash
cd ~/Documents/rtab-map-ros2-guide
python3 scripts/frame_sender.py
```

> Wait until: `Waiting for Docker container to connect on port 9999...`
>
> Reads calibration from `calibration/stereo_params.npz` by default.
> Override with: `python3 scripts/frame_sender.py --calib /path/to/stereo_params.npz`

### Terminal 2 — ROS 2 Bridge (DOCKER)

```bash
sudo docker exec -it rtabmap_jazzy bash
```
```bash
source /opt/ros/jazzy/setup.bash
```
```bash
cd /root/.ros/slam_scripts
```
```bash
python3 ros2_bridge.py
```

> Wait until: `Stereo Bridge started!`

### Terminal 3 — RTAB-Map (DOCKER)

```bash
sudo docker exec -it rtabmap_jazzy bash
```
```bash
source /opt/ros/jazzy/setup.bash
```
```bash
ros2 launch rtabmap_launch rtabmap.launch.py \
    stereo:=true \
    left_image_topic:=/stereo/left/image_rect \
    right_image_topic:=/stereo/right/image_rect \
    left_camera_info_topic:=/stereo/left/camera_info \
    right_camera_info_topic:=/stereo/right/camera_info \
    frame_id:=base_link \
    approx_sync:=true \
    qos:=1 \
    rtabmap_args:="--delete_db_on_start --Kp/MaxFeatures 500 --Vis/MinInliers 10" \
    rviz:=false \
    rtabmap_viz:=false
```

> When working: silence (no warnings). Occasional `Odom: quality=20+` is great.
> Remove `--delete_db_on_start` to continue building on a previous map.

### Terminal 4 — Foxglove Bridge (DOCKER)

```bash
sudo docker exec -it rtabmap_jazzy bash
```
```bash
source /opt/ros/jazzy/setup.bash
```
```bash
ros2 launch foxglove_bridge foxglove_bridge_launch.xml port:=8765
```

---

## Real-Time Visualization (Foxglove Studio)

1. Install [Foxglove Studio](https://foxglove.dev/download) on your Windows PC
2. **Open connection** → **Foxglove WebSocket** → `ws://<pi-ip>:8765`
3. Add panels:
   - **3D panel** → enable `/rtabmap/cloud_map` in the Topics sidebar
   - **Image panel** → topic: `/stereo/left/image_rect`

Find your Pi's IP: `hostname -I`

---

## Offline Map Viewing (Windows)

After a mapping session, the 3D map is saved as `rtabmap.db` inside Docker.
You can transfer it to a Windows PC for full 3D visualization and export.

### Step 1 — Install RTAB-Map on Windows

1. Go to [RTAB-Map Releases](https://github.com/introlab/rtabmap/releases)
2. Download the latest **Windows installer** (e.g., `rtabmap-X.X.X-win64.exe`)
3. Run the installer with default settings
4. After installation, you'll find two executables:
   - `rtabmap.exe` — full SLAM app (not needed here)
   - **`rtabmap-databaseViewer.exe`** — this is what you want

> **Important:** Use `rtabmap-databaseViewer.exe`, NOT `rtabmap.exe`.
> If you get a `kinect20.dll not found` error, just click OK — it's harmless
> (it only affects Kinect cameras which we don't use).

### Step 2 — Transfer the database from Pi to Windows

**Option A: SCP (if you have SSH access)**
```powershell
# Run this in Windows PowerShell or Command Prompt
scp nguyen@pi.local:~/Documents/rtab-map-ros2-guide/map_data/rtabmap.db C:\Users\YourName\Desktop\
```

**Option B: USB drive**
```bash
# On the Pi
cp ~/Documents/rtab-map-ros2-guide/map_data/rtabmap.db /media/nguyen/USB_DRIVE/
```

**Option C: Network share / file manager**
- The database is at: `~/Documents/rtab-map-ros2-guide/map_data/rtabmap.db`
- Copy it however you prefer (SMB, email, cloud drive, etc.)

### Step 3 — View the 3D map

1. Open **`rtabmap-databaseViewer.exe`**
2. **File → Open database** → select your `rtabmap.db`
3. Click **Yes** when asked about loading parameters
4. **Edit → Download all clouds** → click **OK** (keep defaults)
5. Wait a few seconds — your 3D point cloud will appear!

### Step 4 — Navigate the 3D view

| Control | Action |
|---------|--------|
| **Left-click drag** | Rotate the view |
| **Right-click drag** | Pan |
| **Scroll wheel** | Zoom in/out |
| **Edit → Download all clouds** | Re-render with different settings |
| **Edit → Export clouds** | Save as `.ply` or `.pcd` for other 3D tools |

### Optional: Export for other tools

You can export the point cloud for use in Blender, MeshLab, CloudCompare, etc.:

1. **Edit → Export clouds (PLY)**
2. Choose a save location
3. Open the `.ply` file in your preferred 3D application

> **Tip:** Larger `rtabmap.db` files = more detail. Walk slowly around more of
> the room to capture a bigger, denser map. A typical room scan produces 5-20 MB.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  HOST (Raspberry Pi OS)                                     │
│                                                             │
│  picamera2 → stereo_capture.py → rectified L/R images      │
│                      │                                      │
│             frame_sender.py (TCP :9999)                     │
├──────────────────────┼──────────────────────────────────────┤
│  DOCKER (Ubuntu 24.04 / ROS 2 Jazzy)                       │
│                      │                                      │
│             ros2_bridge.py                                  │
│                      │ ROS 2 Topics                         │
│                      ▼                                      │
│  ┌────────────────────────────────────┐                     │
│  │ RTAB-Map (stereo mode)            │                     │
│  │  stereo_odometry → rtabmap        │                     │
│  │  → /rtabmap/cloud_map             │                     │
│  │  → rtabmap.db                     │                     │
│  └────────────────────────────────────┘                     │
│                      │                                      │
│             foxglove_bridge (:8765)                          │
├──────────────────────┼──────────────────────────────────────┤
│  WINDOWS PC                                                 │
│             Foxglove Studio  ← ws://pi-ip:8765              │
│             or database viewer ← rtabmap.db                 │
└─────────────────────────────────────────────────────────────┘
```

---

## RTAB-Map Parameters

| Parameter | Default | Recommended | Effect |
|-----------|---------|-------------|--------|
| `Kp/MaxFeatures` | 500 | 500 | Max visual features extracted per frame |
| `Vis/MinInliers` | 20 | 10 | Min geometric inliers for odometry (lower = tolerant) |
| `Vis/FeatureType` | 6 | 2 | Feature detector (2=ORB, fast on ARM) |
| `Kp/DetectorStrategy` | 6 | 2 | Keypoint detector (2=ORB) |
| `Rtabmap/TimeThr` | 0 | 700 | Max ms per frame before offloading to long-term memory |
| `Mem/ImagePreDecimation` | 1 | 1 | Downscale factor (2 = half-res, faster but sparser) |
| `Grid/CellSize` | 0.05 | 0.02 | Point cloud voxel size (smaller = denser map) |

### Dense Point Cloud Launch

```bash
ros2 launch rtabmap_launch rtabmap.launch.py \
    stereo:=true \
    left_image_topic:=/stereo/left/image_rect \
    right_image_topic:=/stereo/right/image_rect \
    left_camera_info_topic:=/stereo/left/camera_info \
    right_camera_info_topic:=/stereo/right/camera_info \
    frame_id:=base_link approx_sync:=true qos:=1 \
    rtabmap_args:="--delete_db_on_start \
        --Kp/MaxFeatures 500 \
        --Vis/MinInliers 10 \
        --Mem/ImagePreDecimation 1 \
        --Grid/CellSize 0.02" \
    rviz:=false rtabmap_viz:=false
```

---

## Tips for Better Maps

- **Hold still 5 seconds** when starting — let RTAB-Map lock onto the scene
- **Walk slowly** — cameras run at ~7 FPS, fast turns cause tracking loss
- **Good lighting** — brighter = more features detected
- **Textured surfaces** — bookshelves, posters, furniture. Avoid blank walls
- **0.5–2m range** — stereo depth is most accurate up close
- **Loop closure** — walk back to your starting point to correct drift

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `container is not running` | `docker compose up -d` |
| `Did not receive data since 5 seconds` | Topic name mismatch. Ensure you're using stereo mode launch |
| `Odom: quality=0` every frame | Bad lighting, featureless scene, or moving too fast |
| Occasional `quality=0` | Normal. Slow down, it auto-recovers |
| `kinect20.dll not found` (Windows) | Use `rtabmap-databaseViewer.exe`, NOT `RTABMap.exe` |
| Foxglove won't connect | Verify Pi IP, check port 8765, use **Foxglove WebSocket** (not Rosbridge) |
| `stereo_params.npz not found` | Copy it: `cp .../calibration_data/stereo_params.npz calibration/` |

---

## License

MIT
