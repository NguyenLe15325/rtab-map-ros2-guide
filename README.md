# RTAB-Map 3D SLAM on Raspberry Pi 5

Real-time 3D mapping using RTAB-Map with dual CSI stereo cameras on a Raspberry Pi 5.
RTAB-Map runs inside a Docker container (Ubuntu 24.04 / ROS 2 Jazzy) while cameras
are driven natively on the host via `picamera2`.

![Architecture](docs/architecture.png)

---

## Prerequisites

| Component | Details |
|-----------|---------|
| **Hardware** | Raspberry Pi 5 + 2× OV5647 CSI cameras |
| **Host OS** | Raspberry Pi OS (Bookworm/Trixie) |
| **Docker** | Must be installed on the Pi |
| **Calibration** | Completed stereo calibration from [`stereo_vision_tutorial`](../stereo_vision_tutorial/) |
| **Windows PC** | For real-time visualization (Foxglove Studio) and offline map viewing |

### Sibling Repo Dependency

This repo depends on [`stereo_vision_tutorial`](../stereo_vision_tutorial/) being located
in the same parent directory:

```
~/Documents/
├── stereo_vision_tutorial/    ← Camera capture, calibration, depth (dependency)
│   ├── stereo_utils.py
│   ├── calibration_data/
│   │   └── stereo_params.npz
│   └── ...
└── rtab-map-ros2-guide/       ← This repo (SLAM, Docker, visualization)
    ├── docker-compose.yml
    ├── scripts/
    │   ├── 07a_frame_sender.py
    │   └── 07b_ros2_bridge.py
    └── ...
```

---

## Quick Start

### 1. First-Time Setup (run once)

```bash
# Clone both repos side by side
cd ~/Documents
git clone <stereo_vision_tutorial_url>
git clone <rtab-map-ros2-guide_url>

# Start the Docker container
cd rtab-map-ros2-guide
docker compose up -d

# Install Foxglove Bridge inside Docker (for real-time visualization)
sudo docker exec rtabmap_jazzy bash -c \
  "apt update && apt install -y ros-jazzy-foxglove-bridge"
```

### 2. Run SLAM (every time)

You need **4 terminals**. Run each command one line at a time.

#### Terminal 1 — Camera Sender (HOST)
```bash
cd ~/Documents/stereo_vision_tutorial
python3 07a_frame_sender.py
```
> Wait until: `Waiting for Docker container to connect on port 9999...`

#### Terminal 2 — ROS 2 Bridge (DOCKER)
```bash
sudo docker exec -it rtabmap_jazzy bash
source /opt/ros/jazzy/setup.bash
cd /root/.ros/stereo_vision_tutorial
python3 07b_ros2_bridge.py
```
> Wait until: `Stereo Bridge started!`

#### Terminal 3 — RTAB-Map SLAM (DOCKER)
```bash
sudo docker exec -it rtabmap_jazzy bash
source /opt/ros/jazzy/setup.bash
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
> When working correctly: silence (no warnings). Occasional `Odom: quality=20+` lines are good.

#### Terminal 4 — Foxglove Bridge (DOCKER)
```bash
sudo docker exec -it rtabmap_jazzy bash
source /opt/ros/jazzy/setup.bash
ros2 launch foxglove_bridge foxglove_bridge_launch.xml port:=8765
```

### 3. View Real-Time Map (Windows PC)

1. Install [Foxglove Studio](https://foxglove.dev/download) on Windows
2. Open it → **Open connection** → **Foxglove WebSocket**
3. Enter `ws://<pi-ip>:8765` (e.g., `ws://192.168.1.6:8765`)
4. Add panels:
   - **3D panel** → enable `/rtabmap/cloud_map` in Topics sidebar
   - **Image panel** → set topic to `/stereo/left/image_rect`

### 4. View Offline Map (Windows PC)

1. Stop RTAB-Map (`Ctrl+C` in Terminal 3)
2. Copy the database: `scp nguyen@pi.local:~/rtabmap_docker/map_data/rtabmap.db .`
3. Open with `rtabmap-databaseViewer.exe` (download from [RTAB-Map releases](https://github.com/introlab/rtabmap/releases))
4. File → Open database → select `rtabmap.db`
5. Edit → Download all clouds → OK

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  HOST (Raspberry Pi OS)                                 │
│                                                         │
│  picamera2 → stereo_utils.py → rectified L/R images    │
│                    │                                    │
│           07a_frame_sender.py                           │
│                    │ TCP :9999                           │
├────────────────────┼────────────────────────────────────┤
│  DOCKER (Ubuntu 24.04 / ROS 2 Jazzy)                   │
│                    │                                    │
│           07b_ros2_bridge.py                            │
│                    │ ROS 2 Topics                        │
│                    ▼                                    │
│  ┌──────────────────────────────────┐                   │
│  │ RTAB-Map (stereo mode)          │                   │
│  │  stereo_odometry → rtabmap      │                   │
│  │  → /rtabmap/cloud_map           │                   │
│  │  → /rtabmap/map                 │                   │
│  │  → rtabmap.db                   │                   │
│  └──────────────────────────────────┘                   │
│                    │                                    │
│           foxglove_bridge :8765                          │
│                    │ WebSocket                           │
├────────────────────┼────────────────────────────────────┤
│  WINDOWS PC                                             │
│           Foxglove Studio ← ws://pi-ip:8765             │
│           or rtabmap-databaseViewer ← rtabmap.db        │
└─────────────────────────────────────────────────────────┘
```

---

## RTAB-Map Parameters Reference

| Parameter | Default | Recommended | Effect |
|-----------|---------|-------------|--------|
| `Kp/MaxFeatures` | 500 | 500 | Max visual features per frame |
| `Vis/MinInliers` | 20 | 10 | Min geometric inliers for odometry (lower = more tolerant) |
| `Vis/FeatureType` | 6 | 2 | Feature detector (2=ORB, fast on ARM) |
| `Kp/DetectorStrategy` | 6 | 2 | Keypoint detector (2=ORB) |
| `Rtabmap/TimeThr` | 0 | 700 | Max processing time per frame (ms) |
| `Mem/ImagePreDecimation` | 1 | 1-2 | Downscale factor before feature extraction |
| `Grid/CellSize` | 0.05 | 0.02 | Voxel size for point cloud (smaller = denser) |

### Denser Point Cloud Launch Command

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
    rtabmap_args:="--delete_db_on_start \
        --Kp/MaxFeatures 500 \
        --Vis/MinInliers 10 \
        --Mem/ImagePreDecimation 1 \
        --Grid/CellSize 0.02 \
        --Grid/MaxGroundHeight 0.01" \
    rviz:=false \
    rtabmap_viz:=false
```

---

## Tips for Better Maps

- **Hold still for 5 seconds** when RTAB-Map first starts
- **Walk slowly** — the cameras run at ~7 FPS, fast turns cause tracking loss
- **Good lighting** — feature detection needs well-lit scenes
- **Textured surfaces** — bookshelves, posters, furniture. Avoid blank walls
- **Close range** — stereo depth is most accurate at 0.5-2m
- **Loop back** — revisit your starting point for loop closure correction
- **Occasional `quality=0`** — normal, just slow down. The system recovers automatically.

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `container is not running` | `cd ~/rtabmap_docker && docker compose up -d` |
| `Did not receive data since 5 seconds` | Check topic names match. Ensure Terminals 1+2 are running first |
| `Odom: quality=0` on every frame | Bad lighting, featureless scene, or moving too fast |
| `quality=0` then recovery | Normal — RTAB-Map auto-recovers after brief tracking loss |
| `kinect20.dll not found` (Windows) | Use `rtabmap-databaseViewer.exe`, not `RTABMap.exe` |
| Foxglove won't connect | Verify Pi IP with `hostname -I`, check port 8765 is open |

---

## File Structure

```
rtab-map-ros2-guide/
├── README.md                  ← This file
├── docker-compose.yml         ← Docker container config
├── scripts/
│   ├── 07a_frame_sender.py   ← HOST: captures + streams stereo frames over TCP
│   └── 07b_ros2_bridge.py    ← DOCKER: receives frames, publishes to ROS 2
└── docs/
    └── architecture.png
```

---

## License

MIT
