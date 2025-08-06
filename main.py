import os
import sys
import csv
import shutil
import subprocess
from time import sleep
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options


class FacebookReelsDownloader:
    def __init__(self, channel: str, url: str, scroll_steps: int = 100, scroll_interval: int = 4):
        self.channel = channel
        self.url = url
        self.scroll_steps = scroll_steps
        self.scroll_interval = scroll_interval
        self.driver = None
        self.output_dir = os.path.join("output", self.channel)
        self.csv_path = os.path.join("output", f"{self.channel}.csv")
        self.temp_profile_dir = os.path.join(os.environ["LOCALAPPDATA"], "Temp", "chrome_facebook_temp_profile")

    def copy_default_profile_once(self):
        if os.path.exists(self.temp_profile_dir):
            print(f"Reusing existing temp Chrome profile: {self.temp_profile_dir}")
            return

        print(f"Copying default Chrome profile to: {self.temp_profile_dir}")
        os.makedirs(self.temp_profile_dir, exist_ok=True)

        default_profile = os.path.join(os.environ["LOCALAPPDATA"], "Google", "Chrome", "User Data", "Default")
        essential_files = ["Cookies", "Login Data", "Preferences", "History", "Bookmarks"]

        for item in essential_files:
            src = os.path.join(default_profile, item)
            dst = os.path.join(self.temp_profile_dir, item)
            if os.path.exists(src):
                try:
                    shutil.copy2(src, dst)
                except PermissionError:
                    print(f"Permission denied copying: {src} (skipped)")

    def start_driver(self):
        self.copy_default_profile_once()

        options = Options()
        options.add_argument(f"--user-data-dir={self.temp_profile_dir}")
        options.add_argument("--disable-extensions")
        options.add_argument("--start-maximized")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--disable-popup-blocking")
        options.add_experimental_option("detach", True)  # Keeps Chrome open

        self.driver = webdriver.Chrome(options=options)

    def check_login(self):
        print("Navigating to Facebook...")
        self.driver.get("https://www.facebook.com")
        sleep(5)

        try:
            login_form = self.driver.find_element(By.ID, "email")
            if login_form.is_displayed():
                print("You are not logged in.")
                input("Please log in to Facebook in the opened browser, then press Enter to continue...")
        except Exception:
            print("Login form not found — assuming you are already logged in.")

    def visit_page(self):
        print(f"Visiting Reels page: {self.url}")
        self.driver.get(self.url)
        sleep(5)

        try:
            close_button = self.driver.find_element(By.XPATH, "//div[@aria-label='Close']")
            close_button.click()
        except Exception:
            print("Close button not found. Proceeding...")

    def scroll_page(self):
        prev_scroll_position = 0
        for _ in range(self.scroll_steps):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            sleep(self.scroll_interval)
            curr_scroll_position = self.driver.execute_script("return window.pageYOffset;")
            if curr_scroll_position == prev_scroll_position:
                print("Reached the bottom of the page.")
                break
            prev_scroll_position = curr_scroll_position

    def extract_reel_urls(self):
        os.makedirs(self.output_dir, exist_ok=True)
        a_elements = self.driver.find_elements(By.CSS_SELECTOR, 'a')
        with open(self.csv_path, "w", newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            for element in a_elements:
                href = element.get_attribute('href')
                if href and '/reel/' in href:
                    writer.writerow([href.split('/?s=')[0]])
        print(f"Saved reel URLs to {self.csv_path}")

    def quit_driver(self):
        if self.driver:
            self.driver.quit()

    def download_reels(self):
        print(f"Downloading reels to {self.output_dir}...")
        args = [
            "yt-dlp",
            "-f", "best",
            "-a", self.csv_path,
            "--output", os.path.join(self.output_dir, "%(id)s.%(ext)s")
        ]
        process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for line in iter(lambda: process.stdout.readline(), b''):
            print(line.decode("utf-8"), end="")
        process.wait()

    def run(self):
        try:
            self.start_driver()
            self.check_login()
            self.visit_page()
            self.scroll_page()
            self.extract_reel_urls()
        finally:
            self.quit_driver()
        self.download_reels()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python facebook_reels_downloader.py <channel_name> <facebook_reels_url>")
        sys.exit(1)

    channel_arg = sys.argv[1]
    url_arg = sys.argv[2]

    downloader = FacebookReelsDownloader(channel_arg, url_arg)
    downloader.run()
