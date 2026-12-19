"""
FarDriver live speed monitor + warning
Requires: bleak, and the existing decoder.py and logger.py in the same folder.

This is a WARNING-ONLY monitor. It does not send commands to the controller
or change motor output.
"""

import asyncio
import time

from bleak import BleakScanner, BleakClient
from decoder import decode
from logger import save, close

DEVICE_NAME = "YuanQuFOC750"
CHAR_UUID = "0000ffec-0000-1000-8000-00805f9b34fb"

# TEMPORARY TEST LIMIT ONLY.
# Change this manually for standalone testing. Later the GeoSpeed webpage
# will send the active GPS-zone limit to this monitor.
SPEED_LIMIT_KMH = 10.0

# Avoid a warning for a very brief noisy reading.
OVER_LIMIT_CONFIRM_SECONDS = 1.5
CLEAR_BELOW_LIMIT_KMH = 1.0
ALERT_REPEAT_SECONDS = 5.0
DISPLAY_INTERVAL_SECONDS = 0.5

over_limit_since = None
last_alert_time = 0.0
last_display_time = 0.0
last_speed = 0.0


def beep_warning():
    """Windows warning beep; fall back to terminal bell elsewhere."""
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except Exception:
        print("\a", end="", flush=True)


def notification_handler(characteristic, data):
    global over_limit_since
    global last_alert_time
    global last_display_time
    global last_speed

    result = decode(bytearray(data))
    if result is None:
        return

    now = time.monotonic()
    speed = max(0.0, float(result.speed))
    last_speed = speed

    # Keep the existing CSV logging of decoded controller parameters.
    save(result)

    if now - last_display_time >= DISPLAY_INTERVAL_SECONDS:
        print(
            f"Speed: {speed:5.1f} km/h | "
            f"Limit: {SPEED_LIMIT_KMH:.1f} km/h | "
            f"Voltage: {result.voltage:.1f} V | "
            f"Current: {result.current:.1f} A | "
            f"RPM: {result.rpm:.0f} | SOC: {result.soc}%"
        )
        last_display_time = now

    if speed > SPEED_LIMIT_KMH:
        if over_limit_since is None:
            over_limit_since = now

        confirmed = (now - over_limit_since) >= OVER_LIMIT_CONFIRM_SECONDS
        can_repeat = (now - last_alert_time) >= ALERT_REPEAT_SECONDS

        if confirmed and can_repeat:
            print(
                f"\nWARNING: SPEED ABOVE DEMO LIMIT! "
                f"{speed:.1f} km/h > {SPEED_LIMIT_KMH:.1f} km/h\n"
            )
            beep_warning()
            last_alert_time = now
    elif speed <= SPEED_LIMIT_KMH - CLEAR_BELOW_LIMIT_KMH:
        over_limit_since = None


async def main():
    print("EV GeoSpeed - FarDriver live speed monitor")
    print("WARNING ONLY: this program does not control the motor.")
    print(f"Temporary test speed limit: {SPEED_LIMIT_KMH:.1f} km/h")
    print("Close/disconnect the FarDriver phone app before connecting here.")
    print("\nSearching for FarDriver...")

    device = await BleakScanner.find_device_by_name(
        DEVICE_NAME,
        timeout=15
    )

    if device is None:
        print("FarDriver not found. Check controller power and Bluetooth.")
        return

    print(f"Found: {device.name} ({device.address})")

    try:
        async with BleakClient(device) as client:
            if not client.is_connected:
                print("Bluetooth connection failed.")
                return

            print("Connected. Waiting for controller notifications...")
            await client.start_notify(CHAR_UUID, notification_handler)
            print("Live monitoring started. Press Ctrl+C to stop.\n")

            while client.is_connected:
                await asyncio.sleep(1)

            print("FarDriver disconnected.")
    finally:
        close()
        print("\nCSV log closed. Check the logs folder.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopping monitor...")
    finally:
        close()
