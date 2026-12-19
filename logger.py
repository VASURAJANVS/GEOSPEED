import csv
import os

from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

os.makedirs("logs", exist_ok=True)

filename = datetime.now(IST).strftime(
    "logs/Fardriver_%Y%m%d_%H%M%S.csv"
)

csv_file = open(filename, "w", newline="")

writer = csv.writer(csv_file)

writer.writerow([
    "Timestamp",
    "Voltage",
    "Current",
    "Power",
    "RPM",
    "Speed",
    "Torque",
    "ThrottleRaw",
    "ThrottlePercent",
    "MotorTemp",
    "ControllerTemp",
    "SOC",
    "Gear",
    "Regen"
])


def save(result):
    writer.writerow([
        datetime.now(IST).strftime(
            "%Y-%m-%d %H:%M:%S.%f"
        )[:-3],
        result.voltage,
        result.current,
        result.power,
        result.rpm,
        result.speed,
        result.torque,
        result.throttle_raw,
        result.throttle_percent,
        result.motor_temp,
        result.controller_temp,
        result.soc,
        result.gear,
        result.regen
    ])

    csv_file.flush()


def close():
    if not csv_file.closed:
        csv_file.close()