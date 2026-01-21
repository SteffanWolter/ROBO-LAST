# Video Test for Unitree GO2
# Works via Internet (Remote Mode) - no need to be in robot's WiFi!

import cv2
import numpy as np
import asyncio
import threading
import time
import sys
from queue import Queue
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection, WebRTCConnectionMethod
from aiortc import MediaStreamTrack

# Your credentials
SERIAL_NUMBER = "B42D4000O4SA3186"
EMAIL = "steffan.wolter55@gmail.com"
PASSWORD = "Test1234"

def main():
    print("=" * 50)
    print("Unitree GO2 - Video Test (Remote Mode)")
    print("=" * 50)
    print(f"\nConnecting to robot {SERIAL_NUMBER}...")
    
    # Create window
    height, width = 720, 1280
    img = np.zeros((height, width, 3), dtype=np.uint8)
    cv2.putText(img, "Connecting...", (500, 360), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    cv2.imshow('GO2 Camera', img)
    cv2.waitKey(1)
    
    frame_queue = Queue()
    
    # Remote Mode - works from anywhere via internet!
    conn = UnitreeWebRTCConnection(
        WebRTCConnectionMethod.Remote,
        serialNumber=SERIAL_NUMBER,
        username=EMAIL,
        password=PASSWORD
    )
    
    async def recv_camera_stream(track: MediaStreamTrack):
        while True:
            frame = await track.recv()
            img = frame.to_ndarray(format="bgr24")
            frame_queue.put(img)
    
    def run_asyncio_loop(loop):
        asyncio.set_event_loop(loop)
        
        async def setup():
            try:
                await conn.connect()
                print("SUCCESS! Connected to GO2!")
                print("Starting video stream...")
                conn.video.switchVideoChannel(True)
                conn.video.add_track_callback(recv_camera_stream)
            except Exception as e:
                print(f"ERROR: {e}")
        
        loop.run_until_complete(setup())
        loop.run_forever()
    
    # Start async loop in thread
    loop = asyncio.new_event_loop()
    asyncio_thread = threading.Thread(target=run_asyncio_loop, args=(loop,), daemon=True)
    asyncio_thread.start()
    
    print("\nVideo window open. Press 'q' to quit.\n")
    
    try:
        while True:
            if not frame_queue.empty():
                img = frame_queue.get()
                cv2.imshow('GO2 Camera', img)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            time.sleep(0.01)
    finally:
        cv2.destroyAllWindows()
        loop.call_soon_threadsafe(loop.stop)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)
