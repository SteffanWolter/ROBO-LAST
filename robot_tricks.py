# Unitree GO2 - Robot Tricks Demo
# Test all the cool commands!

import asyncio
import sys
import os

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

# All cool tricks available
TRICKS = {
    # Greetings & Gestures
    "1": ("Hello", "Wave hello"),
    "2": ("Stretch", "Cat stretch"),
    "3": ("FingerHeart", "Heart gesture"),
    "4": ("Scrape", "Scrape ground"),
    
    # Dancing
    "5": ("Dance1", "Dance move 1"),
    "6": ("Dance2", "Dance move 2"),
    "7": ("WiggleHips", "Wiggle hips"),
    "8": ("MoonWalk", "Michael Jackson moonwalk"),
    
    # Acrobatics (BE CAREFUL - need space!)
    "9": ("FrontFlip", "Front flip (CAREFUL!)"),
    "10": ("BackFlip", "Back flip (CAREFUL!)"),
    "11": ("Handstand", "Handstand (CAREFUL!)"),
    "12": ("FrontJump", "Jump forward"),
    "13": ("FrontPounce", "Pounce like predator"),
    "14": ("Bound", "Bouncing"),
    
    # Movement styles
    "15": ("CrossStep", "Cross-step walk"),
    "16": ("Wallow", "Roll on ground"),
    
    # Basics
    "s": ("StandUp", "Stand up"),
    "d": ("StandDown", "Sit down"),
}


async def do_trick(conn, trick_name):
    """Execute a trick"""
    print(f"\n>>> Executing: {trick_name}")
    await conn.datachannel.pub_sub.publish_request_new(
        RTC_TOPIC["SPORT_MOD"],
        {"api_id": SPORT_CMD[trick_name]}
    )
    await asyncio.sleep(3)  # Wait for trick to complete
    print(f"<<< Done: {trick_name}")


async def main():
    print("=" * 50)
    print("Unitree GO2 - Tricks Demo")
    print("=" * 50)
    
    print(f"\nConnecting to {SERIAL_NUMBER}...")
    
    conn = UnitreeWebRTCConnection(
        WebRTCConnectionMethod.Remote,
        serialNumber=SERIAL_NUMBER,
        username=EMAIL,
        password=PASSWORD
    )
    
    await conn.connect()
    print("Connected!\n")
    
    # Print menu
    print("Available Tricks:")
    print("-" * 40)
    for key, (name, desc) in TRICKS.items():
        print(f"  [{key:>2}] {name:<15} - {desc}")
    print("-" * 40)
    print("  [q]  Quit")
    print()
    
    # Interactive loop
    while True:
        try:
            choice = input("\nEnter trick number (or 'q' to quit): ").strip().lower()
            
            if choice == 'q':
                print("\nGoodbye!")
                break
            
            if choice in TRICKS:
                trick_name, desc = TRICKS[choice]
                
                # Safety warning for acrobatics
                if trick_name in ["FrontFlip", "BackFlip", "Handstand", "LeftFlip", "RightFlip"]:
                    confirm = input(f"WARNING: {trick_name} is acrobatic! Robot needs 2m clear space. Continue? (y/n): ")
                    if confirm.lower() != 'y':
                        print("Cancelled.")
                        continue
                
                await do_trick(conn, trick_name)
            else:
                print("Invalid choice. Try again.")
                
        except KeyboardInterrupt:
            print("\n\nExiting...")
            break
    
    # Disconnect
    await conn.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBye!")
        sys.exit(0)
