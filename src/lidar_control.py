# Authors: Jake, Yara, Bahara, Josh
# Class for LUNA Lidar

import serial


class TFLuna:
    """

    """

    def __init__(self, port="/dev/serial0", baudrate=115200, timeout=0):
        self.ser = serial.Serial(port, baudrate, timeout=timeout)

    def open(self):
        """
        Open serial port if it is not already open.
        """
        if self.ser.isOpen() == False:
            self.ser.open()

    def read_data(self):
        """
        Read one LiDAR data packet.

        Returns:
            distance, strength

        If no valid packet is available:
            None, None
        """
        counter = self.ser.in_waiting

        if counter > 8:
            bytes_serial = self.ser.read(9)
            self.ser.reset_input_buffer()

            if bytes_serial[0] == 0x59 and bytes_serial[1] == 0x59:
                distance = bytes_serial[2] + bytes_serial[3] * 256
                strength = bytes_serial[4] + bytes_serial[5] * 256

                return distance, strength

        return None, None

    def close(self):
        """
        Close serial port.
        """
        self.ser.close()

