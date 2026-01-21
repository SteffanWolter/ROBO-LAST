# LIDAR Test for Unitree GO2
# Works via Internet (Remote Mode) - no need to be in robot's WiFi!

import asyncio
import sys
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection, WebRTCConnectionMethod

# Your credentials
SERIAL_NUMBER = "B42D4000O4SA3186"
EMAIL = "steffan.wolter55@gmail.com"
PASSWORD = "Test1234"

async def main():
    print("=" * 50)
    print("Unitree GO2 - LIDAR Test (Remote Mode)")
    print("=" * 50)
    print(f"\nConnecting to robot {SERIAL_NUMBER}...")
    
    # Remote Mode - via Unitree Cloud
    conn = UnitreeWebRTCConnection(
        WebRTCConnectionMethod.Remote,
        serialNumber=SERIAL_NUMBER,
        username=EMAIL,
        password=PASSWORD
    )
    
    try:
        await conn.connect()
        print("SUCCESS! Connected to GO2!")
        
        # Disable traffic saving for full data
        await conn.datachannel.disableTrafficSaving(True)
        
        # Set decoder
        conn.datachannel.set_decoder(decoder_type='libvoxel')
        
        # Turn LIDAR on
        print("\nTurning LIDAR on...")
        conn.datachannel.pub_sub.publish_without_callback("rt/utlidar/switch", "on")
        
        # Counter for messages
        message_count = [0]
        
        # Callback for LIDAR data
        def lidar_callback(message):
            message_count[0] += 1
            data = message.get("data", {}).get("data", {})
            point_count = data.get("point_count", 0) if isinstance(data, dict) else "N/A"
            print(f"LIDAR Message #{message_count[0]}: {point_count} points")
        
        # Subscribe to LIDAR
        print("Subscribing to LIDAR data...\n")
        conn.datachannel.pub_sub.subscribe("rt/utlidar/voxel_map_compressed", lidar_callback)
        
        print("Receiving LIDAR data! Press Ctrl+C to stop.\n")
        
        # Keep alive
        await asyncio.sleep(3600)
        
    except Exception as e:
        print(f"\nERROR: {e}")
        print("\nMake sure you're connected to the robot's WiFi!")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)
