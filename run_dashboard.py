"""
Convenience launcher — starts the AI World Tracker Prefab dashboard.
Run from the project root: python run_dashboard.py
"""
import sys
import os

# Ensure the dashboard package directory is on the path
DASHBOARD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard")
sys.path.insert(0, DASHBOARD_DIR)

# Change working directory so Flask resolves templates/ and static/ correctly
os.chdir(DASHBOARD_DIR)

from app import app  # noqa: E402

if __name__ == "__main__":
    port = int(os.getenv("DASHBOARD_PORT", 5000))
    print(f"\n{'='*55}")
    print("  NeuralPulse — Real-Time AI Intelligence")
    print(f"  Open in browser: http://localhost:{port}")
    print(f"  Chrome extension connects to: http://localhost:{port}")
    print(f"{'='*55}\n")
    app.run(debug=False, port=port, host="0.0.0.0")
