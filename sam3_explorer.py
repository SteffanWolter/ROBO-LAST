# SAM3 Object Explorer for Unitree GO2
# Text-prompted object search with Frontier Exploration + Pursuit Mode

import asyncio
import sys
import os
import threading
import time
import queue
import numpy as np
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
from collections import deque
import cv2

# Fix Windows encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    os.system('chcp 65001 >nul 2>&1')

# Import robot SDK
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD, RTC_TOPIC

# Credentials
SERIAL_NUMBER = "B42D4000O4SA3186"
EMAIL = "steffan.wolter55@gmail.com"
PASSWORD = "Test1234"

# ============== Configuration ==============
class Config:
    # Movement speeds
    MOVE_SPEED = 0.3        # m/s forward
    TURN_SPEED = 0.5        # rad/s rotation
    PURSUIT_SPEED = 0.25    # m/s when approaching object
    
    # Detection thresholds
    SAM3_THRESHOLD = 0.4    # Confidence threshold for SAM3
    CENTER_TOLERANCE = 80   # Pixels from center to consider "centered"
    CLOSE_DISTANCE = 150    # BBox height to consider "close enough"
    
    # Exploration
    SCAN_DURATION = 2.0     # Seconds to scan in each direction
    FORWARD_DURATION = 1.5  # Seconds to move forward
    
    # Photo save path
    PHOTO_DIR = "captured_photos"


class RobotMode(Enum):
    IDLE = "Idle"
    EXPLORING = "Frontier Exploration"
    PURSUING = "Object Pursuit"
    PHOTO = "Taking Photo"


@dataclass
class DetectionResult:
    found: bool = False
    bbox: tuple = None      # (x1, y1, x2, y2)
    center: tuple = None    # (cx, cy)
    score: float = 0.0
    mask: np.ndarray = None


class SAM3Detector:
    """SAM3-based object detection with text prompts"""
    
    def __init__(self):
        self.model = None
        self.processor = None
        self.device = None
        self.current_prompt = ""
        self.initialized = False
        
    def initialize(self):
        """Load SAM3 model (lazy loading)"""
        if self.initialized:
            return True
            
        try:
            print("[SAM3] Loading model...")
            import torch
            from transformers import Sam3Processor, Sam3Model
            
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            print(f"[SAM3] Using device: {self.device}")
            
            self.model = Sam3Model.from_pretrained("facebook/sam3").to(self.device)
            self.processor = Sam3Processor.from_pretrained("facebook/sam3")
            
            self.initialized = True
            print("[SAM3] Model loaded successfully!")
            return True
            
        except ImportError:
            print("[SAM3] transformers not found. Install: pip install transformers torch")
            return False
        except Exception as e:
            print(f"[SAM3] Error loading model: {e}")
            return False
    
    def detect(self, frame: np.ndarray, prompt: str) -> DetectionResult:
        """Detect object in frame using text prompt"""
        if not self.initialized or not prompt:
            return DetectionResult()
        
        try:
            import torch
            from PIL import Image
            
            # Convert BGR to RGB PIL Image
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_frame)
            
            # Process with SAM3
            inputs = self.processor(
                images=pil_image, 
                text=prompt, 
                return_tensors="pt"
            ).to(self.device)
            
            with torch.no_grad():
                outputs = self.model(**inputs)
            
            # Post-process
            results = self.processor.post_process_instance_segmentation(
                outputs,
                threshold=Config.SAM3_THRESHOLD,
                mask_threshold=0.5,
                target_sizes=inputs.get("original_sizes").tolist()
            )[0]
            
            if len(results['masks']) > 0:
                # Get best detection (highest score)
                best_idx = results['scores'].argmax().item()
                mask = results['masks'][best_idx].cpu().numpy()
                box = results['boxes'][best_idx].cpu().numpy()  # x1, y1, x2, y2
                score = results['scores'][best_idx].item()
                
                x1, y1, x2, y2 = map(int, box)
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                
                return DetectionResult(
                    found=True,
                    bbox=(x1, y1, x2, y2),
                    center=(cx, cy),
                    score=score,
                    mask=mask
                )
            
            return DetectionResult()
            
        except Exception as e:
            print(f"[SAM3] Detection error: {e}")
            return DetectionResult()


class FrontierExplorer:
    """Efficient room exploration using frontier-based approach"""
    
    def __init__(self):
        # Exploration pattern: systematic scanning
        self.scan_pattern = deque([
            ('scan_left', 1.5),      # Scan left
            ('scan_right', 3.0),     # Scan right (past center)
            ('scan_center', 1.5),    # Return to center
            ('forward', 1.5),        # Move forward
            ('scan_left', 1.0),      # Quick left check
            ('scan_right', 2.0),     # Quick right check
            ('forward', 2.0),        # Move forward more
        ])
        self.current_step = 0
        self.total_steps = 0
        
    def get_next_action(self) -> tuple:
        """Get next exploration action: (action_type, duration)"""
        action = self.scan_pattern[0]
        self.scan_pattern.rotate(-1)
        self.current_step += 1
        self.total_steps += 1
        return action
    
    def reset(self):
        """Reset exploration state"""
        self.current_step = 0


class GO2Controller:
    """Main robot controller with exploration and pursuit"""
    
    def __init__(self):
        self.conn = None
        self.detector = SAM3Detector()
        self.explorer = FrontierExplorer()
        
        # State
        self.mode = RobotMode.IDLE
        self.current_prompt = ""
        self.exploration_enabled = False
        self.is_connected = False
        
        # Video
        self.current_frame = None
        self.frame_lock = threading.Lock()
        
        # Detection
        self.last_detection = DetectionResult()
        self.tracking_history = deque(maxlen=10)
        
        # Async loop
        self.loop = None
        self.running = False
        
        # Photo directory
        os.makedirs(Config.PHOTO_DIR, exist_ok=True)
        
    async def connect(self):
        """Connect to robot"""
        print(f"[Robot] Connecting to {SERIAL_NUMBER}...")
        
        self.conn = UnitreeWebRTCConnection(
            WebRTCConnectionMethod.Remote,
            serialNumber=SERIAL_NUMBER,
            username=EMAIL,
            password=PASSWORD
        )
        
        await self.conn.connect()
        self.is_connected = True
        print("[Robot] Connected!")
        
        # Setup video callback
        self.conn.video.add_track_callback(self._video_callback)
        
        # Enable obstacle avoidance
        self.conn.datachannel.pub_sub.publish_without_callback(
            RTC_TOPIC["OBSTACLES_AVOID"],
            {"api_id": 1001, "parameter": {"enable": True}}
        )
        
        return True
    
    async def _video_callback(self, track):
        """Handle incoming video frames"""
        while self.running:
            try:
                frame = await track.recv()
                img = frame.to_ndarray(format="bgr24")
                
                with self.frame_lock:
                    self.current_frame = img.copy()
                    
            except Exception as e:
                if self.running:
                    print(f"[Video] Error: {e}")
                break
    
    def get_frame_with_overlay(self) -> np.ndarray:
        """Get current frame with detection overlay"""
        with self.frame_lock:
            if self.current_frame is None:
                # Return placeholder
                placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(placeholder, "Waiting for video...", (180, 240),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                return placeholder
            
            frame = self.current_frame.copy()
        
        h, w = frame.shape[:2]
        
        # Draw detection if found
        if self.last_detection.found:
            x1, y1, x2, y2 = self.last_detection.bbox
            cx, cy = self.last_detection.center
            
            # Bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
            
            # Center point
            cv2.circle(frame, (cx, cy), 8, (0, 0, 255), -1)
            
            # Label
            label = f"{self.current_prompt}: {self.last_detection.score:.2f}"
            cv2.putText(frame, label, (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            
            # Draw mask overlay if available
            if self.last_detection.mask is not None:
                mask = self.last_detection.mask.astype(np.uint8)
                if mask.shape[:2] == frame.shape[:2]:
                    overlay = frame.copy()
                    overlay[mask > 0] = [0, 255, 0]
                    frame = cv2.addWeighted(frame, 0.7, overlay, 0.3, 0)
        
        # Draw center crosshair
        cv2.line(frame, (w//2 - 30, h//2), (w//2 + 30, h//2), (255, 255, 0), 2)
        cv2.line(frame, (w//2, h//2 - 30), (w//2, h//2 + 30), (255, 255, 0), 2)
        
        # Mode indicator
        mode_color = {
            RobotMode.IDLE: (128, 128, 128),
            RobotMode.EXPLORING: (0, 165, 255),
            RobotMode.PURSUING: (0, 255, 0),
            RobotMode.PHOTO: (255, 0, 255)
        }
        cv2.rectangle(frame, (10, 10), (300, 50), mode_color[self.mode], -1)
        cv2.putText(frame, f"Mode: {self.mode.value}", (20, 38),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        # Prompt indicator
        if self.current_prompt:
            cv2.putText(frame, f"Searching: {self.current_prompt}", (10, h - 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return frame
    
    async def move(self, x=0, y=0, z=0, duration=0.5):
        """Send movement command"""
        if not self.is_connected:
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
        """Make robot stand up"""
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {"api_id": SPORT_CMD["StandUp"]}
        )
        await asyncio.sleep(1)
    
    async def sit_down(self):
        """Make robot sit down"""
        await self.conn.datachannel.pub_sub.publish_request_new(
            RTC_TOPIC["SPORT_MOD"],
            {"api_id": SPORT_CMD["StandDown"]}
        )
        await asyncio.sleep(1)
    
    async def take_photo(self) -> str:
        """Capture and save photo"""
        with self.frame_lock:
            if self.current_frame is None:
                return None
            frame = self.current_frame.copy()
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{Config.PHOTO_DIR}/photo_{self.current_prompt}_{timestamp}.jpg"
        cv2.imwrite(filename, frame)
        print(f"[Photo] Saved: {filename}")
        return filename
    
    async def exploration_loop(self):
        """Main exploration loop"""
        print("[Exploration] Starting frontier exploration...")
        
        while self.running and self.exploration_enabled:
            # Check for object
            if self.current_frame is not None and self.current_prompt:
                with self.frame_lock:
                    frame = self.current_frame.copy()
                
                # Detect object
                detection = self.detector.detect(frame, self.current_prompt)
                self.last_detection = detection
                
                if detection.found:
                    print(f"[Detection] Found '{self.current_prompt}'! Score: {detection.score:.2f}")
                    self.tracking_history.append(detection)
                    
                    # Switch to pursuit mode
                    self.mode = RobotMode.PURSUING
                    await self.pursuit_mode()
                    
                    # After pursuit, check if still exploring
                    if not self.exploration_enabled:
                        break
                    self.mode = RobotMode.EXPLORING
                    continue
            
            # No object found - continue exploration
            self.mode = RobotMode.EXPLORING
            action, duration = self.explorer.get_next_action()
            
            print(f"[Exploration] Step {self.explorer.total_steps}: {action} ({duration}s)")
            
            if action == 'forward':
                await self.move(x=Config.MOVE_SPEED, duration=duration)
            elif action == 'scan_left':
                await self.move(z=Config.TURN_SPEED, duration=duration)
            elif action == 'scan_right':
                await self.move(z=-Config.TURN_SPEED, duration=duration)
            elif action == 'scan_center':
                await self.move(z=-Config.TURN_SPEED, duration=duration)
            
            await asyncio.sleep(0.3)  # Brief pause between actions
        
        self.mode = RobotMode.IDLE
        print("[Exploration] Stopped")
    
    async def pursuit_mode(self):
        """Pursue detected object until close, then sit and photo"""
        print("[Pursuit] Approaching object...")
        
        max_pursuit_steps = 50
        steps = 0
        
        while self.running and steps < max_pursuit_steps:
            steps += 1
            
            # Get latest detection
            if self.current_frame is not None:
                with self.frame_lock:
                    frame = self.current_frame.copy()
                
                detection = self.detector.detect(frame, self.current_prompt)
                self.last_detection = detection
                
                if not detection.found:
                    # Lost object - try to recover using tracking history
                    if len(self.tracking_history) > 0:
                        last_known = self.tracking_history[-1]
                        h, w = frame.shape[:2]
                        
                        # Turn towards last known position
                        if last_known.center[0] < w // 3:
                            await self.move(z=Config.TURN_SPEED * 0.5, duration=0.3)
                        elif last_known.center[0] > 2 * w // 3:
                            await self.move(z=-Config.TURN_SPEED * 0.5, duration=0.3)
                        continue
                    else:
                        print("[Pursuit] Lost object, returning to exploration")
                        return
                
                self.tracking_history.append(detection)
                
                h, w = frame.shape[:2]
                cx, cy = detection.center
                x1, y1, x2, y2 = detection.bbox
                bbox_height = y2 - y1
                
                # Check if close enough
                if bbox_height > Config.CLOSE_DISTANCE:
                    print("[Pursuit] Close enough! Taking photo...")
                    self.mode = RobotMode.PHOTO
                    
                    # Sit down
                    await self.sit_down()
                    await asyncio.sleep(0.5)
                    
                    # Take photo
                    photo_path = await self.take_photo()
                    
                    print(f"[Pursuit] Mission complete! Photo: {photo_path}")
                    
                    # Disable exploration after success
                    self.exploration_enabled = False
                    return
                
                # Calculate movement
                center_offset = cx - (w // 2)
                
                # Turn to center object
                if abs(center_offset) > Config.CENTER_TOLERANCE:
                    turn = -Config.TURN_SPEED * 0.3 * (1 if center_offset > 0 else -1)
                    await self.move(z=turn, duration=0.3)
                else:
                    # Move forward
                    await self.move(x=Config.PURSUIT_SPEED, duration=0.5)
            
            await asyncio.sleep(0.1)
        
        print("[Pursuit] Max steps reached")
    
    def set_prompt(self, prompt: str):
        """Update search prompt"""
        self.current_prompt = prompt.strip()
        self.last_detection = DetectionResult()
        self.tracking_history.clear()
        print(f"[Prompt] Now searching for: '{self.current_prompt}'")
    
    def toggle_exploration(self, enabled: bool):
        """Toggle exploration mode"""
        self.exploration_enabled = enabled
        
        if enabled:
            print("[Mode] Exploration ENABLED")
            if self.loop:
                asyncio.run_coroutine_threadsafe(self.stand_up(), self.loop)
                asyncio.run_coroutine_threadsafe(self.exploration_loop(), self.loop)
        else:
            print("[Mode] Exploration DISABLED")
            if self.loop:
                asyncio.run_coroutine_threadsafe(self.sit_down(), self.loop)
            self.mode = RobotMode.IDLE


# ============== GUI with Gradio ==============
def create_gui(controller: GO2Controller):
    """Create Gradio interface"""
    try:
        import gradio as gr
    except ImportError:
        print("Gradio not installed. Run: pip install gradio")
        return None
    
    def update_frame():
        return controller.get_frame_with_overlay()
    
    def update_prompt(prompt):
        controller.set_prompt(prompt)
        return f"Searching for: {prompt}"
    
    def toggle_explore(enabled):
        controller.toggle_exploration(enabled)
        return f"Exploration: {'ON' if enabled else 'OFF'}"
    
    def get_status():
        return f"""
        **Mode:** {controller.mode.value}
        **Prompt:** {controller.current_prompt or 'None'}
        **Connected:** {controller.is_connected}
        **Detection:** {'Yes' if controller.last_detection.found else 'No'}
        """
    
    # Build UI
    with gr.Blocks(title="GO2 SAM3 Explorer", theme=gr.themes.Soft()) as demo:
        gr.Markdown("# Unitree GO2 - SAM3 Object Explorer")
        gr.Markdown("Search for any object using text prompts with SAM3 AI")
        
        with gr.Row():
            with gr.Column(scale=2):
                video_output = gr.Image(
                    label="Live Camera Feed",
                    type="numpy",
                    every=0.1
                )
                video_output.change(fn=update_frame, outputs=video_output)
            
            with gr.Column(scale=1):
                gr.Markdown("### Controls")
                
                prompt_input = gr.Textbox(
                    label="Search Prompt",
                    placeholder="e.g., 'red ball', 'chair', 'person'",
                    lines=1
                )
                prompt_btn = gr.Button("Set Search Target", variant="primary")
                prompt_status = gr.Textbox(label="Current Target", interactive=False)
                
                gr.Markdown("---")
                
                explore_toggle = gr.Checkbox(
                    label="Enable Frontier Exploration",
                    value=False
                )
                explore_status = gr.Textbox(label="Exploration Status", interactive=False)
                
                gr.Markdown("---")
                
                status_display = gr.Markdown(label="Status")
                refresh_btn = gr.Button("Refresh Status")
        
        # Event handlers
        prompt_btn.click(fn=update_prompt, inputs=prompt_input, outputs=prompt_status)
        prompt_input.submit(fn=update_prompt, inputs=prompt_input, outputs=prompt_status)
        explore_toggle.change(fn=toggle_explore, inputs=explore_toggle, outputs=explore_status)
        refresh_btn.click(fn=get_status, outputs=status_display)
        
        # Auto-refresh video
        demo.load(fn=update_frame, outputs=video_output, every=0.15)
        demo.load(fn=get_status, outputs=status_display, every=1.0)
    
    return demo


async def main_async(controller: GO2Controller):
    """Async main loop"""
    controller.loop = asyncio.get_event_loop()
    controller.running = True
    
    # Initialize SAM3
    print("\n[Init] Loading SAM3 model...")
    if not controller.detector.initialize():
        print("[Warning] SAM3 not loaded - detection disabled")
    
    # Connect to robot
    await controller.connect()
    
    # Keep running
    while controller.running:
        await asyncio.sleep(1)


def run_async_loop(controller: GO2Controller):
    """Run async loop in background thread"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(main_async(controller))


def main():
    print("=" * 60)
    print("  Unitree GO2 - SAM3 Object Explorer")
    print("=" * 60)
    print("\nStarting up...")
    
    # Create controller
    controller = GO2Controller()
    
    # Start async loop in background
    async_thread = threading.Thread(target=run_async_loop, args=(controller,), daemon=True)
    async_thread.start()
    
    # Wait for connection
    print("[Init] Waiting for robot connection...")
    for _ in range(30):
        if controller.is_connected:
            break
        time.sleep(1)
    
    if not controller.is_connected:
        print("[Error] Could not connect to robot!")
        return
    
    # Create and launch GUI
    print("[Init] Starting GUI...")
    demo = create_gui(controller)
    
    if demo:
        demo.launch(
            server_name="0.0.0.0",
            server_port=7860,
            share=False,
            inbrowser=True
        )
    else:
        # Fallback: simple CLI mode
        print("\n[CLI Mode] GUI not available")
        print("Commands: prompt <text>, explore on/off, quit")
        
        while True:
            try:
                cmd = input("> ").strip().lower()
                if cmd.startswith("prompt "):
                    controller.set_prompt(cmd[7:])
                elif cmd == "explore on":
                    controller.toggle_exploration(True)
                elif cmd == "explore off":
                    controller.toggle_exploration(False)
                elif cmd == "quit":
                    break
            except KeyboardInterrupt:
                break
    
    controller.running = False
    print("\nGoodbye!")


if __name__ == "__main__":
    main()
