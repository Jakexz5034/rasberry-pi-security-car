# Raspberry Pi Autonomous Security Car

![Python](https://img.shields.io/badge/Python-3-blue)
![Raspberry Pi](https://img.shields.io/badge/Platform-Raspberry%20Pi-c51a4a)
![OpenCV](https://img.shields.io/badge/Vision-OpenCV-5c3ee8)

An autonomous security car that detects and follows a person while maintaining a safe LiDAR-measured distance. On first detection, it captures a photo and short video, then emails the evidence while continuing to track the target.

Developed by Team 4 for an ENG 100 project: Jake Trac, Joshua Terefe, Yara Khalifa, and Bahharr Mehraeen.

## Demo

[Watch the project demonstration on YouTube](https://youtu.be/_b_wESDP0-Q)

The original project deck is included at [docs/team-4-presentation.pdf](docs/team-4-presentation.pdf).

## Features

- YuNet face detection using OpenCV
- Background vision thread for responsive driving
- Pan/tilt camera tracking and steering-servo control
- TF-Luna LiDAR safe-distance measurement
- Automatic forward/stop movement decisions
- Photo and 10-second MP4 evidence capture
- Background email delivery without stopping the car
- Startup boost for reliable DC motor movement
- Safe shutdown that stops motors, centers servos, and closes hardware

## How It Works

```mermaid
flowchart LR
    C["Pi Camera"] --> V["YuNet face detection"]
    V --> T["Pan, tilt, and steering tracking"]
    L["TF-Luna LiDAR"] --> D["Distance decision"]
    V --> D
    D --> M["DC motor controller"]
    V --> E["Photo and video evidence"]
    E --> N["Email notification"]
```

The car remains stopped until a face is detected. When a target is farther than `45 cm`, it moves forward. At `35-45 cm`, it holds position; below `35 cm`, it stops.

## Hardware

- Raspberry Pi 4B
- SunFounder Fusion HAT
- Raspberry Pi camera
- TF-Luna LiDAR
- Two DC motors
- Three servos: pan, tilt, and steering
- Car chassis and 3D-printed mounting parts

See [docs/HARDWARE.md](docs/HARDWARE.md) for the configured ports and calibration values.

## Setup

1. Enable the Raspberry Pi camera and serial UART.
2. Install Picamera2 and the Fusion HAT library for your Raspberry Pi OS image.
3. Install the Python dependencies:

   ```bash
   python3 -m pip install -r requirements.txt
   ```

4. Download the YuNet model described in [models/README.md](models/README.md).
5. Configure email credentials as environment variables:

   ```bash
   export SECURITY_CAR_SENDER_EMAIL="sender@example.com"
   export SECURITY_CAR_RECIPIENT_EMAIL="recipient@example.com"
   export SECURITY_CAR_EMAIL_APP_PASSWORD="your-app-password"
   ```

6. Run the project from the repository root:

   ```bash
   python3 src/main.py
   ```

Stop the car safely with `Ctrl+C`.

## Repository Structure

```text
.
|-- docs/
|   |-- HARDWARE.md
|   `-- team-4-presentation.pdf
|-- models/
|   `-- README.md
|-- src/
|   |-- lidar_control.py
|   |-- main.py
|   `-- motor_control.py
|-- .env.example
|-- .gitignore
|-- LICENSE
|-- README.md
`-- requirements.txt
```

## Security Note

Email credentials are intentionally loaded from environment variables and must never be committed. Evidence images and videos are ignored by Git because they may contain sensitive personal data.

## Current Limitations

- Requires the physical Raspberry Pi car and does not include a simulation mode.
- Tracks the largest visible face rather than identifying a specific person.
- Supports forward and stop commands; reverse and obstacle-routing behavior are not implemented.
- Hardware calibration values may need adjustment for a different chassis.

## License

This project is available under the [MIT License](LICENSE).
