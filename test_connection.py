# Quick Connection Test for Unitree GO2
# Works via Internet (Remote Mode) - no need to be in robot's WiFi!

import asyncio
import sys
import os
import logging

# Fix Windows console encoding for emojis
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    os.system('chcp 65001 >nul 2>&1')

# Enable debug logging to see what's happening
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD, RTC_TOPIC

# Your credentials
SERIAL_NUMBER = "B42D4000O4SA3186"
EMAIL = "steffan.wolter55@gmail.com"
PASSWORD = "Test1234"

async def main():
    print("=" * 50)
    print("Unitree GO2 - Connection Test (Remote Mode)")
    print("=" * 50)
    print(f"\nConnecting to robot {SERIAL_NUMBER}...")
    print(f"Using account: {EMAIL}")
    
    # Remote Mode - via Unitree Cloud (robot must have internet!)
    conn = UnitreeWebRTCConnection(
        WebRTCConnectionMethod.Remote,
        serialNumber=SERIAL_NUMBER,
        username=EMAIL,
        password=PASSWORD
    )
    
    try:
        await conn.connect()
        print("SUCCESS! Connected to GO2!")
        print("\nRobot will now wave (Hello command)...")
        
        # Send Hello command
        await conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"], 
            {"api_id": SPORT_CMD["Hello"]}
        )
        
        print("Hello command sent!")
        print("\nConnection test successful!")
        print("Press Ctrl+C to exit...")
        
        # Keep connection alive
        await asyncio.sleep(3600)
        
    except Exception as e:
        print(f"\nERROR: {e}")
        print("\nTroubleshooting:")
        print("1. Are you connected to the robot's WiFi?")
        print("2. Is the robot turned on?")
        print("3. Try: Unitree_GO2_XXXX network")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nExited.")
        sys.exit(0)
