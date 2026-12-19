from dataclasses import dataclass

# ==========================================================
# Flash Address Table (FarDriver)
# ==========================================================

flash_read_addr = [
    0xE2, 0xE8, 0xEE, 0xE4, 0x06, 0x0C, 0x12,
    0xE2, 0xE8, 0xEE, 0x18, 0x1E, 0x24, 0x2A,
    0xE2, 0xE8, 0xEE, 0x30, 0x5D, 0x63, 0x69,
    0xE2, 0xE8, 0xEE, 0x7C, 0x82, 0x88, 0x8E,
    0xE2, 0xE8, 0xEE, 0x94, 0x9A, 0xA0, 0xA6,
    0xE2, 0xE8, 0xEE, 0xAC, 0xB2, 0xB8, 0xBE,
    0xE2, 0xE8, 0xEE, 0xC4, 0xCA, 0xD0,
    0xE2, 0xE8, 0xEE, 0xD6, 0xDC, 0xF4, 0xFA
]

# ==========================================================
# Throttle Candidate Configuration
# ==========================================================

THROTTLE_ADDRESS = 0xE8
THROTTLE_BYTE_INDEX = 10

# Provisional calibration limits from your probe.
# Verify these against released and fully-open throttle readings.
THROTTLE_MIN = 0
THROTTLE_MAX = 214

# ==========================================================
# Data Structure
# ==========================================================

@dataclass
class ControllerData:
    voltage: float = 0.0
    current: float = 0.0
    power: float = 0.0
    torque: float = 0.0

    rpm: float = 0.0
    raw_rpm: int = 0
    speed: float = 0.0

    gear: int = 0

    controller_temp: int = 0
    motor_temp: int = 0

    soc: int = 0
    regen: bool = False

    throttle_raw: int = 0
    throttle_percent: float = 0.0


controller = ControllerData()

# ==========================================================
# CRC
# ==========================================================

def verify_crc(packet):
    if len(packet) != 16:
        return False

    crc = 0x7F3C

    for i in range(14):
        crc ^= packet[i]

        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1

    packet_crc = packet[14] | (packet[15] << 8)

    return crc == packet_crc

# ==========================================================
# Helpers
# ==========================================================

def int16(lo, hi):
    value = (hi << 8) | lo

    if value >= 32768:
        value -= 65536

    return value

# ==========================================================
# Decode Packet
# ==========================================================

def decode(packet):
    global controller

    if not verify_crc(packet):
        return None

    packet_id = packet[1] & 0x3F

    if packet_id >= len(flash_read_addr):
        return None

    address = flash_read_addr[packet_id]
    d = packet[2:14]

    # E2: existing fields
    if address == 0xE2:
        controller.gear = ((d[0] >> 2) & 0b11) + 1
        controller.raw_rpm = int16(d[6], d[7])

    # E8: voltage, current and throttle candidate
    elif address == 0xE8:
        controller.voltage = (
            d[0] | (d[1] << 8)
        ) / 10.0

        controller.current = int16(d[4], d[5]) / 4.0
        controller.regen = controller.current < 0

        # Suspected throttle field: payload byte 10
        controller.throttle_raw = d[THROTTLE_BYTE_INDEX]

        span = THROTTLE_MAX - THROTTLE_MIN

        if span > 0:
            percentage = (
                (controller.throttle_raw - THROTTLE_MIN)
                / span
            ) * 100.0

            controller.throttle_percent = max(
                0.0,
                min(100.0, percentage)
            )

    # D6: controller temperature
    elif address == 0xD6:
        controller.controller_temp = int16(d[10], d[11])

    # F4: motor temperature and SOC
    elif address == 0xF4:
        controller.motor_temp = int16(d[0], d[1])
        controller.soc = d[3]

    # Derived values
    WHEEL_CIRC = 1.356
    REDUCTION_RATIO = 3.21

    controller.rpm = controller.raw_rpm

    controller.speed = (
        controller.rpm * WHEEL_CIRC * 60 / 1000
    ) / REDUCTION_RATIO

    controller.power = controller.voltage * controller.current

    # This is not validated mechanical shaft torque.
    # Do not use it as a measured motor torque.
    TOTAL_EFFICIENCY = 0.85  # Illustrative assumption; requires validation

    controller.mechanical_power = (
        TOTAL_EFFICIENCY * controller.power
    )

    if abs(controller.rpm) > 1:
        controller.torque = (
            9.55 * controller.mechanical_power
            / abs(controller.rpm)
        )
    else:
        controller.torque= 0.0

    return controller