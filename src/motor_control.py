# Authors: Jake, Yara, Bahara, Josh
# Class for DC Motors
from time import sleep
from fusion_hat.motor import Motor

# Class for DC MOTORS ONLY
class DCMotorController:
    """


    This class handles:
        - motor initialization
        - stopping motors
        - moving forward
        - startup boost
        - avoiding repeated motor commands every frame
    """

    def __init__(
        self,
        left_motor_port="M0",
        right_motor_port="M2",
        left_reversed=True,
        right_reversed=False,
        start_power=35,
        cruise_power=12,
        boost_time=0.15
    ):
        """
        Initialize both motors.

        left_motor_port:
            Motor port for left/back-left motor.

        right_motor_port:
            Motor port for right/back-right motor.

        left_reversed / right_reversed:
            Direction calibration.

        start_power:
            Short power burst to overcome static friction.

        cruise_power:
            Power used after the motor has started moving.

        boost_time:
            How long the startup boost lasts.
        """

        self.motor1 = Motor(left_motor_port, is_reversed=left_reversed)
        self.motor2 = Motor(right_motor_port, is_reversed=right_reversed)

        self.start_power = start_power
        self.cruise_power = cruise_power
        self.boost_time = boost_time

        self.current_state = "STOP"

    def stop(self):
        """
        Stop both motors.
        """
        self.motor1.stop()
        self.motor2.stop()
        self.current_state = "STOP"

    def forward(self):
        """
        Move forward with a startup boost, then cruise power.

        The boost helps prevent the motors from buzzing without spinning.
        """

        self.motor1.power(self.start_power)
        self.motor2.power(self.start_power)

        sleep(self.boost_time)

        self.motor1.power(self.cruise_power)
        self.motor2.power(self.cruise_power)

        self.current_state = "FORWARD"

    def set_state(self, new_state):
        """
        Change motor behavior only when the state changes.

        Valid states:
            "FORWARD"
            "STOP"
        """

        if new_state == self.current_state:
            return

        if new_state == "FORWARD":
            self.forward()

        elif new_state == "STOP":
            self.stop()

        else:
            self.stop()

    def startup_stop(self):
        """
        Force motors off during startup.
        """
        sleep(0.5)
        self.stop()

        sleep(0.5)
        self.stop()

        sleep(0.5)