# Simple Explorer for Unitree GO2
# Works without ML models - uses color detection
# Later upgradeable to YOLO/SAM3

import asyncio
import sys
import os
import threading
import time
import cv2
import numpy as np
from collections import deque
from enum import Enum

# Fix Windows encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    os.system('chcp 65001 >nul 2>&1')

from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD, RTC_TOPIC

# Credentials
SERIAL_NUMBER = "B42D4000O4SA3186"
EMAIL = "steffan.wolter55@gmail.com"
PASSWORD = "Test1234"


class Mode(Enum):
    IDLE = "Idle"
    EXPLORING = "Exploring"
    PURSUING = "Pursuing"
    PHOTO = "Photo"


class SimpleExplorer:
    def __init__(self):
        self.conn = None
        self.mode = Mode.IDLE
        self.target_color = None  # HSV range to search for
        self.current_frame = None
        self.frame_lock = threading.Lock()
        self.running = False
        self.exploring = False
        self.detection = None
        
        # Create photo directory
        os.makedirs("photos", exist_ok=True)
        
    async def connect(self):
        """Connect to robot"""
        print(f"Connecting to {SERIAL_NUMBER}...")
        self.conn = UnitreeWebRTCConnection(
            WebRTCConnectionMethod.Remote,
            serialNumber=SERIAL_NUMBER,
            username=EMAIL,
            password=PASSWORD
        )
        await self.conn.connect()
        print("Connected!")
        
        # Setup video callback
        self.conn.video.add_track_callback(self._video_callback)
        
        # Enable obstacle avoidance
        self.conn.datachannel.pub_sub.publish_without_callback(
            RTC_TOPIC["OBSTACLES_AVOID"],
            {"api_id": 1001, "parameter": {"enable": True}}
        )
        
    async def _video_callback(self, track):
        """Handle video frames"""
        while self.running:
            try:
                frame = await track.recv()
                img = frame.to_ndarray(format="bgr24")
                with self.frame_lock:
                    self.current_frame = img.copy()
            except:
                break
                
    def set_color_target(self, color_name):
        """Set target color to search for"""
        colors = {
            "red": ((0, 100, 100), (10, 255, 255)),       # Red
            "blue": ((100, 100, 100), (130, 255, 255)),   # Blue
            "green": ((40, 100, 100), (80, 255, 255)),    # Green
            "yellow": ((20, 100, 100), (40, 255, 255)),   # Yellow
            "orange": ((10, 100, 100), (20, 255, 255)),   # Orange
            "pink": ((140, 100, 100), (170, 255, 255)),   # Pink
        }
        if color_name.lower() in colors:
            self.target_color = colors[color_name.lower()]
            print(f"Now searching for: {color_name}")
            return True
        else:
            print(f"Unknown color. Available: {', '.join(colors.keys())}")
            return False
            
    def detect_color(self, frame):
        """Detect target color in frame"""
        if self.target_color is None:
            return None
            
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.target_color[0], self.target_color[1])
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contours:
            # Get largest contour
            largest = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest)
            
            if area > 500:  # Minimum area threshold
                x, y, w, h = cv2.boundingRect(largest)
                cx, cy = x + w // 2, y + h // 2
                return {
                    "bbox": (x, y, x + w, y + h),
                    "center": (cx, cy),
                    "area": area
                }
        return None
        
    async def move(self, x=0, y=0, z=0, duration=0.5):
        """Send movement command"""
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {"api_id": SPORT_CMD["Move"], "parameter": {"x": x, "y": y, "z": z}}
        )
        await asyncio.sleep(duration)
        # Stop
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {"api_id": SPORT_CMD["Move"], "parameter": {"x": 0, "y": 0, "z": 0}}
        )
        
    async def stand_up(self):
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"], {"api_id": SPORT_CMD["StandUp"]}
        )
        await asyncio.sleep(1)
        
    async def sit_down(self):
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"], {"api_id": SPORT_CMD["StandDown"]}
        )
        await asyncio.sleep(1)
        
    async def take_photo(self):
        """Save current frame"""
        with self.frame_lock:
            if self.current_frame is not None:
                filename = f"photos/photo_{int(time.time())}.jpg"
                cv2.imwrite(filename, self.current_frame)
                print(f"Photo saved: {filename}")
                return filename
        return None
        
    async def explore(self):
        """Frontier exploration loop"""
        print("\n=== EXPLORATION STARTED ===")
        self.mode = Mode.EXPLORING
        
        # Scan pattern
        pattern = deque([
            ("left", 1.0), ("right", 2.0), ("center", 1.0),
            ("forward", 1.5), ("left", 0.8), ("right", 1.6), ("forward", 2.0)
        ])
        
        step = 0
        while self.exploring and self.running:
            step += 1
            
            # Check for target
            with self.frame_lock:
                if self.current_frame is not None:
                    self.detection = self.detect_color(self.current_frame)
                    
            if self.detection:
                print(f"\n[!] TARGET FOUND! Area: {self.detection['area']}")
                self.mode = Mode.PURSUING
                await self.pursue()
                
                if not self.exploring:
                    break
                self.mode = Mode.EXPLORING
                continue
                
            # Execute exploration step
            action, duration = pattern[0]
            pattern.rotate(-1)
            
            print(f"Step {step}: {action} ({duration}s)")
            
            if action == "forward":
                await self.move(x=0.3, duration=duration)
            elif action == "left":
                await self.move(z=0.5, duration=duration)
            elif action == "right":
                await self.move(z=-0.5, duration=duration)
            elif action == "center":
                await self.move(z=-0.5, duration=duration)
                
            await asyncio.sleep(0.3)
            
        self.mode = Mode.IDLE
        print("=== EXPLORATION STOPPED ===")
        
    async def pursue(self):
        """Go to detected object"""
        print("Approaching target...")
        
        for _ in range(30):  # Max pursuit steps
            with self.frame_lock:
                if self.current_frame is not None:
                    self.detection = self.detect_color(self.current_frame)
                    
            if not self.detection:
                print("Lost target!")
                return
                
            h, w = 480, 640  # Assume standard size
            cx, cy = self.detection["center"]
            area = self.detection["area"]
            
            # Close enough?
            if area > 15000:
                print("Close enough! Taking photo...")
                self.mode = Mode.PHOTO
                await self.sit_down()
                await self.take_photo()
                self.exploring = False
                return
                
            # Turn to center object
            center_offset = cx - (w // 2)
            if abs(center_offset) > 50:
                turn = -0.3 if center_offset > 0 else 0.3
                await self.move(z=turn, duration=0.3)
            else:
                await self.move(x=0.25, duration=0.5)
                
            await asyncio.sleep(0.1)
            
    def display_loop(self):
        """Display video with overlay"""
        print("\nPress 'q' to quit display")
        
        while self.running:
            with self.frame_lock:
                if self.current_frame is None:
                    time.sleep(0.1)
                    continue
                frame = self.current_frame.copy()
                
            # Draw detection
            if self.detection:
                x1, y1, x2, y2 = self.detection["bbox"]
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
                cv2.circle(frame, self.detection["center"], 5, (0, 0, 255), -1)
                
            # Mode indicator
            colors = {Mode.IDLE: (128, 128, 128), Mode.EXPLORING: (0, 165, 255),
                      Mode.PURSUING: (0, 255, 0), Mode.PHOTO: (255, 0, 255)}
            cv2.rectangle(frame, (10, 10), (200, 40), colors[self.mode], -1)
            cv2.putText(frame, self.mode.value, (20, 32),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            cv2.imshow("GO2 Explorer", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                self.running = False
                break
                
        cv2.destroyAllWindows()


async def main():
    print("=" * 50)
    print("GO2 Simple Explorer")
    print("=" * 50)
    print("\nCommands:")
    print("  color <name>  - Set target (red/blue/green/yellow/orange/pink)")
    print("  explore       - Start exploration")
    print("  stop          - Stop exploration")
    print("  stand         - Stand up")
    print("  sit           - Sit down")
    print("  photo         - Take photo")
    print("  trick <name>  - Do trick (Hello, Dance1, etc.)")
    print("  quit          - Exit")
    print()
    
    explorer = SimpleExplorer()
    explorer.running = True
    
    await explorer.connect()
    await explorer.stand_up()
    
    # Start display in background
    display_thread = threading.Thread(target=explorer.display_loop, daemon=True)
    display_thread.start()
    
    # Command loop
    while explorer.running:
        try:
            cmd = await asyncio.get_event_loop().run_in_executor(
                None, lambda: input("\n> ").strip().lower()
            )
            
            if cmd.startswith("color "):
                color = cmd.split(" ", 1)[1]
                explorer.set_color_target(color)
                
            elif cmd == "explore":
                explorer.exploring = True
                asyncio.create_task(explorer.explore())
                
            elif cmd == "stop":
                explorer.exploring = False
                print("Stopping...")
                
            elif cmd == "stand":
                await explorer.stand_up()
                
            elif cmd == "sit":
                await explorer.sit_down()
                
            elif cmd == "photo":
                await explorer.take_photo()
                
            elif cmd.startswith("trick "):
                trick = cmd.split(" ", 1)[1].title()
                if trick in SPORT_CMD:
                    await explorer.conn.datachannel.pub_sub.publish_request_new(
                        RTC_TOPIC["SPORT_MOD"], {"api_id": SPORT_CMD[trick]}
                    )
                    print(f"Doing {trick}!")
                else:
                    print(f"Unknown trick. Available: {', '.join(SPORT_CMD.keys())}")
                    
            elif cmd == "quit":
                explorer.running = False
                break
                
        except KeyboardInterrupt:
            break
            
    await explorer.sit_down()
    print("\nGoodbye!")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBye!")
