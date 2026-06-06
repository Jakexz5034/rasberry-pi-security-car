# Authors: Jake, Yara, Bahara, Josh
# Security Car: Follows intruder while keeping safe distance.
# Takes video and sends to provided email.

# Imported Classes
import cv2
from picamera2 import Picamera2

import time
import os
import threading
import smtplib

from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

from fusion_hat.servo import Servo
from time import sleep

from lidar_control import TFLuna
from motor_control import DCMotorController


# ============================================================
# OPENCV PERFORMANCE SETTINGS
# ============================================================
cv2.setNumThreads(2)


# Saved Video & Pic Name
PICTURE_FILENAME = "intruder_picture.jpg"
VIDEO_FILENAME = "intruder_video.mp4"

# Video Settings
RECORD_SECONDS = 10
VIDEO_FPS = 20

evidence_captured = False
recording_started = False
recording_start_time = None
video_writer = None

email_sent = False
email_sending = False


# Email settings are loaded from environment variables so credentials are
# never committed to source control. See .env.example in the repository root.
SENDER_EMAIL = os.getenv("SECURITY_CAR_SENDER_EMAIL", "")
RECIPIENT_EMAIL = os.getenv("SECURITY_CAR_RECIPIENT_EMAIL", "")
SENDER_PASSWORD = os.getenv("SECURITY_CAR_EMAIL_APP_PASSWORD", "")

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587


# Attempt at color fix
# Picamera2 captures in RGB888.
# OpenCV imwrite() and VideoWriter expect BGR.
# So we convert RGB -> BGR before saving picture/video.
#
# If the recording is STILL blue, change this to False.
CONVERT_RGB_TO_BGR_FOR_SAVE = True


# Servo motor setups
panServo = Servo(4)       # Left/Right Pan
tiltServo = Servo(2)      # Up/Down Tilt
steeringServo = Servo(0)  # Steering Servo

panAngle = 0
tiltAngle = 0
steeringAngle = 0

PAN_MIN = -50
PAN_MAX = 50

TILT_MIN = -35
TILT_MAX = 35

STEERING_MIN = -20
STEERING_MAX = 20

STEERING_SCALE = -0.25
STEERING_SMOOTHING = 0.20

PAN_DEAD_ZONE = 20
PAN_STEP = 2

TILT_DEAD_ZONE = 15
TILT_STEP = 3

TILT_DIRECTION = 1


# DC Motor Setup
motors = DCMotorController(
    left_motor_port="M0",
    right_motor_port="M2",
    left_reversed=True,
    right_reversed=False,
    start_power=35,
    cruise_power=12,
    boost_time=0.15
)

motors.startup_stop()


# Lidar Setup
lidar = TFLuna(port="/dev/serial0", baudrate=115200, timeout=0)
lidar.open()

distance = None
strength = None

# Distance from intruder
MIN_FOLLOW_DISTANCE = 35
MAX_FOLLOW_DISTANCE = 45

last_lidar_print_time = 0
LIDAR_PRINT_DELAY = 0.5


# PiCamera Setup
picam = Picamera2()

dispW = 320
dispH = 240

# Camera frame is RGB.
# Picture/video gets converted later for OpenCV.
picam.preview_configuration.main.size = (dispW, dispH)
picam.preview_configuration.main.format = "RGB888"
picam.preview_configuration.align()
picam.configure("preview")


# YuNet Facial Detection
DEFAULT_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "models",
    "face_detection_yunet_2023mar.onnx"
)
YUNET_MODEL_PATH = os.getenv("SECURITY_CAR_YUNET_MODEL", DEFAULT_MODEL_PATH)

if not os.path.exists(YUNET_MODEL_PATH):
    print("ERROR: YuNet model file not found.")
    print("Check this path:")
    print(YUNET_MODEL_PATH)
    exit()

YUNET_SCORE_THRESHOLD = 0.45
YUNET_NMS_THRESHOLD = 0.30
YUNET_TOP_K = 20

detectW = 160
detectH = 120

faceDetector = cv2.FaceDetectorYN_create(
    YUNET_MODEL_PATH,
    "",
    (detectW, detectH),
    score_threshold=YUNET_SCORE_THRESHOLD,
    nms_threshold=YUNET_NMS_THRESHOLD,
    top_k=YUNET_TOP_K
)


# SHARED DATA FOR BACKGROUND FACE DETECTION THREAD
latest_frame = None
latest_faces = []
latest_face_time = 0

frame_lock = threading.Lock()
faces_lock = threading.Lock()

stop_event = threading.Event()


# Converting RGB
def frame_for_opencv_save(frame_rgb):
    """
    Converts the camera frame into the correct color format for OpenCV saving/video.

    Picamera2 frame: RGB
    OpenCV imwrite/video: BGR
    """

    if CONVERT_RGB_TO_BGR_FOR_SAVE:
        return cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
    else:
        return frame_rgb


# Email Function
def send_evidence_email():
    """
    Sends the intruder picture and video to the recipient email.
    Runs in a background thread so the robot can keep following.
    """

    global email_sent
    global email_sending

    email_sending = True

    try:
        if not SENDER_EMAIL or not RECIPIENT_EMAIL or not SENDER_PASSWORD:
            print("EMAIL ERROR: Configure the SECURITY_CAR email environment variables.")
            email_sending = False
            return

        if not os.path.exists(PICTURE_FILENAME):
            print("EMAIL ERROR: Picture file not found.")
            email_sending = False
            return

        if not os.path.exists(VIDEO_FILENAME):
            print("EMAIL ERROR: Video file not found.")
            email_sending = False
            return

        print("Preparing email with picture and video...")

        subject = "Security Car Intruder Evidence"
        body = (
            "The security car detected a person.\n\n"
            "Attached are the intruder picture and video MEOW! ≽^• ˕ • ྀི≼.\n\n"
            f"Picture: {PICTURE_FILENAME}\n"
            f"Video: {VIDEO_FILENAME}\n"
        )

        message = MIMEMultipart()
        message["From"] = SENDER_EMAIL
        message["To"] = RECIPIENT_EMAIL
        message["Subject"] = subject

        message.attach(MIMEText(body, "plain"))

        # Attatches Picture
        with open(PICTURE_FILENAME, "rb") as attachment:
            picture_part = MIMEBase("application", "octet-stream")
            picture_part.set_payload(attachment.read())

        encoders.encode_base64(picture_part)

        picture_part.add_header(
            "Content-Disposition",
            f"attachment; filename={PICTURE_FILENAME}"
        )

        message.attach(picture_part)

       # Attatches Video
        with open(VIDEO_FILENAME, "rb") as attachment:
            video_part = MIMEBase("application", "octet-stream")
            video_part.set_payload(attachment.read())

        encoders.encode_base64(video_part)

        video_part.add_header(
            "Content-Disposition",
            f"attachment; filename={VIDEO_FILENAME}"
        )

        message.attach(video_part)

        print("Sending email...")

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()

        server.login(
            SENDER_EMAIL,
            SENDER_PASSWORD
        )

        server.sendmail(
            SENDER_EMAIL,
            RECIPIENT_EMAIL,
            message.as_string()
        )

        server.quit()

        email_sent = True
        print(f"Evidence email sent successfully to {RECIPIENT_EMAIL}!")

    except Exception as e:
        print(f"EMAIL ERROR: Failed to send email: {e}")

    finally:
        email_sending = False


def start_email_thread():
    """
    Starts the evidence email in a background thread.
    This prevents the car from freezing while the email uploads.
    """

    global email_sending

    if email_sent:
        print("Email already sent. Not sending again.")
        return

    if email_sending:
        print("Email is already sending.")
        return

    email_thread = threading.Thread(
        target=send_evidence_email,
        daemon=True
    )

    email_thread.start()


# Movement Logic For Car
def decide_movement(face_detected, distance):
    if face_detected == False:
        return "NO FACE TARGET", "STOP"

    if distance is None:
        return "FACE DETECTED - NO LIDAR DATA", "STOP"

    if distance < MIN_FOLLOW_DISTANCE:
        return "TOO CLOSE - STOP", "STOP"

    elif distance > MAX_FOLLOW_DISTANCE:
        return "MOVE CLOSER", "FORWARD"

    else:
        return "GOOD DISTANCE - HOLD", "STOP"


# YuNet Facial Detection function
def detect_faces_yunet(frame_rgb):
    """
    Detect faces using YuNet.

    This uses the RGB camera frame directly.
    """

    small_frame = cv2.resize(frame_rgb, (detectW, detectH))

    faceDetector.setInputSize((detectW, detectH))

    retval, detections = faceDetector.detect(small_frame)

    faces = []

    if detections is not None:
        for detection in detections:
            x, y, w, h = detection[0:4].astype(int)
            confidence = float(detection[-1])

            if confidence >= YUNET_SCORE_THRESHOLD:
                scaleX = dispW / detectW
                scaleY = dispH / detectH

                x = int(x * scaleX)
                y = int(y * scaleY)
                w = int(w * scaleX)
                h = int(h * scaleY)

                faces.append((x, y, w, h, confidence))

    return faces


# Start Recording function
def start_intruder_evidence(frame_rgb):
    """
    Saves one picture and starts OpenCV MP4 recording.
    This does NOT use Picamera2 start_recording().
    """

    global recording_started
    global recording_start_time
    global video_writer

    print("FIRST FACE DETECTED!")
    print("Saving picture...")

    # Convert RGB camera frame to BGR before saving.
    frame_bgr = frame_for_opencv_save(frame_rgb)
    cv2.imwrite(PICTURE_FILENAME, frame_bgr)

    print(f"Picture saved as {PICTURE_FILENAME}")

    print("Starting OpenCV MP4 recording...")

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")

    video_writer = cv2.VideoWriter(
        VIDEO_FILENAME,
        fourcc,
        VIDEO_FPS,
        (dispW, dispH)
    )

    if not video_writer.isOpened():
        print("ERROR: VideoWriter did not open.")
        print("Video will not be recorded.")
        recording_started = False
        video_writer = None
        return

    recording_started = True
    recording_start_time = time.time()

    print(f"Recording video as {VIDEO_FILENAME}")


# Stop Recording Function
def stop_intruder_recording():
    """
    Stops OpenCV video recording only.
    The camera keeps running.
    The car keeps following.
    Then it emails the picture and video.
    """

    global recording_started
    global video_writer

    print("Stopping OpenCV video recording...")

    if video_writer is not None:
        video_writer.release()
        video_writer = None

    recording_started = False

    print(f"Video saved as {VIDEO_FILENAME}")
    print("Continuing face following...")

    # Send email after the video file is fully released/saved.
    print("Starting email send in background...")
    start_email_thread()


# Background facial detection function
def face_detection_thread():
    global latest_frame
    global latest_faces
    global latest_face_time

    while not stop_event.is_set():
        frame_copy = None

        with frame_lock:
            if latest_frame is not None:
                frame_copy = latest_frame.copy()

        if frame_copy is not None:
            faces = detect_faces_yunet(frame_copy)

            with faces_lock:
                latest_faces = faces
                latest_face_time = time.time()

        sleep(0.05)


detector_thread = threading.Thread(
    target=face_detection_thread,
    daemon=True
)


# Main Program
try:

    # Stops All Motors
    motors.stop()
    sleep(0.5)

    # Resets Servos
    panServo.angle(0)
    tiltServo.angle(0)
    steeringServo.angle(0)
    sleep(0.5)

    # Starts Camera
    picam.start()
    sleep(1.0)

    detector_thread.start()

    print("Running with YuNet face detection.")
    print("Camera format: RGB888")
    print("Saving/video color conversion: RGB -> BGR")
    print("At first face detection, one picture and one MP4 video will be saved.")
    print(f"After video finishes, evidence will be emailed to {RECIPIENT_EMAIL}.")
    print("After recording, the car will keep following normally.")
    print("Stop with Ctrl + C.")

    fps = 0

    while True:
        timeStart = time.time()

        face_detected = False
        face_area = 0
        face_confidence = 0
        errorX = 0
        errorY = 0

        # Lidar distance read
        new_distance, new_strength = lidar.read_data()

        if new_distance is not None:
            distance = new_distance
            strength = new_strength


        frame_rgb = picam.capture_array()

        # Save video as an mp4
        if recording_started:
            elapsed_record_time = time.time() - recording_start_time

            if elapsed_record_time <= RECORD_SECONDS:
                if video_writer is not None:
                    frame_bgr_for_video = frame_for_opencv_save(frame_rgb)
                    video_writer.write(frame_bgr_for_video)

            else:
                stop_intruder_recording()


        with frame_lock:
            latest_frame = frame_rgb.copy()

        # Latest face detected
        with faces_lock:
            faces = list(latest_faces)
            face_age = time.time() - latest_face_time

        if face_age > 1.0:
            faces = []

        frameCenterX = dispW / 2
        frameCenterY = dispH / 2

        # Track largest face
        if len(faces) > 0:
            face_detected = True

            faces = sorted(
                faces,
                key=lambda face: face[2] * face[3],
                reverse=True
            )

            x, y, w, h, face_confidence = faces[0]
            face_area = w * h

            faceCenterX = x + w / 2
            faceCenterY = y + h / 2

            # Takes picture and starts video
            if evidence_captured == False:
                evidence_captured = True
                start_intruder_evidence(frame_rgb)

            # Pan error tracking
            errorX = faceCenterX - frameCenterX

            if errorX > PAN_DEAD_ZONE:
                panAngle = panAngle - PAN_STEP

            elif errorX < -PAN_DEAD_ZONE:
                panAngle = panAngle + PAN_STEP

            if panAngle < PAN_MIN:
                panAngle = PAN_MIN

            if panAngle > PAN_MAX:
                panAngle = PAN_MAX

            panServo.angle(panAngle)

            # Tilt Error tracking
            errorY = faceCenterY - frameCenterY

            if errorY > TILT_DEAD_ZONE:
                tiltAngle = tiltAngle + TILT_DIRECTION * TILT_STEP

            elif errorY < -TILT_DEAD_ZONE:
                tiltAngle = tiltAngle - TILT_DIRECTION * TILT_STEP

            if tiltAngle < TILT_MIN:
                tiltAngle = TILT_MIN

            if tiltAngle > TILT_MAX:
                tiltAngle = TILT_MAX

            tiltServo.angle(tiltAngle)

            # Steering servo
            targetSteeringAngle = STEERING_SCALE * panAngle

            if targetSteeringAngle < STEERING_MIN:
                targetSteeringAngle = STEERING_MIN

            if targetSteeringAngle > STEERING_MAX:
                targetSteeringAngle = STEERING_MAX

            steeringAngle = steeringAngle + STEERING_SMOOTHING * (
                targetSteeringAngle - steeringAngle
            )

            steeringServo.angle(steeringAngle)


        decision_text, motor_command = decide_movement(
            face_detected,
            distance
        )

        motors.set_state(motor_command)

        # FPS COUNTER
        timeEnd = time.time()
        timeElapsed = timeEnd - timeStart

        if timeElapsed > 0:
            fps = 0.9 * fps + 0.1 * (1 / timeElapsed)

        # Prints current status
        current_time = time.time()

        if current_time - last_lidar_print_time > LIDAR_PRINT_DELAY:
            print(
                "Face:",
                face_detected,
                "| Evidence Captured:",
                evidence_captured,
                "| Recording:",
                recording_started,
                "| Email Sent:",
                email_sent,
                "| Email Sending:",
                email_sending,
                "| Face Area:",
                int(face_area),
                "| Confidence:",
                round(face_confidence, 2),
                "| ErrorX:",
                int(errorX),
                "| ErrorY:",
                int(errorY),
                "| Pan:",
                int(panAngle),
                "| Tilt:",
                int(tiltAngle),
                "| Distance:",
                distance,
                "cm",
                "| Strength:",
                strength,
                "| Decision:",
                decision_text,
                "| Motor:",
                motor_command,
                "| FPS:",
                int(fps)
            )

            last_lidar_print_time = current_time


# Keyboard shut down
except KeyboardInterrupt:
    print("Keyboard interrupt detected.")

except Exception as e:
    print("An error occurred:")
    print(e)

finally:
    print("Shutting down safely...")

    stop_event.set()

    try:
        detector_thread.join(timeout=1.0)
    except Exception as e:
        print("Detector thread join warning:")
        print(e)

    if video_writer is not None:
        print("Releasing video writer...")
        video_writer.release()

    try:
        motors.stop()
    except Exception as e:
        print("Motor stop warning:")
        print(e)

    sleep(0.5)

    try:
        panServo.angle(0)
        tiltServo.angle(0)
        steeringServo.angle(0)
    except Exception as e:
        print("Servo center warning:")
        print(e)

    sleep(1.0)

    try:
        picam.stop()
        picam.close()
    except Exception as e:
        print("Camera close warning:")
        print(e)

    try:
        lidar.close()
    except Exception as e:
        print("LiDAR close warning:")
        print(e)

    cv2.destroyAllWindows()

    print("Shutdown complete.")
