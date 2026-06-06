# Hardware and Calibration

## Configured Connections

| Device | Configuration |
| --- | --- |
| TF-Luna LiDAR | Raspberry Pi UART at `/dev/serial0`, `115200` baud |
| Left DC motor | Fusion HAT port `M0`, reversed |
| Right DC motor | Fusion HAT port `M2` |
| Steering servo | Fusion HAT servo channel `0` |
| Tilt servo | Fusion HAT servo channel `2` |
| Pan servo | Fusion HAT servo channel `4` |
| Camera | Raspberry Pi camera through Picamera2 |

## Motion Calibration

| Setting | Value |
| --- | --- |
| Minimum follow distance | `35 cm` |
| Maximum follow distance | `45 cm` |
| Motor startup power | `35` |
| Motor cruise power | `12` |
| Motor boost duration | `0.15 s` |
| Pan range | `-50` to `50` |
| Tilt range | `-35` to `35` |
| Steering range | `-20` to `20` |

## Safety

- Test with the drive wheels raised before placing the car on the floor.
- Keep a hand near the power switch during calibration.
- Confirm motor direction and steering direction at low power.
- Use `Ctrl+C` to trigger the program's safe-shutdown sequence.
- Do not use the system for covert recording or in places where people reasonably expect privacy.
