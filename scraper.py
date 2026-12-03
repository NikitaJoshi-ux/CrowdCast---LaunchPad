
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup

import pandas as pd
import re
import time
import logging

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


#Project configuration
BASE_DIR = Path(__file__).resolve().parent

DATA_FILE = BASE_DIR / "data" / "crowdcast_data.csv"

LOG_FILE = BASE_DIR / "data" / "scraper.log"

URL = "https://www.purdue.edu/recwell/facility-usage/index.php"

TIMEZONE = ZoneInfo("America/Indiana/Indianapolis")

COLLECTION_INTERVAL = 600

RETRY_INTERVAL = 60

MAX_RETRIES = 3

EXPECTED_FACILITIES = 37


#Create data directory if needed
DATA_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)


#Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("CrowdCast")


#Return the current West Lafayette time
def local_time():

    return datetime.now(TIMEZONE).replace(
        tzinfo=None
    )


#Configure the Chrome browser
def create_driver():

    options = webdriver.ChromeOptions()

    options.add_argument("--headless=new")

    options.add_argument("--no-sandbox")

    options.add_argument("--disable-dev-shm-usage")

    options.add_argument("--disable-gpu")

    options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=options)

    driver.set_page_load_timeout(45)

    return driver


#Scrape occupancy data
def scrape_facilities():

    driver = None

    try:

        driver = create_driver()

        driver.get(URL)

        #Wait for facility cards to appear
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located(
                (By.CLASS_NAME, "rw-c2c-feed__location")
            )
        )

        #Wait for occupancy information to appear
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located(
                (By.CLASS_NAME, "rw-c2c-feed__about--capacity")
            )
        )

        soup = BeautifulSoup(
            driver.page_source,
            "html.parser"
        )

        facility_cards = soup.find_all(
            "div",
            class_="rw-c2c-feed__location"
        )

        facilities = []

        #Use one timestamp for the entire collection
        timestamp = local_time()

        for card in facility_cards:

            name_tag = card.find(
                "h5",
                class_="rw-c2c-feed__location--name"
            )

            capacity_tag = card.find(
                "span",
                class_="rw-c2c-feed__about--capacity"
            )

            updated_tag = card.find(
                "span",
                class_="rw-c2c-feed__about--update"
            )

            #Skip incomplete facility cards
            if name_tag is None or capacity_tag is None:
                continue

            name = name_tag.get_text(strip=True)

            capacity_text = capacity_tag.get_text(
                strip=True
            )

            updated = (
                updated_tag.get_text(strip=True)
                if updated_tag else ""
            )

            #Extract occupancy numbers
            match = re.search(
                r"Capacity:\s*(\d+)\s*/\s*(\d+)\s*//\s*(\d+)%",
                capacity_text
            )

            if not match:

                logger.warning(
                    "Unable to parse occupancy for %s",
                    name
                )

                continue

            current = int(match.group(1))

            capacity = int(match.group(2))

            percent = int(match.group(3))

            last_updated = updated.replace(
                "Last Updated:", ""
            ).strip()

            #Warn about unusual capacity values
            if capacity <= 0:

                logger.warning(
                    "Zero or invalid capacity for %s",
                    name
                )

            if percent > 100:

                logger.warning(
                    "%s reports occupancy above 100%%: %s%%",
                    name,
                    percent
                )

            #Store the facility observation
            facilities.append({
                "timestamp": timestamp,
                "facility": name,
                "current": current,
                "capacity": capacity,
                "percent": percent,
                "last_updated": last_updated
            })

        df = pd.DataFrame(facilities)

        if df.empty:

            raise ValueError(
                "No valid facility observations collected."
            )

        #Remove duplicate facility cards
        df = df.drop_duplicates(
            subset=["facility"],
            keep="last"
        )

        #Check collection completeness
        if len(df) < EXPECTED_FACILITIES:

            logger.warning(
                "Partial collection: %s of %s expected facilities.",
                len(df),
                EXPECTED_FACILITIES
            )

        return df

    finally:

        #Always close Chrome after collection
        if driver is not None:

            try:

                driver.quit()

            except Exception as error:

                logger.warning(
                    "Browser shutdown failed: %s",
                    error
                )


#Check whether source update labels have changed
def check_source_updates(df):

    if not DATA_FILE.exists():
        return

    if DATA_FILE.stat().st_size == 0:
        return

    try:

        previous = pd.read_csv(DATA_FILE)

        previous = previous.drop_duplicates(
            subset=["facility"],
            keep="last"
        )

        previous_updates = previous.set_index(
            "facility"
        )["last_updated"].fillna("").astype(str)

        unchanged = []

        for _, row in df.iterrows():

            facility = row["facility"]

            updated = str(row["last_updated"]).strip()

            if facility not in previous_updates.index:
                continue

            if not updated:
                continue

            old_updated = str(
                previous_updates[facility]
            ).strip()

            if updated == old_updated:

                unchanged.append(facility)

        if unchanged:

            logger.info(
                "%s facilities have unchanged source update labels.",
                len(unchanged)
            )

    except Exception as error:

        logger.warning(
            "Source update check failed: %s",
            error
        )


#Save new observations to the existing CSV
def save_data(df):

    if df.empty:

        logger.warning(
            "No facility data collected."
        )

        return

    #Preserve the original CSV column structure
    columns = [
        "timestamp",
        "facility",
        "current",
        "capacity",
        "percent",
        "last_updated"
    ]

    df = df[columns]

    df = df.drop_duplicates(
        subset=["timestamp", "facility"]
    )

    #Check for unchanged source update labels
    check_source_updates(df)

    #Append observations without deleting historical data
    df.to_csv(
        DATA_FILE,
        mode="a",
        header=(
            not DATA_FILE.exists()
            or DATA_FILE.stat().st_size == 0
        ),
        index=False
    )

    logger.info(
        "Saved %s facility observations.",
        len(df)
    )


#Collect data with automatic retries
def collect_with_retry():

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            logger.info(
                "Starting collection attempt %s of %s.",
                attempt,
                MAX_RETRIES
            )

            df = scrape_facilities()

            save_data(df)

            logger.info(
                "Collection completed at %s.",
                local_time()
            )

            return True

        except Exception as error:

            logger.error(
                "Collection attempt %s failed: %s",
                attempt,
                error
            )

            if attempt < MAX_RETRIES:

                logger.info(
                    "Retrying in %s seconds.",
                    RETRY_INTERVAL
                )

                time.sleep(RETRY_INTERVAL)

    logger.error(
        "All collection attempts failed."
    )

    return False


#Automatically collect data every 10 minutes
def run_scraper():

    logger.info("CrowdCast scraper started.")

    logger.info(
        "Collection interval: %s seconds.",
        COLLECTION_INTERVAL
    )

    try:

        while True:

            start = time.monotonic()

            collect_with_retry()

            elapsed = time.monotonic() - start

            #Account for time spent scraping
            wait_time = max(
                0,
                COLLECTION_INTERVAL - elapsed
            )

            logger.info(
                "Next collection in %.0f seconds.",
                wait_time
            )

            time.sleep(wait_time)

    except KeyboardInterrupt:

        logger.info(
            "CrowdCast scraper stopped by user."
        )


#Start the scraper
if __name__ == "__main__":

    run_scraper()

