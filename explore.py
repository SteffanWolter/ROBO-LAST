# Frontier Exploration for Unitree GO2
# Uses built-in SLAM and obstacle avoidance

import asyncio
import sys
import os
import json
import numpy as np
from collections import deque

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    os.system('chcp 65001 >nul 2>&1')

from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD, RTC_TOPIC

# Credentials
SERIAL_NUMBER = "B42D4000O4SA3186"
EMAIL = "steffan.wolter55@gmail.com"
PASSWORD = "Test1234"

# Exploration settings
MOVE_SPEED = 0.3  # m/s forward
TURN_SPEED = 0.5  # rad/s rotation
EXPLORE_DURATION = 300  # seconds to explore

class FrontierExplorer:
    def __init__(self, conn):
        self.conn = conn
        self.grid_map = None
        self.robot_pose = None
        self.lidar_data = None
        self.is_exploring = False
        self.obstacles_detected = False
        
    async def start(self):
        """Start the exploration"""
        print("\n" + "=" * 50)
        print("FRONTIER EXPLORATION")
        print("=" * 50)
        
        # Enable obstacle avoidance
        print("\n[1/4] Enabling obstacle avoidance...")
        await self.enable_obstacle_avoidance()
        
        # Subscribe to data streams
        print("[2/4] Subscribing to sensor data...")
        await self.subscribe_to_data()
        
        # Start SLAM/Mapping
        print("[3/4] Starting SLAM mapping...")
        await self.start_mapping()
        
        # Begin exploration
        print("[4/4] Starting exploration...")
        self.is_exploring = True
        await self.explore_loop()
        
    async def enable_obstacle_avoidance(self):
        """Enable built-in obstacle avoidance"""
        try:
            # Turn on obstacle avoidance
            self.conn.datachannel.pub_sub.publish_without_callback(
                RTC_TOPIC["OBSTACLES_AVOID"],
                {"api_id": 1001, "parameter": {"enable": True}}
            )
            print("  -> Obstacle avoidance enabled")
        except Exception as e:
            print(f"  -> Warning: {e}")
            
    async def subscribe_to_data(self):
        """Subscribe to grid map, pose, and lidar data"""
        
        # Grid map callback
        def on_grid_map(msg):
            self.grid_map = msg.get("data", {})
            
        # Robot pose callback  
        def on_robot_pose(msg):
            self.robot_pose = msg.get("data", {})
            
        # LIDAR callback
        def on_lidar(msg):
            self.lidar_data = msg.get("data", {})
            
        # Subscribe to topics
        self.conn.datachannel.pub_sub.subscribe(RTC_TOPIC["GRID_MAP"], on_grid_map)
        self.conn.datachannel.pub_sub.subscribe(RTC_TOPIC["ROBOTODOM"], on_robot_pose)
        self.conn.datachannel.pub_sub.subscribe(RTC_TOPIC["ULIDAR_ARRAY"], on_lidar)
        
        # Turn on LIDAR
        self.conn.datachannel.pub_sub.publish_without_callback(
            RTC_TOPIC["ULIDAR_SWITCH"], "on"
        )
        
        print("  -> Subscribed to grid_map, robot_pose, lidar")
        await asyncio.sleep(1)
        
    async def start_mapping(self):
        """Start the SLAM mapping process"""
        try:
            # Send command to start mapping
            self.conn.datachannel.pub_sub.publish_without_callback(
                RTC_TOPIC["LIDAR_MAPPING_CMD"],
                {"command": "start_mapping"}
            )
            print("  -> SLAM mapping started")
        except Exception as e:
            print(f"  -> Note: Using default mapping ({e})")
            
    async def move(self, x=0, y=0, z=0, duration=0.5):
        """Send movement command"""
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {
                "api_id": SPORT_CMD["Move"],
                "parameter": {"x": x, "y": y, "z": z}
            }
        )
        await asyncio.sleep(duration)
        
        # Stop
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {
                "api_id": SPORT_CMD["Move"],
                "parameter": {"x": 0, "y": 0, "z": 0}
            }
        )
        
    async def explore_loop(self):
        """Main exploration loop - simple frontier-like behavior"""
        print("\n--- EXPLORING ---")
        print("Press Ctrl+C to stop\n")
        
        directions = deque(['forward', 'left', 'forward', 'right', 'forward', 'forward'])
        step_count = 0
        
        try:
            start_time = asyncio.get_event_loop().time()
            
            while self.is_exploring:
                elapsed = asyncio.get_event_loop().time() - start_time
                if elapsed > EXPLORE_DURATION:
                    print(f"\nExploration complete ({EXPLORE_DURATION}s)")
                    break
                    
                step_count += 1
                direction = directions[0]
                directions.rotate(-1)
                
                # Get current pose info
                pose_info = ""
                if self.robot_pose:
                    pos = self.robot_pose.get("position", {})
                    pose_info = f" | Pos: ({pos.get('x', 0):.1f}, {pos.get('y', 0):.1f})"
                
                print(f"Step {step_count}: {direction}{pose_info}")
                
                if direction == 'forward':
                    await self.move(x=MOVE_SPEED, duration=2.0)
                elif direction == 'left':
                    await self.move(z=TURN_SPEED, duration=1.5)
                elif direction == 'right':
                    await self.move(z=-TURN_SPEED, duration=1.5)
                    
                await asyncio.sleep(0.5)
                
        except asyncio.CancelledError:
            print("\nExploration cancelled")
        finally:
            # Stop the robot
            await self.move(x=0, y=0, z=0)
            print("Robot stopped")


async def main():
    print("=" * 50)
    print("Unitree GO2 - Frontier Explorer")
    print("=" * 50)
    print(f"\nConnecting to robot {SERIAL_NUMBER}...")
    
    conn = UnitreeWebRTCConnection(
        WebRTCConnectionMethod.Remote,
        serialNumber=SERIAL_NUMBER,
        username=EMAIL,
        password=PASSWORD
    )
    
    try:
        await conn.connect()
        print("SUCCESS! Connected to GO2!")
        
        # Create explorer and start
        explorer = FrontierExplorer(conn)
        await explorer.start()
        
    except Exception as e:
        print(f"\nERROR: {e}")
    finally:
        await conn.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped by user")
        sys.exit(0)
