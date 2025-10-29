#!/usr/bin/env python3
"""
Safe wrapper to run the full analysis with better error handling.
"""
import subprocess
import sys
import time
from datetime import datetime

def run_analysis():
    print(f"🎵 Starting TDA Analysis at {datetime.now().strftime('%H:%M:%S')}")
    print("=" * 60)
    
    # Activate virtual environment and run with error handling
    cmd = [
        sys.executable,
        "main.py",
        "--mode", "mixed",
        "--composers", "bach", "japanese", "hindustani",
        "--encoding", "ic",
        "--count", "10",  # Reduced from 15 to avoid memory issues
        "--summary-type", "both",
        "--features", "phase2"
    ]
    
    print(f"Running command: {' '.join(cmd)}")
    print(f"This may take 20-40 minutes...\n")
    
    start_time = time.time()
    
    try:
        # Run with real-time output
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        # Print output as it comes
        for line in iter(process.stdout.readline, ''):
            if line:
                print(line.rstrip())
                sys.stdout.flush()
        
        process.wait()
        
        elapsed = time.time() - start_time
        print(f"\n✅ Analysis completed in {elapsed/60:.1f} minutes")
        
        if process.returncode != 0:
            print(f"⚠️  Process exited with code {process.returncode}")
            
    except KeyboardInterrupt:
        print("\n⚠️  Analysis interrupted by user")
        process.terminate()
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_analysis()