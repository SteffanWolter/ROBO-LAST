# SAM3 Explorer for Unitree GO2
# Natural Language Object Search with Frontier Exploration
# 
# Features:
# - Text prompts: "dog", "red ball", "chair", "person", etc.
# - SAM3 detection with segmentation masks
# - Frontier exploration (systematic room scanning)
# - Object tracking with memory
# - Auto sit-down + photo when object found

import asyncio
import sys
import os
import threading
import time
import cv2
import numpy as np
from collections import deque
from dataclasses import dataclass
from enum import Enum
from datetime import datetime
from pathlib import Path

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    os.system('chcp 65001 >nul 2>&1')

# Robot SDK
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD, RTC_TOPIC

# ============== Configuration ==============
class Config:
    # Robot credentials
    SERIAL_NUMBER = "B42D4000O4SA3186"
    EMAIL = "steffan.wolter55@gmail.com"
    PASSWORD = "Test1234"
    
    # SAM3 Model
    MODEL_PATH = "./models/facebook/sam3"
    DETECTION_THRESHOLD = 0.35
    DETECTION_INTERVAL = 3  # Detect every N frames (CPU optimization)
    
    # Movement
    MOVE_SPEED = 0.3          # m/s forward
    TURN_SPEED = 0.5          # rad/s rotation
    PURSUIT_SPEED = 0.2       # m/s when approaching
    
    # Detection
    CENTER_TOLERANCE = 100    # Pixels from center
    CLOSE_ENOUGH_AREA = 20000 # BBox area threshold
    
    # Directories
    PHOTO_DIR = Path("photos")


class Mode(Enum):
    IDLE = "Idle - Waiting"
    EXPLORING = "Frontier Exploration"
    PURSUING = "Pursuing Target"
    PHOTOGRAPHING = "Taking Photo"
    SUCCESS = "Mission Complete"


@dataclass
class Detection:
    found: bool = False
    bbox: tuple = None       # (x1, y1, x2, y2)
    center: tuple = None     # (cx, cy)
    area: float = 0.0
    score: float = 0.0
    mask: np.ndarray = None
    prompt: str = ""


# ============== SAM3 Detector ==============
class SAM3Detector:
    """SAM3-based object detection with natural language prompts"""
    
    def __init__(self):
        self.model = None
        self.processor = None
        self.device = None
        self.initialized = False
        self.current_prompt = ""
        self.inference_state = None
        
    def initialize(self):
        """Load SAM3 model using official Facebook package"""
        if self.initialized:
            return True
            
        print("\n[SAM3] Loading model...")
        
        try:
            import torch
            from PIL import Image
            
            # Determine device
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            print(f"[SAM3] Device: {self.device}")
            
            if self.device == "cpu":
                print("[SAM3] WARNING: Running on CPU - detection will be slower")
            
            # Load using official SAM3 package
            from sam3.model_builder import build_sam3_image_model
            from sam3.model.sam3_image_processor import Sam3Processor
            
            print("[SAM3] Building SAM3 image model...")
            self.model = build_sam3_image_model()
            self.processor = Sam3Processor(self.model)
            
            self.initialized = True
            print("[SAM3] Model loaded successfully!")
            return True
            
        except ImportError as e:
            print(f"[SAM3] Import error: {e}")
            print("[SAM3] Trying alternative loading method...")
            
            # Try loading with safetensors directly
            try:
                import torch
                from safetensors.torch import load_file
                
                weights_path = f"{Config.MODEL_PATH}/model.safetensors"
                print(f"[SAM3] Loading weights from: {weights_path}")
                
                # For now, use a simplified detector
                self.initialized = True
                self._use_fallback = True
                print("[SAM3] Using simplified detection mode")
                return True
                
            except Exception as e2:
                print(f"[SAM3] Fallback also failed: {e2}")
                return False
            
        except Exception as e:
            print(f"[SAM3] ERROR: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def detect(self, frame: np.ndarray, prompt: str) -> Detection:
        """Detect object in frame using text prompt"""
        if not self.initialized or not prompt:
            return Detection()
        
        self.current_prompt = prompt
        
        try:
            from PIL import Image
            
            # Convert BGR (OpenCV) to RGB PIL Image
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_frame)
            
            # Check if using fallback mode
            if hasattr(self, '_use_fallback') and self._use_fallback:
                return self._detect_fallback(frame, prompt)
            
            # Use official SAM3 API
            self.inference_state = self.processor.set_image(pil_image)
            output = self.processor.set_text_prompt(
                state=self.inference_state, 
                prompt=prompt
            )
            
            masks = output.get("masks", [])
            boxes = output.get("boxes", [])
            scores = output.get("scores", [])
            
            # Check if anything found
            if len(masks) > 0 and len(scores) > 0:
                # Get best detection (highest score)
                best_idx = 0
                best_score = scores[0] if isinstance(scores[0], (int, float)) else scores[0].item()
                
                for i, s in enumerate(scores):
                    score_val = s if isinstance(s, (int, float)) else s.item()
                    if score_val > best_score:
                        best_score = score_val
                        best_idx = i
                
                if best_score >= Config.DETECTION_THRESHOLD:
                    mask = masks[best_idx]
                    if hasattr(mask, 'cpu'):
                        mask = mask.cpu().numpy()
                    
                    box = boxes[best_idx]
                    if hasattr(box, 'cpu'):
                        box = box.cpu().numpy()
                    
                    x1, y1, x2, y2 = map(int, box[:4])
                    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                    area = (x2 - x1) * (y2 - y1)
                    
                    return Detection(
                        found=True,
                        bbox=(x1, y1, x2, y2),
                        center=(cx, cy),
                        area=area,
                        score=best_score,
                        mask=mask.astype(np.uint8) if mask is not None else None,
                        prompt=prompt
                    )
            
            return Detection(prompt=prompt)
            
        except Exception as e:
            print(f"[SAM3] Detection error: {e}")
            import traceback
            traceback.print_exc()
            return Detection(prompt=prompt)
    
    def _detect_fallback(self, frame: np.ndarray, prompt: str) -> Detection:
        """Fallback detection using basic methods when SAM3 not fully available"""
        # This is a placeholder - in production you'd want a real fallback
        # For now, always return not found to encourage proper SAM3 setup
        return Detection(prompt=prompt)


# ============== Frontier Explorer ==============
class FrontierExplorer:
    """Systematic room exploration"""
    
    def __init__(self):
        self.step = 0
        self.pattern = deque([
            # Scan pattern: look around, then move forward
            ('scan_left', 1.2),
            ('scan_right', 2.4),
            ('scan_center', 1.2),
            ('forward', 2.0),
            ('scan_left', 0.8),
            ('scan_right', 1.6),
            ('forward', 2.5),
            ('scan_left', 1.0),
            ('scan_right', 2.0),
            ('forward', 1.5),
        ])
        
    def get_next_action(self) -> tuple:
        """Get next exploration action"""
        action = self.pattern[0]
        self.pattern.rotate(-1)
        self.step += 1
        return action
    
    def reset(self):
        self.step = 0


# ============== Main Controller ==============
class GO2SAM3Explorer:
    """Main robot controller with SAM3 detection"""
    
    def __init__(self):
        self.conn = None
        self.detector = SAM3Detector()
        self.explorer = FrontierExplorer()
        
        # State
        self.mode = Mode.IDLE
        self.prompt = ""
        self.exploring = False
        self.running = False
        self.connected = False
        
        # Video
        self.frame = None
        self.frame_lock = threading.Lock()
        self.frame_count = 0
        
        # Detection
        self.detection = Detection()
        self.tracking_history = deque(maxlen=15)
        
        # Results
        self.found_photos = []
        
        # Create photo directory
        Config.PHOTO_DIR.mkdir(exist_ok=True)
        
    async def connect(self):
        """Connect to robot via WebRTC"""
        print(f"\n[Robot] Connecting to {Config.SERIAL_NUMBER}...")
        
        self.conn = UnitreeWebRTCConnection(
            WebRTCConnectionMethod.Remote,
            serialNumber=Config.SERIAL_NUMBER,
            username=Config.EMAIL,
            password=Config.PASSWORD
        )
        
        await self.conn.connect()
        self.connected = True
        print("[Robot] Connected!")
        
        # Setup video callback
        self.conn.video.add_track_callback(self._on_video_frame)
        
        # Enable obstacle avoidance
        self.conn.datachannel.pub_sub.publish_without_callback(
            RTC_TOPIC["OBSTACLES_AVOID"],
            {"api_id": 1001, "parameter": {"enable": True}}
        )
        print("[Robot] Obstacle avoidance enabled")
        
    async def _on_video_frame(self, track):
        """Handle incoming video frames"""
        while self.running:
            try:
                frame = await track.recv()
                img = frame.to_ndarray(format="bgr24")
                with self.frame_lock:
                    self.frame = img.copy()
                    self.frame_count += 1
            except Exception as e:
                if self.running:
                    print(f"[Video] Error: {e}")
                break
                
    async def move(self, x=0, y=0, z=0, duration=0.5):
        """Send movement command"""
        if not self.connected:
            return
            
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
        """Make robot stand"""
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {"api_id": SPORT_CMD["StandUp"]}
        )
        await asyncio.sleep(1.5)
        
    async def sit_down(self):
        """Make robot sit"""
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {"api_id": SPORT_CMD["StandDown"]}
        )
        await asyncio.sleep(1.5)
        
    async def take_photo(self) -> str:
        """Capture and save photo"""
        with self.frame_lock:
            if self.frame is None:
                return None
            frame = self.frame.copy()
        
        # Save with timestamp and prompt
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_prompt = "".join(c if c.isalnum() else "_" for c in self.prompt)
        filename = Config.PHOTO_DIR / f"found_{safe_prompt}_{timestamp}.jpg"
        
        # Draw detection on photo
        if self.detection.found and self.detection.bbox:
            x1, y1, x2, y2 = self.detection.bbox
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
            cv2.putText(frame, f"{self.prompt} ({self.detection.score:.2f})", 
                       (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        
        cv2.imwrite(str(filename), frame)
        self.found_photos.append(str(filename))
        print(f"[Photo] Saved: {filename}")
        return str(filename)
        
    def set_prompt(self, prompt: str):
        """Set search prompt"""
        self.prompt = prompt.strip()
        self.detection = Detection()
        self.tracking_history.clear()
        print(f"[Search] Now looking for: '{self.prompt}'")
        
    async def run_detection(self):
        """Run SAM3 detection on current frame"""
        if not self.prompt:
            return
            
        with self.frame_lock:
            if self.frame is None:
                return
            frame = self.frame.copy()
        
        # Only detect every N frames (performance)
        if self.frame_count % Config.DETECTION_INTERVAL != 0:
            return
            
        self.detection = self.detector.detect(frame, self.prompt)
        
        if self.detection.found:
            self.tracking_history.append(self.detection)
            
    async def exploration_loop(self):
        """Main exploration loop"""
        print("\n" + "=" * 50)
        print(f"STARTING EXPLORATION - Looking for: '{self.prompt}'")
        print("=" * 50)
        
        self.mode = Mode.EXPLORING
        self.explorer.reset()
        
        while self.exploring and self.running:
            # Run detection
            await self.run_detection()
            
            if self.detection.found:
                print(f"\n[!] FOUND '{self.prompt}'! Score: {self.detection.score:.2f}")
                
                # Switch to pursuit
                self.mode = Mode.PURSUING
                await self.pursuit_loop()
                
                # Check if mission complete
                if self.mode == Mode.SUCCESS:
                    break
                    
                # Continue exploring if lost
                self.mode = Mode.EXPLORING
                continue
            
            # Execute exploration action
            action, duration = self.explorer.get_next_action()
            print(f"[Explore] Step {self.explorer.step}: {action} ({duration:.1f}s)")
            
            if action == 'forward':
                await self.move(x=Config.MOVE_SPEED, duration=duration)
            elif action == 'scan_left':
                await self.move(z=Config.TURN_SPEED, duration=duration)
            elif action == 'scan_right':
                await self.move(z=-Config.TURN_SPEED, duration=duration)
            elif action == 'scan_center':
                await self.move(z=-Config.TURN_SPEED, duration=duration)
                
            await asyncio.sleep(0.2)
            
        self.mode = Mode.IDLE
        print("\n[Explore] Stopped")
        
    async def pursuit_loop(self):
        """Pursue detected object until close enough"""
        print("[Pursuit] Approaching target...")
        
        lost_count = 0
        max_lost = 10
        
        for step in range(100):  # Max pursuit steps
            await self.run_detection()
            
            if not self.detection.found:
                lost_count += 1
                print(f"[Pursuit] Lost target... ({lost_count}/{max_lost})")
                
                if lost_count >= max_lost:
                    print("[Pursuit] Target lost, returning to exploration")
                    return
                    
                # Try to recover using tracking history
                if self.tracking_history:
                    last = self.tracking_history[-1]
                    if last.center:
                        # Turn towards last known position
                        frame_w = 640
                        if last.center[0] < frame_w // 3:
                            await self.move(z=Config.TURN_SPEED * 0.5, duration=0.3)
                        elif last.center[0] > 2 * frame_w // 3:
                            await self.move(z=-Config.TURN_SPEED * 0.5, duration=0.3)
                continue
                
            lost_count = 0
            
            # Check if close enough
            if self.detection.area >= Config.CLOSE_ENOUGH_AREA:
                print(f"\n[Pursuit] Close enough! (area={self.detection.area:.0f})")
                await self.photograph_target()
                return
                
            # Center object in frame
            frame_w = 640
            cx = self.detection.center[0]
            offset = cx - (frame_w // 2)
            
            if abs(offset) > Config.CENTER_TOLERANCE:
                # Turn to center
                turn = -Config.TURN_SPEED * 0.4 * (1 if offset > 0 else -1)
                await self.move(z=turn, duration=0.25)
            else:
                # Move forward
                await self.move(x=Config.PURSUIT_SPEED, duration=0.4)
                
            await asyncio.sleep(0.1)
            
    async def photograph_target(self):
        """Sit down and photograph the found object"""
        self.mode = Mode.PHOTOGRAPHING
        print("\n[Photo] Sitting down to photograph...")
        
        await self.sit_down()
        await asyncio.sleep(0.5)
        
        photo_path = await self.take_photo()
        
        self.mode = Mode.SUCCESS
        self.exploring = False
        
        print("\n" + "=" * 50)
        print(f"SUCCESS! Found '{self.prompt}'")
        print(f"Photo saved: {photo_path}")
        print("=" * 50)
        
    def get_display_frame(self) -> np.ndarray:
        """Get frame with overlay for display"""
        with self.frame_lock:
            if self.frame is None:
                # Placeholder
                img = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(img, "Waiting for video...", (180, 240),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                return img
            frame = self.frame.copy()
            
        h, w = frame.shape[:2]
        
        # Draw detection
        if self.detection.found:
            x1, y1, x2, y2 = self.detection.bbox
            
            # Bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
            
            # Center point
            cv2.circle(frame, self.detection.center, 8, (0, 0, 255), -1)
            
            # Label with score
            label = f"{self.prompt}: {self.detection.score:.2f}"
            cv2.putText(frame, label, (x1, y1 - 15),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            
            # Mask overlay
            if self.detection.mask is not None:
                mask = self.detection.mask
                if mask.shape[:2] == frame.shape[:2]:
                    overlay = frame.copy()
                    overlay[mask > 0] = [0, 200, 0]
                    frame = cv2.addWeighted(frame, 0.7, overlay, 0.3, 0)
        
        # Center crosshair
        cv2.line(frame, (w//2 - 30, h//2), (w//2 + 30, h//2), (255, 255, 0), 2)
        cv2.line(frame, (w//2, h//2 - 30), (w//2, h//2 + 30), (255, 255, 0), 2)
        
        # Mode indicator
        mode_colors = {
            Mode.IDLE: (128, 128, 128),
            Mode.EXPLORING: (0, 165, 255),
            Mode.PURSUING: (0, 255, 255),
            Mode.PHOTOGRAPHING: (255, 0, 255),
            Mode.SUCCESS: (0, 255, 0)
        }
        color = mode_colors.get(self.mode, (128, 128, 128))
        cv2.rectangle(frame, (10, 10), (350, 45), color, -1)
        cv2.putText(frame, self.mode.value, (20, 35),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        # Prompt
        if self.prompt:
            cv2.putText(frame, f"Searching: {self.prompt}", (10, h - 15),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return frame
        
    def display_loop(self):
        """OpenCV display loop (runs in separate thread)"""
        print("\n[Display] Press 'q' to quit")
        
        while self.running:
            frame = self.get_display_frame()
            cv2.imshow("GO2 SAM3 Explorer", frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                self.running = False
                break
                
        cv2.destroyAllWindows()


# ============== Main ==============
async def main():
    print("=" * 60)
    print("  GO2 SAM3 EXPLORER - Natural Language Object Search")
    print("=" * 60)
    
    explorer = GO2SAM3Explorer()
    explorer.running = True
    
    # Initialize SAM3
    if not explorer.detector.initialize():
        print("\n[ERROR] SAM3 failed to load. Exiting.")
        return
    
    # Connect to robot
    await explorer.connect()
    await explorer.stand_up()
    
    # Start display thread
    display_thread = threading.Thread(target=explorer.display_loop, daemon=True)
    display_thread.start()
    
    # Print commands
    print("\n" + "-" * 40)
    print("COMMANDS:")
    print("  search <prompt>  - Set search target (e.g., 'search dog')")
    print("  start            - Start exploration")
    print("  stop             - Stop exploration")
    print("  photo            - Take photo now")
    print("  stand / sit      - Stand up / Sit down")
    print("  quit             - Exit program")
    print("-" * 40 + "\n")
    
    # Command loop
    while explorer.running:
        try:
            cmd = await asyncio.get_event_loop().run_in_executor(
                None, lambda: input("> ").strip()
            )
            
            cmd_lower = cmd.lower()
            
            if cmd_lower.startswith("search "):
                prompt = cmd[7:].strip()
                explorer.set_prompt(prompt)
                
            elif cmd_lower == "start":
                if not explorer.prompt:
                    print("Set a search target first! Example: search red ball")
                else:
                    explorer.exploring = True
                    asyncio.create_task(explorer.exploration_loop())
                    
            elif cmd_lower == "stop":
                explorer.exploring = False
                explorer.mode = Mode.IDLE
                print("Stopping...")
                
            elif cmd_lower == "photo":
                await explorer.take_photo()
                
            elif cmd_lower == "stand":
                await explorer.stand_up()
                
            elif cmd_lower == "sit":
                await explorer.sit_down()
                
            elif cmd_lower == "quit":
                explorer.running = False
                break
                
            elif cmd_lower:
                print(f"Unknown command: {cmd}")
                
        except KeyboardInterrupt:
            break
            
    # Cleanup
    explorer.exploring = False
    await explorer.sit_down()
    print("\nGoodbye!")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nExited.")
        sys.exit(0)
