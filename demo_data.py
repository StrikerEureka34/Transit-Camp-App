"""
Ten made-up people for showing the app: Down and Up stays, people still in camp and
gone today, and a To enter list with things waiting. Close the app first.

    venv\\Scripts\\python demo_data.py            add them
    venv\\Scripts\\python demo_data.py remove     take them out again

A backup is made before anything changes. Their Army Nos all start with DEMO.
"""
import sys

from app.demo import add, remove

if __name__ == '__main__':
    if sys.argv[1:] == ['remove']:
        print(f"{remove()} demo people removed.")
    else:
        print(f"{n} demo people added." if (n := add()) else "The demo people are already there.")
