import os
import sys
from textual.app import App
from textual.widgets import Static

class NetscanApp(App):
    def compose(self):
        yield Static("Welcome to Netscan!")


if __name__ == "__main__":
    # Check for admin privilages
    is_admin = False
    # Check per OS
    if os.name == 'nt': # Windows
        is_admin = os.system("net session >nul 2>&1") !=0
    else: # Unix/Linux/MacOS
        is_admin = os.geteuid() == 0
    
    if not is_admin:
        print("This script must be run as root.")
        sys.exit(1)
    
    app = NetscanApp()
    app.run()